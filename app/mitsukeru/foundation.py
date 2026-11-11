"""Phase 1 scientific registry and process-controlled execution ledger."""
import hashlib,json,os,pathlib,sqlite3,sys,threading,time,uuid,subprocess,platform,math,shutil
ROOT=pathlib.Path(__file__).resolve().parents[1]
ACTIVE=('queued','preparing','running','validating','cancelling')
TERMINAL=('complete','failed','cancelled','timed_out','memory_exceeded','memory_pressure','resource_unavailable','interrupted')
def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)
def sha(path):
 h=hashlib.sha256()
 with pathlib.Path(path).open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
def atomic(path,value):
 path=pathlib.Path(path);tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(value,indent=2,allow_nan=False),encoding='utf-8');os.replace(tmp,path)
class Foundation:
 def __init__(self,root=ROOT,autostart=True,state_root=None,execution_lock=None):
  self.root=pathlib.Path(root).resolve();self.state=pathlib.Path(state_root).resolve() if state_root is not None else self.root/'state'
  self.workspace_data_root=self.state.parent/'data' if state_root is not None else self.root/'data'
  if not self.state.is_relative_to(self.root):raise ValueError('State directory must be inside application root')
  self.workspace_data_root.mkdir(parents=True,exist_ok=True)
  self.state.mkdir(parents=True,exist_ok=True);(self.root/'temp').mkdir(exist_ok=True);self.execution_lock=execution_lock
  self.lock=threading.RLock();self.stop=threading.Event();self.process=None;self.worker=None;self.active_id=None
  # A lifetime lock prevents a second worker recovering the first worker's live jobs.
  self.lease=(self.state/'service.lock').open('a+b');self.lease.seek(0);self.lease.write(b'0');self.lease.flush();self.lease.seek(0)
  try:
   if os.name=='nt':
    import msvcrt;msvcrt.locking(self.lease.fileno(),msvcrt.LK_NBLCK,1)
   else:
    import fcntl;fcntl.flock(self.lease,fcntl.LOCK_EX|fcntl.LOCK_NB)
  except OSError:self.lease.close();raise RuntimeError('Another Phase 1 worker already owns this state directory')
  self.db=sqlite3.connect(self.state/'foundation.sqlite',check_same_thread=False);self.db.row_factory=sqlite3.Row
  self.db.executescript('''PRAGMA journal_mode=WAL;PRAGMA foreign_keys=ON;
  CREATE TABLE IF NOT EXISTS artifacts(id TEXT PRIMARY KEY,kind TEXT NOT NULL,name TEXT NOT NULL,path TEXT NOT NULL,sha256 TEXT NOT NULL,bytes INTEGER NOT NULL,metadata TEXT NOT NULL,registered REAL NOT NULL);
  CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,request TEXT NOT NULL,status TEXT NOT NULL,stage TEXT NOT NULL,submitted REAL NOT NULL,started REAL,completed REAL,pid INTEGER,error TEXT,receipt TEXT,receipt_hash TEXT,peak_rss INTEGER DEFAULT 0,elapsed REAL DEFAULT 0,cancel INTEGER DEFAULT 0);
  CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY AUTOINCREMENT,job_id TEXT NOT NULL,event TEXT NOT NULL,detail TEXT NOT NULL,at REAL NOT NULL);
  CREATE TRIGGER IF NOT EXISTS immutable_complete BEFORE UPDATE ON jobs WHEN OLD.status='complete' BEGIN SELECT RAISE(ABORT,'Completed run is immutable'); END;
  CREATE TRIGGER IF NOT EXISTS immutable_artifact BEFORE UPDATE ON artifacts BEGIN SELECT RAISE(ABORT,'Artifact registration is immutable'); END;
  CREATE TRIGGER IF NOT EXISTS no_artifact_delete BEFORE DELETE ON artifacts BEGIN SELECT RAISE(ABORT,'Artifact registration is append only'); END;
  CREATE TRIGGER IF NOT EXISTS no_event_update BEFORE UPDATE ON events BEGIN SELECT RAISE(ABORT,'Event history is append only'); END;
  CREATE TRIGGER IF NOT EXISTS no_event_delete BEFORE DELETE ON events BEGIN SELECT RAISE(ABORT,'Event history is append only'); END;''')
  for row in self.db.execute("SELECT id,pid FROM jobs WHERE status IN ('queued','preparing','running','validating','cancelling')").fetchall():
   # Kill only an orphan whose exact command line still identifies this run.
   if row['pid']:
    import psutil
    try:
     orphan=psutil.Process(row['pid']);expected=str(self.state/'runs'/row['id']/'worker-input.json')
     if expected in orphan.cmdline():
      for child in orphan.children(recursive=True):
       try:child.kill()
       except psutil.NoSuchProcess:pass
      orphan.kill();orphan.wait(timeout=10)
    except psutil.NoSuchProcess:pass
   # Never publish an unfinished process's partial output after restart.
   self._set(row['id'],'interrupted','Interrupted by service restart',error='Previous service stopped before validating a receipt',completed=time.time())
  self.db.commit()
  if autostart:self.worker=threading.Thread(target=self._loop,daemon=True,name='mitsukeru-worker');self.worker.start()
 def _event(self,id,event,detail):self.db.execute('INSERT INTO events(job_id,event,detail,at) VALUES(?,?,?,?)',(id,event,canonical(detail),time.time()))
 def _set(self,id,status,stage,**values):
  with self.lock:
   fields={'status':status,'stage':stage,**values};self.db.execute('UPDATE jobs SET '+','.join(k+'=?' for k in fields)+' WHERE id=?',(*fields.values(),id));self._event(id,status,{'stage':stage,**values});self.db.commit()
 def register(self,kind,name,path,metadata):
  path=pathlib.Path(path).resolve()
  if not path.is_relative_to(self.root) or not path.is_file():raise ValueError('Registered files must be inside the v2 build')
  if kind not in ('dataset','model','protocol'):raise ValueError('Unknown artifact kind')
  if not isinstance(metadata,dict) or not all(metadata.get(k) for k in ['source','endpoint','units','scope']):raise ValueError('Source, endpoint, units and scope are required')
  digest=sha(path);rel=path.relative_to(self.root).as_posix();id=hashlib.sha256(canonical([kind,name,rel,digest,metadata]).encode()).hexdigest()
  with self.lock:
   self.db.execute('INSERT OR IGNORE INTO artifacts VALUES(?,?,?,?,?,?,?,?)',(id,kind,name,rel,digest,path.stat().st_size,canonical(metadata),time.time()));self.db.commit()
  return id
 def artifact(self,id,verify=False):
  with self.lock:row=self.db.execute('SELECT * FROM artifacts WHERE id=?',(id,)).fetchone()
  if row is None:raise ValueError('Unknown artifact')
  d=dict(row);d['metadata']=json.loads(d['metadata']);p=(self.root/d['path']).resolve()
  if not p.is_relative_to(self.root):raise ValueError('Artifact path escaped the build')
  if verify and (not p.is_file() or sha(p)!=d['sha256']):raise ValueError('Artifact integrity check failed: '+d['name'])
  return d
 def artifacts(self):
  with self.lock:ids=[r[0] for r in self.db.execute('SELECT id FROM artifacts ORDER BY kind,name')]
  out=[]
  for id in ids:
   d=self.artifact(id);p=self.root/d['path'];d['integrity']='verified' if p.is_file() and sha(p)==d['sha256'] else 'changed_or_missing';out.append(d)
  return out
 def submit(self,request):
  if not isinstance(request,dict) or set(request)-{'operation','artifact_ids','parameters','budget_minutes','memory_mb','threads'}:raise ValueError('Unsupported job fields')
  operation=request.get('operation');ids=request.get('artifact_ids',[]);params=request.get('parameters',{})
  if operation not in ('validate_dataset','predict_hit','analyze_candidates','predict_variants','dock_candidate','score_esr1_functional','pocket_design'):raise ValueError('Choose a registered scientific operation')
  if not isinstance(ids,list) or (len(ids) not in (3,4,5) if operation=='analyze_candidates' else len(ids)!=1) or any(not isinstance(i,str) for i in ids) or len(set(ids))!=len(ids):raise ValueError('Provide the exact registered artifacts required by this operation')
  art=self.artifact(ids[0],verify=True)
  if operation=='validate_dataset' and art['kind']!='dataset' or operation=='predict_hit' and art['kind']!='model':raise ValueError('Artifact kind does not match operation')
  if operation=='validate_dataset' and art['metadata'].get('format')=='oncology-candidates.v1':raise ValueError('This validator requires the registered PTEN activity dataset, not a candidate snapshot')
  if operation=='analyze_candidates':
   catalog=self.artifact(ids[1],verify=True);model=self.artifact(ids[2],verify=True)
   if art['kind']!='dataset' or art['metadata'].get('format')!='oncology-candidates.v1' or catalog['kind']!='protocol' or model['kind']!='model':raise ValueError('Invalid study snapshot, catalog or model binding')
   roles=set()
   for extra_id in ids[3:]:
    affinity=self.artifact(extra_id,verify=True)
    if affinity['kind']!='model':raise ValueError('Affinity artifact must be a registered model')
    descriptor=json.loads((self.root/affinity['path']).read_text(encoding='utf-8'))
    role='binding' if affinity['metadata'].get('format')=='binding-classifier.v2' else 'affinity'
    if role in roles:raise ValueError('Duplicate scientific model role')
    roles.add(role)
    if affinity['metadata'].get('format')=='binding-classifier.v2':
     from .binding_classifier import BindingClassifier
     arrays=next((d for d in affinity['metadata'].get('dependencies',[]) if d['path']=='models/affinity-censored-upgrade/arrays.npz'),None)
     if not arrays or arrays['sha256']!=descriptor.get('arrays_sha256'):raise ValueError('Binding classifier arrays are not bound')
     BindingClassifier(self.root,self.root/affinity['path'],self.root/arrays['path']);continue

    if descriptor.get('schema')!='mitsukeru.affinity.v1':raise ValueError('Unsupported affinity model schema')
    arrays=next((d for d in affinity['metadata'].get('dependencies',[]) if d['path']=='models/phase4/affinity-arrays.npz'),None)
    if not arrays or arrays['sha256']!=descriptor.get('arrays_sha256'):raise ValueError('Affinity array dependency is not bound to model descriptor')
    from .affinity import AffinityModel
    AffinityModel(self.root,self.root/affinity['path'],self.root/arrays['path'])

  if not isinstance(params,dict):raise ValueError('Parameters must be an object')
  if operation=='pocket_design':
   from .pocket_design_jobs import FORMAT,load_input
   if params or art['kind']!='dataset' or art['metadata'].get('format')!=FORMAT:raise ValueError('A registered saved-pocket design snapshot is required')
   snapshot=load_input(self.root/art['path'])
   if snapshot['dependencies']!=art['metadata'].get('dependencies'):raise ValueError('Pocket snapshot dependencies are not bound to its registration')
  if operation=='score_esr1_functional':
   from .esr1_functional_jobs import FORMAT,MODEL,SOURCE,PROVENANCE_SHA256
   from .esr1_functional_research import MODEL_SHA256,SOURCE_SHA256
   if params or art['kind']!='dataset' or art['metadata'].get('format')!=FORMAT:raise ValueError('Registered ESR1 research snapshot required')
   deps={d['path']:d['sha256'] for d in art['metadata'].get('dependencies',[])}
   if deps.get(MODEL)!=MODEL_SHA256 or deps.get(SOURCE)!=PROVENANCE_SHA256:raise ValueError('Research model and source must be pinned')
  if operation=='dock_candidate' and (params or art['kind']!='dataset' or art['metadata'].get('format')!='mitsukeru.docking-input.v1'):
   raise ValueError('A registered docking input is required')
  if operation=='predict_variants':
   if art['kind']!='model' or art['metadata'].get('format')!='PTEN-activity.v2':raise ValueError('A registered structure-aware PTEN model is required')
   from .variant_jobs import validate_request,FILES
   descriptor=json.loads((self.root/art['path']).read_text(encoding='utf-8'));validate_request(params,descriptor)
   if descriptor.get('schema')!='mitsukeru.PTEN-activity.v2':raise ValueError('Unsupported PTEN model schema')
   required={'models/pten-upgrade/'+name for name in FILES[1:]}
   if not required.issubset({d['path'] for d in art['metadata'].get('dependencies',[])}):raise ValueError('PTEN feature/model dependencies are missing')

  if operation in ('validate_dataset','analyze_candidates') and params:raise ValueError('Dataset validation has no mutable parameters')
  if operation=='predict_hit' and (set(params)!={'smiles'} or not isinstance(params['smiles'],str) or not 1<=len(params['smiles'])<=10000):raise ValueError('Provide one valid SMILES string')
  from .resources import optional_caps
  spec={'operation':operation,'artifact_ids':ids,'parameters':params,**optional_caps(request)}
  with self.lock:
   count=self.db.execute("SELECT count(*) FROM jobs WHERE status IN ('queued','preparing','running','validating','cancelling')").fetchone()[0]
   if count>=4:raise ValueError('Queue is full: one worker and at most four pending jobs')
   id=uuid.uuid4().hex;self.db.execute('INSERT INTO jobs(id,request,status,stage,submitted) VALUES(?,?,?,?,?)',(id,canonical(spec),'queued','Waiting for CPU worker',time.time()));self._event(id,'queued',spec);self.db.commit()
  return self.job(id)
 def job(self,id):
  with self.lock:row=self.db.execute('SELECT * FROM jobs WHERE id=?',(id,)).fetchone()
  if row is None:raise KeyError('Unknown job')
  d=dict(row);d['request']=json.loads(d['request']);d['receipt']=json.loads(d['receipt']) if d['receipt'] else None;d['cancel']=bool(d['cancel'])
  if d['receipt']:
   p=self.state/'runs'/id/'receipt.json'
   try:
    if sha(p)!=d['receipt_hash']:raise ValueError('Receipt integrity check failed; result withheld')
    receipt=json.loads(p.read_text(encoding='utf-8'))
    for key,info in receipt['outputs'].items():
     if sha(self.root/info['path'])!=info['sha256']:raise ValueError('Output integrity check failed; result withheld')
   except (OSError,ValueError):d['receipt']=None;d['integrity_error']='Receipt/output changed or missing; result withheld'
  return d
 def jobs(self):
  with self.lock:ids=[r[0] for r in self.db.execute('SELECT id FROM jobs ORDER BY submitted DESC LIMIT 100')]
  return [self.job(id) for id in ids]
 def job_summaries(self):
  with self.lock:rows=self.db.execute('SELECT id,request,status,stage,submitted,started,completed,error,elapsed,peak_rss,cancel FROM jobs ORDER BY submitted DESC LIMIT100'.replace('LIMIT100','LIMIT 100')).fetchall()
  return [dict(r)|{'request':json.loads(r['request']),'cancel':bool(r['cancel'])} for r in rows]
 def events(self,id):
  self.job(id)
  with self.lock:return [dict(r)|{'detail':json.loads(r['detail'])} for r in self.db.execute('SELECT * FROM events WHERE job_id=? ORDER BY seq',(id,))]
 def cancel(self,id):
  with self.lock:
   d=self.job(id)
   if d['status'] in ACTIVE:
    if d['status']=='queued':self._set(id,'cancelled','Cancelled before start',cancel=1,completed=time.time())
    else:self._set(id,'cancelling','Stopping worker process',cancel=1)
  return self.job(id)
 def _loop(self):
  while not self.stop.wait(.15):
   with self.lock:row=self.db.execute("SELECT id FROM jobs WHERE status='queued' ORDER BY submitted LIMIT 1").fetchone()
   if row:
    try:self._execute(row['id'])
    except Exception as exc:
     if self.job(row['id'])['status'] not in TERMINAL:self._set(row['id'],'failed','Worker failed',error=type(exc).__name__+': '+str(exc),completed=time.time())
 def _kill(self,p):
  import psutil
  try:
   parent=psutil.Process(p.pid);children=parent.children(recursive=True)
   for c in reversed(children):
    try:c.kill()
    except psutil.NoSuchProcess:pass
   try:parent.kill()
   except psutil.NoSuchProcess:pass
   psutil.wait_procs(children+[parent],timeout=5)
  except psutil.NoSuchProcess:pass
  p.wait(timeout=10)
 def _dependencies(self,art):
  for dep in art['metadata'].get('dependencies',[]):
   p=(self.root/dep['path']).resolve()
   if not p.is_relative_to(self.root) or not p.is_file() or sha(p)!=dep['sha256']:raise ValueError('Artifact dependency integrity check failed')
  related=[a for a in self.artifacts() if a['kind']=='protocol' and a['metadata'].get('linked_model_sha256')==art['sha256']]
  for a in related:
   self.artifact(a['id'],verify=True)
   for dep in a['metadata'].get('dependencies',[]):
    p=(self.root/dep['path']).resolve()
    if not p.is_relative_to(self.root) or not p.is_file() or sha(p)!=dep['sha256']:raise ValueError('Training lineage integrity check failed')
  return related
 def _archive_inputs(self,records):
  blobs=self.state/'blobs';blobs.mkdir(exist_ok=True);out=[];seen=set()
  for record in records:
   relative=record['path'];digest=record['sha256']
   if (relative,digest) in seen:continue
   seen.add((relative,digest));source=(self.root/relative).resolve()
   if not source.is_relative_to(self.root) or not source.is_file() or sha(source)!=digest:raise ValueError('Input changed while archiving: '+relative)
   blob=blobs/digest
   if not blob.exists():
    temporary=blobs/(digest+'.'+uuid.uuid4().hex+'.tmp');shutil.copyfile(source,temporary)
    if sha(temporary)!=digest:temporary.unlink();raise ValueError('Input changed during archive copy')
    os.replace(temporary,blob)
   if sha(blob)!=digest:raise ValueError('Archived input integrity check failed')
   out.append({'original_path':relative,'path':blob.relative_to(self.root).as_posix(),'sha256':digest,'bytes':blob.stat().st_size})
  return out
 def resource_status(self):
  from .resources import resource_plan
  return resource_plan()
 def _time_limit(self,spec):
  from .resources import deadline_seconds
  return deadline_seconds(spec)
 def _deadline_exceeded(self,spec,elapsed):
  limit=self._time_limit(spec)
  return limit is not None and elapsed>limit
 def _execute(self,id):
  acquired=False
  try:
   if self.execution_lock is not None:
    while not self.stop.is_set():
     if self.job(id)['status']!='queued':return
     if self.execution_lock.acquire(timeout=.2):acquired=True;break
    if not acquired:return
   if self.stop.is_set() or self.job(id)['status']!='queued':return
   self._execute_worker(id)
  except Exception as exc:
   if self.job(id)['status'] not in TERMINAL:self._set(id,'failed','Calculation failed; result withheld',error=type(exc).__name__+': '+str(exc),completed=time.time())
  finally:
   self.active_id=None
   if acquired:self.execution_lock.release()
 def _execute_worker(self,id):
  import psutil
  with self.lock:
   if self.job(id)['status']!='queued':return
   self._set(id,'preparing','Verifying inputs and code',started=time.time());self.active_id=id
  begin=time.monotonic()
  run=self.state/'runs'/id;run.mkdir(parents=True);job=self.job(id);spec=job['request'];art=self.artifact(spec['artifact_ids'][0],verify=True);dependencies=self._dependencies(art);support=[self.artifact(i,verify=True) for i in spec['artifact_ids'][1:]]
  for a in support:dependencies+=self._dependencies(a)
  archive_records=[{'path':a['path'],'sha256':a['sha256']} for a in [art]+support+dependencies]
  for a in [art]+support+dependencies:archive_records.extend(a['metadata'].get('dependencies',[]))
  archived=self._archive_inputs(archive_records);by_original={a['original_path']:a['path'] for a in archived}
  from .resources import resource_plan,estimate_working_bytes,environment,machine_snapshot,memory_stop_reason
  plan=resource_plan(spec,estimate_working_bytes([art]+support,self.root))
  if plan['estimated_working_bytes']>plan['machine']['additional_memory_headroom_bytes']:
   self._set(id,'resource_unavailable','Insufficient current memory for the estimated working set',error='Estimated model arrays and working copies exceed currently available host/cgroup memory headroom. Free memory or choose a smaller operation.',completed=time.time());return
  source={p.relative_to(ROOT).as_posix():sha(p) for p in sorted((ROOT/'mitsukeru').glob('*.py'))}
  if spec['operation']=='dock_candidate':
   from .docking_jobs import SCRIPTS
   source.update({f'scripts/{name}':sha(ROOT/'scripts'/name) for name in SCRIPTS})
  web={p.relative_to(ROOT).as_posix():sha(p) for p in sorted((ROOT/'web').glob('*')) if p.is_file()};manifest={'run_id':id,'request':spec,'input_artifacts':[art]+support,'training_lineage':dependencies,'archived_inputs':archived,'resource_policy':plan,'code':source,'interface':web,'python':sys.version,'executable':sys.executable,'platform':platform.platform(),'created_at':time.time()};atomic(run/'manifest.json',manifest)
  for relative,digest in source.items():
   target=run/'source'/relative;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/relative,target)
   if sha(target)!=digest:raise ValueError('Source changed while taking snapshot')
  worker_spec={'application_root':str(self.root),'execution_directory':str(run),'resource_policy':plan,'operation':spec['operation'],'parameters':spec['parameters'],'artifact_path':str(self.root/by_original[art['path']]),'metadata':art['metadata'],'supporting_artifacts':[a|{'absolute_path':str(self.root/by_original[a['path']])} for a in support],'archived_dependencies':{relative:str(self.root/path) for relative,path in by_original.items()}};atomic(run/'worker-input.json',worker_spec)
  from .runtime_paths import python_environment,python_executable
  env=python_environment(self.root);env.update(environment(plan));env.update(PYTHONDONTWRITEBYTECODE='1',PYTHONUNBUFFERED='1',TEMP=str(self.root/'temp'),TMP=str(self.root/'temp'),HF_HOME=str(self.root/'temp/hf'),MPLCONFIGDIR=str(self.root/'temp/matplotlib'))
  if os.name!='nt':env['MITSUKERU_WORKER_GROUP']='1'
  from .process_group import ProcessGroup
  p=None;reason=None;peak=0;rss=0;pressure_since=None;minimum_available=plan['machine']['memory_available_bytes'];group=ProcessGroup()
  try:
   with (run/'stdout.log').open('wb') as stdout,(run/'stderr.log').open('wb') as stderr:
    with self.lock:
     if self.stop.is_set() or self.job(id)['cancel'] or self._deadline_exceeded(spec,time.monotonic()-begin):
      status='interrupted' if self.stop.is_set() else 'cancelled' if self.job(id)['cancel'] else 'timed_out';self._set(id,status,'Stopped before worker launch',completed=time.time());return
     p=subprocess.Popen([str(python_executable(self.root)),'-B','-m','mitsukeru.worker',str(run/'worker-input.json'),str(run/'result.json')],cwd=run/'source',env=env,stdout=stdout,stderr=stderr,**group.options());group.attach(p);self.process=p;self._set(id,'running','Computing on CPU',pid=p.pid)
    while p.poll() is None:
     elapsed=time.monotonic()-begin
     try:
      parent=psutil.Process(p.pid);rss=parent.memory_info().rss+sum(c.memory_info().rss for c in parent.children(recursive=True) if c.is_running());peak=max(peak,rss)
     except (psutil.NoSuchProcess,psutil.AccessDenied):pass
     with self.lock:
      self.db.execute('UPDATE jobs SET elapsed=?,peak_rss=? WHERE id=?',(elapsed,peak,id))
      if spec['operation']=='pocket_design' and (run/'progress.json').is_file():
       try:
        progress=json.loads((run/'progress.json').read_text(encoding='utf8'))
        stage='Design '+str(progress['completed_candidates'])+'/'+str(progress['candidate_count'])+' products; '+str(progress['phase'])
        if 'conformer' in progress:stage+=' '+str(progress['conformer'])+'/'+str(progress['conformer_count'])
        self.db.execute('UPDATE jobs SET stage=? WHERE id=?',(stage,id))
       except (OSError,ValueError,KeyError):pass
      self.db.commit()
     if self.stop.is_set():reason='interrupted'
     elif self.job(id)['cancel']:reason='cancelled'
     elif self._deadline_exceeded(spec,elapsed):reason='timed_out'
     else:
      memory=machine_snapshot();minimum_available=min(minimum_available,memory['memory_available_bytes']);memory_reason=memory_stop_reason(spec,rss,memory)
      if memory_reason=='memory_exceeded':reason=memory_reason
      elif memory_reason=='memory_pressure':
       if pressure_since is None:pressure_since=time.monotonic()
       elif time.monotonic()-pressure_since>=3:reason=memory_reason
      else:pressure_since=None
     if reason:group.terminate();p.wait(timeout=10);break
     time.sleep(.1)
   group.terminate()
   if reason:self._set(id,reason,'Worker stopped: '+reason,error='No scientific result published',completed=time.time());return
   if p.returncode!=0:
    message=(run/'stderr.log').read_text(encoding='utf-8',errors='replace')[-4000:];raise RuntimeError('Scientific worker exited '+str(p.returncode)+': '+message)
   with self.lock:
    if self.job(id)['cancel']:self._set(id,'cancelled','Cancelled; result discarded',completed=time.time());return
    self._set(id,'validating','Validating result and provenance')
   self.artifact(art['id'],verify=True);self._dependencies(art)
   for a in support:self.artifact(a['id'],verify=True);self._dependencies(a)
   if any(sha(ROOT/path)!=digest for path,digest in source.items()):raise ValueError('Scientific code changed during run')
   result=json.loads((run/'result.json').read_text(encoding='utf-8'));canonical(result)
   if not isinstance(result,dict) or result.get('operation')!=spec['operation'] or result.get('success') is not True:raise ValueError('Worker returned an invalid result contract')
   value=result.get('result')
   if not isinstance(value,dict) or not value.get('endpoint') or not value.get('units') or not value.get('scope'):raise ValueError('Result is missing endpoint, units or scientific scope')
   if spec['operation']=='validate_dataset' and (type(value.get('rows')) is not int or value['rows']<=0 or value.get('unique_variants')!=value['rows']):raise ValueError('Dataset result failed integrity contract')
   docking_outputs=[]
   if spec['operation']=='pocket_design':
    from .pocket_design_jobs import validate
    validate(value,worker_spec)
    if (run/'progress.json').is_file():docking_outputs.append(run/'progress.json')
   if spec['operation']=='dock_candidate':
    from .docking_jobs import collect,load_input
    docking_input=load_input(worker_spec['artifact_path'])
    interaction_receptor=worker_spec['archived_dependencies'][docking_input['interaction_receptor']]
    ranking_template=worker_spec['archived_dependencies'][docking_input['ranking_template']['path']] if docking_input.get('ranking_template') else None
    ranking_receptor=worker_spec['archived_dependencies'][docking_input['receptor_files'][1]]
    if value!=collect(docking_input,run/'docking',interaction_receptor,ranking_template,ranking_receptor):raise ValueError('Docking results do not match generated poses')
    docking_outputs=[p for p in (run/'docking').rglob('*') if p.is_file()]
   if spec['operation']=='predict_variants':
    from .variant_jobs import validate_result
    validate_result(value,spec['parameters'],self.root)
   if spec['operation']=='predict_hit':
    from .contracts import validate_hit_result
    validate_hit_result(value,spec['parameters'],self.root/art['path'])
    predictions=value.get('predictions')
    if value.get('probability') is not False or not isinstance(predictions,list) or not predictions:raise ValueError('HIT score contract failed')
    for item in predictions:
     if not isinstance(item.get('target'),str) or type(item.get('score')) not in (int,float) or not math.isfinite(item['score']) or item.get('predicted_binding_hit')!=(item['score']>=value['threshold']):raise ValueError('Invalid target score or threshold decision')
   if spec['operation']=='analyze_candidates':
    from .chemistry import validate_result
    affinity_model=None;binding_classifier=None
    for extra in support[2:]:
     if extra['metadata'].get('format')=='binding-classifier.v2':
      from .binding_classifier import BindingClassifier
      binding_classifier=BindingClassifier(self.root,self.root/extra['path'])
     else:
      from .affinity import AffinityModel
      affinity_model=AffinityModel(self.root,self.root/extra['path'])
    validate_result(value,self.root/art['path'],self.root/support[1]['path'],affinity_model,binding_classifier)
   outputs={name:{'path':p.relative_to(self.root).as_posix(),'sha256':sha(p),'bytes':p.stat().st_size} for name,p in [('result',run/'result.json'),('manifest',run/'manifest.json'),('stdout',run/'stdout.log'),('stderr',run/'stderr.log')]}
   for p in docking_outputs:
    outputs[p.relative_to(run).as_posix()]={'path':p.relative_to(self.root).as_posix(),'sha256':sha(p),'bytes':p.stat().st_size}
   for archive in archived:outputs['input:'+archive['original_path']]={k:archive[k] for k in ['path','sha256','bytes']}
   for relative,digest in source.items():
    pth=run/'source'/relative;outputs['source:'+relative]={'path':pth.relative_to(self.root).as_posix(),'sha256':digest,'bytes':pth.stat().st_size}
   receipt={'schema':'mitsukeru.run-receipt.v1','run_id':id,'manifest_sha256':sha(run/'manifest.json'),'manifest':manifest,'outputs':outputs,'result':result,'resource_usage':{'wall_seconds':time.monotonic()-begin,'peak_sampled_process_tree_rss_bytes':peak,'sampling_interval_seconds':.1,'minimum_available_memory_bytes':minimum_available,'resource_policy':plan,'memory_enforcement':'Optional admin RSS cap only; otherwise sustained critical host/cgroup pressure protection. Sampled estimates, not an OS allocation guarantee'},'completed_at':time.time()}
   atomic(run/'receipt.json',receipt)
   with self.lock:
    if self.job(id)['cancel'] or self.stop.is_set() or self._deadline_exceeded(spec,time.monotonic()-begin):
     status='interrupted' if self.stop.is_set() else 'cancelled' if self.job(id)['cancel'] else 'timed_out';self._set(id,status,'Stopped during validation; result withheld',completed=time.time());return
    self._set(id,'complete','Complete: validated receipt',receipt=canonical(receipt),receipt_hash=sha(run/'receipt.json'),completed=time.time(),elapsed=time.monotonic()-begin,peak_rss=peak)
  finally:
   try:
    group.terminate()
    if p is not None and p.poll() is None:self._kill(p)
   finally:group.close()
   self.process=None;self.active_id=None
 def close(self):
  self.stop.set()
  if self.worker:self.worker.join(timeout=20)
  if self.worker and self.worker.is_alive():raise RuntimeError('Worker did not stop; state lock retained')
  with self.lock:self.db.close()
  self.lease.close()




