"""Loopback-only Phase 1 API and bounded static interface."""
import argparse,json,pathlib,re,signal,threading,sys,math
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from urllib.parse import urlsplit,unquote
import mimetypes
from .foundation import Foundation,ROOT
from .seed import seed
def parse_json_body(raw):
 def finite_float(text):
  value=float(text)
  if not math.isfinite(value):raise ValueError('JSON numbers must be finite')
  return value
 def pairs(items):
  out={}
  for key,value in items:
   if key in out:raise ValueError('JSON fields must not be duplicated')
   out[key]=value
  return out
 def constant(text):raise ValueError('JSON numbers must be finite')
 try:return json.loads(raw,parse_float=finite_float,parse_constant=constant,object_pairs_hook=pairs)
 except (RecursionError,UnicodeError) as exc:raise ValueError('Malformed or excessively nested JSON') from exc

class Server(ThreadingHTTPServer):daemon_threads=True

def create_server(f,port,internal_access_token=None):
 from .workflow import Workflow
 workflow=Workflow(f) if (f.root/'data/targets/catalog.json').exists() else None
 from .variant_jobs import register_variant_model
 variant_model_id=register_variant_model(f)
 class Handler(BaseHTTPRequestHandler):
  def log_message(self,*args):pass
  def send(self,status,value,ctype='application/json'):
   raw=json.dumps(value,allow_nan=False).encode() if ctype=='application/json' else value
   try:
    self.send_response(status);self.send_header('Content-Type',ctype);self.send_header('Content-Length',str(len(raw)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self' 'unsafe-eval'; style-src 'self' 'unsafe-inline'; connect-src 'self' data: blob:; img-src 'self' data: blob:; media-src 'self' blob:; worker-src 'self' blob:; frame-ancestors 'none'; base-uri 'none'");self.end_headers();self.wfile.write(raw)
   except ConnectionError:
    # Navigation may close the browser socket while geometry is being sent.
    self.close_connection=True
  def origin(self):
   if internal_access_token is not None:
    import hmac
    if not hmac.compare_digest(self.headers.get('X-Mitsukeru-Internal-Key',''),internal_access_token):raise PermissionError('Workspace gateway authentication required')
   host=self.headers.get('Host','');expected='127.0.0.1:'+str(self.server.server_port)
   if host!=expected:raise PermissionError('Use the local 127.0.0.1 service address')
   origin=self.headers.get('Origin')
   if origin and origin!='http://'+expected:raise PermissionError('Cross-origin access denied')
  def do_GET(self):
   try:
    self.origin();path=urlsplit(self.path).path
    if path=='/api/health':return self.send(200,{'service':'mitsukeru-phase1-foundation','version':'4.0','phase':4,'target_count':len(workflow.targets) if workflow else 0,'workers':1,'default_budget_minutes':None,'maximum_budget_minutes':None,'resources':f.resource_status(),'authentication':'loopback prototype','root':str(f.root)})
    if path=='/api/docking/references':
     from .docking_jobs import references
     return self.send(200,{'references':references(f.root)})
    if path=='/api/artifacts':return self.send(200,{'artifacts':f.artifacts()})
    if path=='/api/jobs':return self.send(200,{'jobs':f.job_summaries()})
    if path=='/api/targets' and workflow:return self.send(200,workflow.board())
    if path=='/api/studies' and workflow:return self.send(200,{'studies':workflow.studies()})
    study_match=re.fullmatch(r'/api/studies/([a-f0-9]{32})(?:/(export))?',path)
    if study_match and workflow:return self.send(200,workflow.export(study_match[1]) if study_match[2] else workflow.study(study_match[1]))
    structure_match=re.fullmatch(r'/api/targets/([A-Z0-9]+)/structures/([A-Za-z0-9_-]+)',path)
    if structure_match and workflow:return self.send(200,workflow.structure(structure_match[1],structure_match[2]).read_bytes(),'chemical/x-pdb')
    structure_data_match=re.fullmatch(r'/api/targets/([A-Z0-9]+)/structures/([A-Za-z0-9_-]+)/(geometry|pockets)(?:/(\d+)/spheres)?',path)
    if structure_data_match and workflow and workflow.structure_data:
     symbol,structure_id,op,number=structure_data_match.groups()
     if number and op=='pockets':return self.send(200,workflow.structure_data.spheres(symbol,structure_id,int(number)).encode('utf-8'),'chemical/x-pdb')
     return self.send(200,workflow.structure_data.geometry_public(symbol,structure_id) if op=='geometry' else workflow.structure_data.pockets(symbol,structure_id))
    electro_match=re.fullmatch(r'/api/targets/([A-Z0-9]+)/structures/([A-Za-z0-9_-]+)/electrostatics(?:/(potential.dx))?',path)
    if electro_match and workflow and workflow.structure_data:
     from .electrostatics import ElectrostaticsData
     target,sid,grid=electro_match.groups();workflow.structure_data.source(target,sid);electro=ElectrostaticsData(f.root)
     return self.send(200,electro.potential_path(target,sid).read_bytes(),'text/plain') if grid else self.send(200,electro.metadata(target,sid))
    if path=='/api/models/affinity':
     model=f.root/'models/phase4/affinity.json'
     if not model.exists():return self.send(200,{'status':'unavailable'})
     from .foundation import sha
     data=json.loads(model.read_text(encoding='utf-8'));return self.send(200,{'status':'available','model_sha256':sha(model),'circuit':data['circuit'],'rows':{k:{x:v.get(x) for x in ['status','counts','reason','validation','nominal_coverage','calibration_sample_count']} for k,v in data['rows'].items()},'scope':data['scope']})
    if path=='/api/benchmarks/admet':
     benchmark=f.root/'data/validation/admet.json'
     return self.send(200,json.loads(benchmark.read_text(encoding='utf-8')) if benchmark.is_file() else {})
    if path=='/api/benchmarks/variants':
     if variant_model_id:
      report=json.loads((f.root/'data/validation/variants.json').read_text(encoding='utf-8'));return self.send(200,report|{'test':report['evaluations']['old_test500_exploratory'],'fresh_internal_holdout':report['evaluations']['fresh_internal_holdout']})
     return self.send(200,json.loads((f.root/'data/validation/variants.json').read_text(encoding='utf-8')))

    if path=='/api/benchmarks/binding':return self.send(200,json.loads((f.root/'data/validation/binding.json').read_text(encoding='utf-8')))
    if path=='/api/benchmarks/affinity':return self.send(200,json.loads((f.root/'data/validation/affinity.json').read_text(encoding='utf-8')))
    m=re.fullmatch(r'/api/jobs/([a-f0-9]{32})(?:/(events|receipt|logs|contact-geometry))?',path)
    if m:
     id,op=m.groups();job=f.job(id)
     if op=='contact-geometry':
      if job['status']!='complete' or not job['receipt'] or job['request']['operation']!='dock_candidate':return self.send(409,{'error':'Verified completed docking required'})
      from .docking_jobs import contact_geometry
      return self.send(200,contact_geometry(f.root,job['receipt']))
     if op=='events':return self.send(200,{'events':f.events(id)})
     if op=='receipt':
      if not job['receipt']:return self.send(409,{'error':'No verified completed receipt is available'})
      return self.send(200,job['receipt'])
     if op=='logs':
      run=f.state/'runs'/id
      return self.send(200,{name:(run/name).read_text(encoding='utf-8',errors='replace')[-12000:] if (run/name).exists() else '' for name in ['stdout.log','stderr.log']})
     return self.send(200,job)
    if not path.startswith('/api/'):
     requested=unquote(path)
     if requested.startswith('/mitsukeru/'):requested=requested[len('/mitsukeru'):]
     if requested in ('/','/mitsukeru'):requested='/index.html'
     relative=requested.lstrip('/');candidate=(ROOT/'web'/relative).resolve();webroot=(ROOT/'web').resolve()
     allowed={'.html','.js','.css','.svg','.jpg','.jpeg','.png','.ttf','.woff','.woff2','.mp4','.ico','.txt'}
     if candidate.is_relative_to(webroot) and candidate.is_file() and candidate.suffix.lower() in allowed:
      ctype={'.js':'application/javascript','.css':'text/css','.html':'text/html','.ttf':'font/ttf','.svg':'image/svg+xml','.mp4':'video/mp4'}.get(candidate.suffix.lower(),mimetypes.guess_type(candidate.name)[0] or 'application/octet-stream')
      return self.send(200,candidate.read_bytes(),ctype)
    return self.send(404,{'error':'Not found'})
   except PermissionError as exc:self.send(403,{'error':str(exc)})
   except KeyError:self.send(404,{'error':'The requested research record was not found.'})
   except (ValueError,TypeError) as exc:self.send(422,{'error':str(exc)})
   except Exception as exc:self.send(500,{'error':str(exc)})
  def do_POST(self):
   try:
    self.origin();length=int(self.headers.get('Content-Length','0'))
    if not 0<length<=1000000 or self.headers.get_content_type()!='application/json':raise ValueError('Expected JSON body under1MB')
    body=parse_json_body(self.rfile.read(length));path=urlsplit(self.path).path
    measurement_match=re.fullmatch(r'/api/targets/([A-Z0-9]+)/structures/([A-Za-z0-9_-]+)/measure',path)
    if measurement_match and workflow and workflow.structure_data:return self.send(200,workflow.structure_data.measure(measurement_match[1],measurement_match[2],body))
    if path=='/api/variants/evaluate':
     if not variant_model_id:raise ValueError('The structure-aware variant model is unavailable')
     return self.send(202,f.submit({'operation':'predict_variants','artifact_ids':[variant_model_id],'parameters':body}))
    if path=='/api/variants/predict':
     if not isinstance(body,dict) or set(body)!={'target','mutants'}:raise ValueError('Provide target and mutants')
     if not variant_model_id:raise ValueError('The packaged PTEN model is unavailable')
     from .variants_upgrade import VariantModel
     return self.send(200,VariantModel(f.root).predict(body['target'],body['mutants']))
    if path=='/api/candidates/evidence':
     fields={'smiles','target','variant'}
     if not isinstance(body,dict) or set(body) not in (fields,fields|{'study_id','candidate_id'}) or any(not isinstance(v,str) for v in body.values()):
      raise ValueError('Provide a molecule and the selected target and variant')
     from .admet import predict
     from .selectivity import measured_panel,measured_pkis2,measured_lincs
     result={'admet':predict(body['smiles'],f.root/'models/phase5-admet'),
             'selectivity':measured_panel(f.root,body['smiles'],body['target'],body['variant']),
             'matched_inhibition':measured_pkis2(f.root,body['smiles'],body['variant']),
             'matched_lincs':measured_lincs(f.root,body['smiles'],body['variant'])}
     if 'study_id' in body and workflow:
      from .study_evidence import collect
      result['study_evidence']=collect(workflow,**body)
     return self.send(200,result)
    if path=='/api/design/fragments':
     from .fragment_design import enumerate_candidates
     return self.send(200,enumerate_candidates(body,workflow.structure_data if workflow else None))
    if path=='/api/studies' and workflow:return self.send(201,workflow.create(body))
    design_match=re.fullmatch(r'/api/studies/([a-f0-9]{32})/design',path)
    if design_match and workflow:
     from .pocket_design_jobs import submit
     return self.send(202,submit(workflow,design_match[1],body))
    functional_match=re.fullmatch(r'/api/studies/([a-f0-9]{32})/esr1-functional',path)
    if functional_match and workflow:
     from .esr1_functional_jobs import submit
     return self.send(202,submit(workflow,functional_match[1],body))
    docking_match=re.fullmatch(r'/api/studies/([a-f0-9]{32})/dock',path)
    if docking_match and workflow:
     from .docking_jobs import submit
     return self.send(202,submit(workflow,docking_match[1],body))
    study_match=re.fullmatch(r'/api/studies/([a-f0-9]{32})/(context|candidates|evaluate|decisions)',path)
    if study_match and workflow:
     method={'context':workflow.context,'candidates':workflow.import_candidates,'evaluate':workflow.evaluate,'decisions':workflow.decide}[study_match[2]]
     return self.send(202 if study_match[2]=='evaluate' else 200,method(study_match[1],body))
    if path=='/api/jobs':return self.send(202,f.submit(body))
    m=re.fullmatch(r'/api/jobs/([a-f0-9]{32})/cancel',path)
    if m and body=={}:return self.send(200,f.cancel(m[1]))
    return self.send(404,{'error':'Not found'})
   except PermissionError as exc:self.send(403,{'error':str(exc)})
   except KeyError:self.send(404,{'error':'Unknown run'})
   except (ValueError,TypeError) as exc:self.send(422,{'error':str(exc)})
   except Exception as exc:self.send(500,{'error':str(exc)})
 return Server(('127.0.0.1',port),Handler)
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--port',type=int,default=4381);args=parser.parse_args();f=Foundation();server=None
 try:
  if not f.artifacts():seed(f)
  server=create_server(f,args.port)
  def stop(*_):threading.Thread(target=server.shutdown,daemon=True).start()
  signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop);print('Mitsukeru: http://127.0.0.1:'+str(server.server_port),flush=True);server.serve_forever(poll_interval=.2)
 finally:
  if server:server.server_close()
  f.close()
if __name__=='__main__':main()
