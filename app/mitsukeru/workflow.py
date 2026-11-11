"""Oncology study context, candidate versions and decision history."""
import pathlib,json,uuid,time,re,csv,io
from .foundation import ROOT,sha,canonical,atomic
TARGETS=['EGFR','ERBB2','BRAF','ALK','MET','KIT','PIK3CA','AKT1','KRAS','ESR1']
class Workflow:
 def __init__(self,f):
  self.f=f;self.root=f.root;self.path=self.root/'data/targets/catalog.json';self.catalog=json.loads(self.path.read_text(encoding='utf-8'))
  if {t['symbol'] for t in self.catalog['targets']}!=set(TARGETS) or len(self.catalog['targets'])!=10:raise ValueError('The ten-target catalog is incomplete')
  self.targets={t['symbol']:t for t in self.catalog['targets']};self.catalog_hash=sha(self.path)
  from .structure_data import StructureData
  self.structure_data=StructureData(self.root,self.catalog) if (self.root/'data/geometry/index.json').exists() else None
  for target in self.targets.values():
   if not target['uniprot']['reviewed'] or target['uniprot']['taxon_id']!=9606 or len(target['sequence'])!=target['length']:raise ValueError('Target identity validation failed')
   for s in target['structures']:s.setdefault('id',target['accession']+'-AF');self._verify_file(s)
  from .contracts import load_hit_model
  self.model=next(a for a in f.artifacts() if a['kind']=='model' and a['name'].startswith('Oncology binding'))
  z=load_hit_model(self.root/self.model['path']);self.rows=list(map(str,z['target_ids']))
  coverage=self.root/'data/targets/binding-coverage.json';self.metrics=json.loads(coverage.read_text(encoding='utf-8'))['classification_family_metrics'] if coverage.exists() else {}
  self.affinity_id=None;self.affinity_rows={}
  phase4=self.root/'models/phase4/affinity.json'
  if phase4.exists():
   self.affinity_rows=json.loads(phase4.read_text(encoding='utf-8'))['rows']
   deps=[{'path':'models/phase4/affinity-arrays.npz','sha256':sha(self.root/'models/phase4/affinity-arrays.npz')}]
   for relative in ['data/provenance/affinity.json','data/validation/affinity.json']:
    if (self.root/relative).exists():deps.append({'path':relative,'sha256':sha(self.root/relative)})
   self.affinity_id=f.register('model','Onco affinity / scaffold-held-out CPU circuit',phase4,{'source':'ChEMBL human single-protein confidence9 biochemical Kd assays','endpoint':'Biochemical Kd and calibrated 100nM binding estimate','units':'pKd and nM; calibrated hit probability only with adequate support','scope':'Internal scaffold-held-out research model. Not pocket-conditioned, prospective validation or biological specificity. Unsupported rows abstain.','dependencies':deps})
  self.binding_classifier_id=None;self.binding_classifier_rows={}
  binding_path=self.root/'models/affinity-censored-upgrade/model.json'
  if binding_path.exists():
   self.binding_classifier_rows=json.loads(binding_path.read_text(encoding='utf-8'))['rows']
   deps=[]
   for relative in ['models/affinity-censored-upgrade/arrays.npz','data/provenance/binding.json','data/validation/binding.json']:
    deps.append({'path':relative,'sha256':sha(self.root/relative)})
   self.binding_classifier_id=f.register('model','Oncology interval-aware binding classifier',binding_path,{'format':'binding-classifier.v2','source':'ChEMBL37 human confidence9 Kd assays; exact and logically definitive bounds','endpoint':'Biochemical Kd<=100nM classification','units':'uncalibrated kernel score; probability only with target calibration','scope':'Internal scaffold holdout, not exact affinity, external confirmation or clinical efficacy','dependencies':deps})
  self.source_files=self._files()
  self.catalog_id=f.register('protocol','Ten human oncology targets / structures',self.path,{'source':'UniProt reviewed human canonical entries, AlphaFold DB and RCSB PDB','endpoint':'Target identity and structure context','units':'canonical residue numbering; Angstrom coordinates; pLDDT only for predicted structures','scope':'Source and sequence identity, not validated binding efficacy. Experimental entity mappings do not guarantee complete atomic residue mapping.','dependencies':self.source_files})
  with f.lock:
   f.db.executescript('''CREATE TABLE IF NOT EXISTS studies(id TEXT PRIMARY KEY,name TEXT NOT NULL,context TEXT NOT NULL,revision INTEGER NOT NULL,created REAL NOT NULL,updated REAL NOT NULL);
   CREATE TABLE IF NOT EXISTS archived_studies(id TEXT PRIMARY KEY,archived_at REAL NOT NULL,reason TEXT NOT NULL);
   CREATE TABLE IF NOT EXISTS study_events(seq INTEGER PRIMARY KEY AUTOINCREMENT,study_id TEXT NOT NULL,kind TEXT NOT NULL,payload TEXT NOT NULL,at REAL NOT NULL);
   CREATE TABLE IF NOT EXISTS candidates(id TEXT PRIMARY KEY,study_id TEXT NOT NULL,name TEXT NOT NULL,smiles TEXT NOT NULL,original_smiles TEXT NOT NULL,source TEXT NOT NULL,created REAL NOT NULL,UNIQUE(study_id,smiles));
   CREATE TRIGGER IF NOT EXISTS no_study_event_update BEFORE UPDATE ON study_events BEGIN SELECT RAISE(ABORT,'Study events are append only'); END;
   CREATE TRIGGER IF NOT EXISTS no_study_event_delete BEFORE DELETE ON study_events BEGIN SELECT RAISE(ABORT,'Study events are append only'); END;
   ''');f.db.commit()
 def _verify_file(self,entry):
  p=(self.root/entry['path']).resolve()
  if not p.is_relative_to(self.root) or not p.is_file() or sha(p)!=entry['sha256']:raise ValueError('Target source changed or missing: '+entry['path'])
  return p
 def _files(self):
  files=[]
  for t in self.targets.values():
   files.append({'path':t['uniprot']['path'],'sha256':t['uniprot']['sha256']})
   for s in t['structures']:
    files.append({'path':s['path'],'sha256':s['sha256']})
    for key in ['metadata','entry']:
     if s.get(key+'_path'):files.append({'path':s[key+'_path'],'sha256':s[key+'_sha256']})
    for entity in s.get('verified_mapping',{}).get('entities',[]):files.append({'path':entity['entity_path'],'sha256':entity['entity_sha256']})
  coverage=self.root/'data/targets/binding-coverage.json'
  if coverage.exists():files.append({'path':coverage.relative_to(self.root).as_posix(),'sha256':sha(coverage)})
  return files
 def check(self):
  if sha(self.path)!=self.catalog_hash:raise ValueError('Target catalog changed; restart to register the new version')
  for item in self.source_files:self._verify_file(item)
 def variants(self,symbol):
  seq=self.targets[symbol]['sequence'];out=[{'id':'WT','label':'WT / canonical reference','model_row':symbol if symbol in self.rows else None,'canonical_mapping':'canonical reference'}]
  for row in self.rows:
   if row.startswith(symbol+'('):
    label=row[len(symbol)+1:-1];m=re.fullmatch(r'([A-Z])(\d+)([A-Z])',label);verified=bool(m and int(m[2])<=len(seq) and seq[int(m[2])-1]==m[1]);out.append({'id':label,'label':label,'model_row':row,'canonical_mapping':'single substitution verified' if verified else 'assay label only; canonical residue mapping unresolved'})
  for row,entry in self.affinity_rows.items():
   if entry['status']=='available' and row.startswith(symbol+'('):
    label=row[len(symbol)+1:-1]
    if label not in {v['id'] for v in out}:out.append({'id':label,'label':label,'model_row':None,'canonical_mapping':'single substitution verified'})
  for structure in self.targets[symbol]['structures']:
   state=structure.get('receptor_state')
   if state and state['variant'] not in {v['id'] for v in out}:
    label=state['variant']
    mapping='single substitution verified' if re.fullmatch(r'[A-Z]\d+[A-Z]',label) else 'experimental receptor state verified'
    out.append({'id':label,'label':label,'model_row':None,'canonical_mapping':mapping})
  for variant in out:
   row=symbol if variant['id']=='WT' else symbol+'('+variant['id']+')';entry=self.affinity_rows.get(row,{})
   variant['affinity_model_row']=row if entry.get('status')=='available' else None;variant['calibrated_affinity_probability']=bool(entry.get('calibration'));variant['binding_classifier_row']=row if row in self.binding_classifier_rows else None
  return out
 def board(self):
  self.check();out=[]
  for symbol in TARGETS:
   t=self.targets[symbol];variants=self.variants(symbol);out.append(t|{'variants':variants,'coverage':{'structure_count':len(t['structures']),'sequence_verified':True,'binding_model':symbol in self.rows,'model_rows':sum(v['model_row'] is not None for v in variants),'family_metrics':self.metrics.get(symbol),'calibrated_probability':any(v.get('calibrated_affinity_probability') for v in variants),'affinity_model_rows':[v['affinity_model_row'] for v in variants if v.get('affinity_model_row')],'binding_classifier_rows':[v['binding_classifier_row'] for v in variants if v.get('binding_classifier_row')],'docking':False,'generation':False},'next_action':'Create a study, inspect the structure context and import molecules','prediction_scope':'Experimental biochemical binding score for represented assay rows' if symbol in self.rows else 'Binding prediction unavailable; molecular profiling and study preparation available'})
  return {'targets':out,'catalog_sha256':self.catalog_hash,'scope':'Oncology-only target panel; structure availability and predictive coverage are distinct'}
 def _event(self,id,kind,value):self.f.db.execute('INSERT INTO study_events(study_id,kind,payload,at) VALUES(?,?,?,?)',(id,kind,canonical(value),time.time()))
 def _context(self,body):
  symbol=body.get('target');variant=body.get('variant','WT');structure=body.get('structure_id')
  if symbol not in self.targets:raise ValueError('Choose one of the ten oncology targets')
  if not isinstance(variant,str) or len(variant)>80:raise ValueError('Invalid variant')
  known={v['id']:v for v in self.variants(symbol)}
  if variant not in known:
   m=re.fullmatch(r'([ACDEFGHIKLMNPQRSTVWY])(\d+)([ACDEFGHIKLMNPQRSTVWY])',variant);seq=self.targets[symbol]['sequence']
   if not m or not 1<=int(m[2])<=len(seq) or seq[int(m[2])-1]!=m[1] or m[1]==m[3]:raise ValueError('Custom variant must match a real canonical residue, e.g. L858R')
   mapping={'id':variant,'model_row':None,'canonical_mapping':'single substitution verified; no trained assay row'}
  else:mapping=known[variant]
  structures=self.targets[symbol]['structures'];structure=structure or structures[0]['id']
  if structure not in [s['id'] for s in structures]:raise ValueError('Structure does not belong to this target')
  if body.get('pocket_id') is not None and not self.structure_data:raise ValueError('Computed pockets are unavailable for this study context')
  state=next(s for s in structures if s['id']==structure).get('receptor_state')
  if state and variant!=state['variant']:raise ValueError('Choose '+state['variant']+' for this experimental receptor state')
  return {'target':symbol,'accession':self.targets[symbol]['accession'],'variant':variant,**({'receptor_state':state} if state else {}),'variant_mapping':mapping['canonical_mapping'],'model_row':mapping['model_row'],'affinity_model_row':mapping.get('affinity_model_row'),'binding_classifier_row':mapping.get('binding_classifier_row'),'structure_id':structure,'structure_role':state['label'] if state else 'Reference context only; selected mutation is not modeled into these coordinates','pocket':self.structure_data.pocket_context(symbol,structure,body.get('pocket_id')) if self.structure_data else None,'pocket_scope':'Computed cavity is structural context; binding kernel is not pocket-conditioned','catalog_id':self.catalog_id,'catalog_sha256':self.catalog_hash}
 def create(self,body):
  if not isinstance(body,dict) or set(body)-{'name','target','variant','structure_id','pocket_id'}:raise ValueError('Unsupported study fields')
  name=body.get('name','')
  if not isinstance(name,str) or not 1<=len(name.strip())<=120:raise ValueError('Study name must be1-120characters')
  self.check();context=self._context(body);id=uuid.uuid4().hex;now=time.time()
  with self.f.lock:self.f.db.execute('INSERT INTO studies VALUES(?,?,?,?,?,?)',(id,name.strip(),canonical(context),1,now,now));self._event(id,'created',{'name':name.strip(),'context':context});self.f.db.commit()
  return self.study(id)
 def study(self,id):
  with self.f.lock:
   row=self.f.db.execute('SELECT * FROM studies WHERE id=?',(id,)).fetchone()
   if row is None:raise KeyError('Unknown study')
   d=dict(row);d['context']=json.loads(d['context']);d['candidates']=[dict(r) for r in self.f.db.execute('SELECT * FROM candidates WHERE study_id=? ORDER BY created,id',(id,))];d['history']=[dict(r)|{'payload':json.loads(r['payload'])} for r in self.f.db.execute('SELECT * FROM study_events WHERE study_id=? ORDER BY seq',(id,))]
  d['stage']='Import candidates' if not d['candidates'] else 'Evaluate selected candidates';d['candidate_count']=len(d['candidates']);return d
 def studies(self):
  with self.f.lock:ids=[r[0] for r in self.f.db.execute('SELECT id FROM studies WHERE id NOT IN (SELECT id FROM archived_studies) ORDER BY updated DESC')]
  return [self.study(id) for id in ids]
 def context(self,id,body):
  if not isinstance(body,dict) or set(body)-{'revision','variant','structure_id','pocket_id'} or type(body.get('revision')) is not int:raise ValueError('Provide current revision and variant/structure context')
  self.check()
  with self.f.lock:
   old=self.study(id)
   if body['revision']!=old['revision']:raise ValueError('Study changed in another tab; refresh before editing')
   merged=old['context']|body
   if 'pocket_id' not in body and body.get('structure_id',old['context']['structure_id'])==old['context']['structure_id']:merged['pocket_id']=old['context'].get('pocket',{}).get('id') if old['context'].get('pocket') else None
   context=self._context(merged)
   self.f.db.execute('UPDATE studies SET context=?,revision=revision+1,updated=? WHERE id=?',(canonical(context),time.time(),id));self._event(id,'context_changed',context);self.f.db.commit()
  return self.study(id)
 def import_candidates(self,id,body):
  from rdkit import Chem
  if not isinstance(body,dict) or set(body)-{'text','source','revision'} or not isinstance(body.get('text'),str) or len(body['text'])>200000:raise ValueError('Provide candidate text under200KB')
  if type(body.get('revision')) is not int:raise ValueError('Provide the current integer study revision')
  source=body.get('source','Researcher import')
  if not isinstance(source,str) or not 1<=len(source.strip())<=300:raise ValueError('Provide a short candidate source description')
  rows=[];errors=[];text=body['text'].lstrip('\ufeff');lines=[line for line in text.splitlines() if line.strip()];records=[]
  header=next(csv.reader([lines[0]]),[]) if lines else []
  normalized=[v.strip().lower() for v in header]
  if normalized in [['name','smiles'],['smiles','name'],['smiles']]:
   try:
    reader=csv.reader(io.StringIO(text.lstrip('\r\n \t')),strict=True);next(reader)
    for n,fields in enumerate(reader,2):
     if not fields:continue
     if len(fields)!=len(normalized):errors.append('Row '+str(n)+': CSV fields do not match the header');continue
     value=dict(zip(normalized,fields));records.append((n,value.get('name','Candidate '+str(n)).strip(),value['smiles'].strip()))
     if len(records)>200:raise ValueError('Import at most200molecules per batch')
   except csv.Error:raise ValueError('Malformed CSV; use a name,smiles header with properly quoted fields')
  else:
   if len(lines)>200:raise ValueError('Import at most200molecules per batch')
   for n,line in enumerate(text.splitlines(),1):
    if not line.strip():continue
    fields=line.strip().split('\t')
    if len(fields)==1:records.append((n,'Candidate '+str(n),fields[0]))
    elif len(fields)==2:records.append((n,fields[0],fields[1]))
    else:errors.append('Row '+str(n)+': use name TAB SMILES, one SMILES, or headed name,smiles CSV')
  for n,name,smiles in records:
   mol=Chem.MolFromSmiles(smiles)
   if mol is None or mol.GetNumAtoms()==0 or any(a.GetAtomicNum()==0 or a.HasQuery() for a in mol.GetAtoms()) or not name.strip() or len(name)>120:errors.append('Row '+str(n)+': invalid molecule or name');continue
   rows.append({'name':name.strip(),'smiles':Chem.MolToSmiles(mol),'original_smiles':smiles,'id':uuid.uuid4().hex})
  if errors:raise ValueError('; '.join(errors[:12]))
  if not rows or len(rows)>200:raise ValueError('Import1-200molecules per batch; selection is not limited to six')
  with self.f.lock:
   study=self.study(id)
   if body.get('revision')!=study['revision']:raise ValueError('Study changed; refresh before importing')
   added=[];duplicates=0
   for row in rows:
    cursor=self.f.db.execute('INSERT OR IGNORE INTO candidates VALUES(?,?,?,?,?,?,?)',(row['id'],id,row['name'],row['smiles'],row['original_smiles'],source,time.time()))
    if cursor.rowcount:added.append(row['id'])
    else:duplicates+=1
   self.f.db.execute('UPDATE studies SET revision=revision+1,updated=? WHERE id=?',(time.time(),id));self._event(id,'candidates_imported',{'ids':added,'duplicates_merged':duplicates,'source':source});self.f.db.commit()
  return {'study':self.study(id),'added':len(added),'duplicates_merged':duplicates}
 def evaluate(self,id,body):
  if not isinstance(body,dict) or set(body)-{'candidate_ids','budget_minutes','memory_mb','threads','revision'}:raise ValueError('Unsupported evaluation fields')
  if type(body.get('revision')) is not int:raise ValueError('Provide the current integer study revision')
  with self.f.lock:
   self.check();study=self.study(id)
   if study['context']['catalog_sha256']!=self.catalog_hash or study['context']['catalog_id']!=self.catalog_id:raise ValueError('Study references an older target catalog. Review and save the context to migrate explicitly before evaluating.')
   ids=body.get('candidate_ids');available={c['id']:c for c in study['candidates']}
   if body.get('revision')!=study['revision']:raise ValueError('Study changed; refresh before evaluation')
   if not isinstance(ids,list) or not 1<=len(ids)<=200 or any(not isinstance(i,str) for i in ids) or len(set(ids))!=len(ids) or any(i not in available for i in ids):raise ValueError('Choose1-200unique candidates belonging to this study')
   target=self.targets[study['context']['target']];structure=next(s for s in target['structures'] if s['id']==study['context']['structure_id']);self._verify_file(structure)
   snapshot={'schema':'oncology-candidates.v1','study_id':id,'revision':study['revision'],'name':study['name'],'context':study['context'],'candidates':[available[i] for i in ids],'target_sequence':target['sequence'],'structure':structure,'catalog_sha256':self.catalog_hash}
   snapshot_id=uuid.uuid4().hex;path=self.f.workspace_data_root/'studies'/id/(snapshot_id+'.json');path.parent.mkdir(parents=True,exist_ok=True);atomic(path,snapshot)
   artifact=self.f.register('dataset',study['name']+' / candidates r'+str(study['revision'])+' '+snapshot_id[:6],path,{'source':'Versioned researcher candidate import and verified oncology target catalog','endpoint':'Molecular descriptors and represented biochemical binding endpoint','units':'descriptor-specific units; raw HIT kernel score','scope':'Experimental chemistry profiling; no docking/ADMET/clinical claim. Structure context does not condition the binding kernel.','format':'oncology-candidates.v1','dependencies':[{'path':structure['path'],'sha256':structure['sha256']}]+([{'path':study['context']['pocket']['result_path'],'sha256':study['context']['pocket']['result_sha256']},{'path':study['context']['pocket']['alpha_spheres_path'],'sha256':study['context']['pocket']['alpha_spheres_sha256']}]+([{'path':study['context']['pocket']['depth']['result_path'],'sha256':study['context']['pocket']['depth']['sha256']}] if study['context']['pocket'].get('depth') else []) if study['context'].get('pocket') else [])})
   request={'operation':'analyze_candidates','artifact_ids':[artifact,self.catalog_id,self.model['id']]+([self.affinity_id] if self.affinity_id else [])+([self.binding_classifier_id] if self.binding_classifier_id else []),'parameters':{},**{k:body[k] for k in ['budget_minutes','memory_mb','threads'] if k in body}}
   job=self.f.submit(request)
   with self.f.lock:self._event(id,'evaluation_submitted',{'job_id':job['id'],'snapshot_id':artifact,'candidate_ids':ids,'context':study['context']});self.f.db.commit()
   return job
 def decide(self,id,body):
  if not isinstance(body,dict) or set(body)-{'job_id','candidate_id','decision','notes'} or body.get('decision') not in ('shortlist','discard','review'):raise ValueError('Choose shortlist, discard or review')
  study=self.study(id)
  if not isinstance(body.get('job_id'),str) or body['job_id'] not in [e['payload'].get('job_id') for e in study['history'] if e['kind']=='evaluation_submitted']:raise ValueError('Choose an evaluation submitted from this study')
  job=self.f.job(body.get('job_id'))
  if not job.get('receipt') or job['request']['operation']!='analyze_candidates':raise ValueError('Decision needs a completed verified study evaluation')
  result=job['receipt']['result']['result']
  if result.get('study_id')!=id or body.get('candidate_id') not in [r['id'] for r in result['candidates']]:raise ValueError('Candidate/result does not belong to this study')
  notes=body.get('notes','')
  if not isinstance(notes,str) or len(notes)>2000:raise ValueError('Notes must be under2000characters')
  with self.f.lock:self._event(id,'decision',body);self.f.db.commit()
  return self.study(id)
 def export(self,id):
  study=self.study(id);runs=[];docking=[]
  for event in study['history']:
   if event['kind'] in ('evaluation_submitted','docking_submitted'):
    job=self.f.job(event['payload']['job_id']);collection=runs if event['kind']=='evaluation_submitted' else docking;collection.append({'id':job['id'],'status':job['status'],'receipt':job.get('receipt'),'integrity_error':job.get('integrity_error')})
  return {'schema':'mitsukeru.study.v1','study':study,'evaluations':runs,'docking':docking,'exported_at':time.time(),'scope':'Research preparation, descriptors and experimental binding scores; researcher decisions are not validated HIT discoveries'}
 def structure(self,symbol,id):
  if symbol not in self.targets:raise KeyError('Unknown target')
  found=next((s for s in self.targets[symbol]['structures'] if s['id']==id),None)
  if found is None:raise KeyError('Unknown target structure')
  return self._verify_file(found)
