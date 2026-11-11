import json,time,urllib.request,urllib.error,pathlib,sys,http.cookiejar
from rdkit import Chem
BASE='https://metastability.tech';OUT=pathlib.Path(__file__).parent/'results';OUT.mkdir(exist_ok=True)
def call(path,body=None):
 data=None if body is None else json.dumps(body).encode();req=urllib.request.Request(BASE+path,data=data,headers={'Content-Type':'application/json','Origin':BASE} if data else {})
 try:
  with opener.open(req,timeout=90) as r:return json.load(r) if 'json' in r.headers.get('Content-Type','') else r.read()
 except urllib.error.HTTPError as e:raise RuntimeError(str(e.code)+' '+e.read().decode())
def wait(job,timeout=300):
 start=time.monotonic()
 while time.monotonic()-start<timeout:
  j=call('/api/jobs/'+job['id'])
  if j['status'] not in ['queued','preparing','running','validating','cancelling']:return j
  time.sleep(2)
 raise TimeoutError(job['id'])
opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
report={}
try:
 targets=call('/api/targets')['targets'];assert len(targets)==10;report['targets']=len(targets)
 st=call('/api/targets/EGFR/structures/2ITY');report['source_structure_bytes']=len(st)
 g=call('/api/targets/EGFR/structures/2ITY/geometry');report['geometry_residues']=len(g['residues']);report['mapped_residues']=sum(r.get('canonical_position') is not None for r in g['residues']);assert report['geometry_residues']>0
 pockets=call('/api/targets/EGFR/structures/2ITY/pockets');report['pockets']=len(pockets.get('pockets',[]));assert report['pockets']>0
 try:
  e=call('/api/targets/EGFR/structures/2ITY/electrostatics');report['electrostatics_status']=e.get('status','available')
 except Exception as exc:report['electrostatics_error']=str(exc)
 study=call('/api/studies',{'name':'Release integration smoke','target':'EGFR','variant':'WT','structure_id':'2ITY','pocket_id':1});sid=study['id'];report['study_id']=sid
 sdf=pathlib.Path(r'E:\Codex-Projects\Mitsukeru-v2-userdata\application\data\docking\2ITY\template-gefitinib.sdf');mol=Chem.SDMolSupplier(str(sdf),removeHs=True)[0];assert mol is not None
 smi=Chem.MolToSmiles(mol);data=call('/api/studies/'+sid+'/candidates',{'revision':study['revision'],'text':'Reference ligand\t'+smi,'source':'Packaged 2ITY reference ligand'});study=data['study'];candidate=study['candidates'][0];report['candidate_id']=candidate['id']
 e=wait(call('/api/studies/'+sid+'/evaluate',{'revision':study['revision'],'candidate_ids':[candidate['id']]}));report['evaluation']={'status':e['status'],'error':e.get('error')};assert e['status']=='complete',report['evaluation'];assert e['receipt']['result']['result']['candidates'][0]['id']==candidate['id']
 print('Public molecule evaluation complete',flush=True)
 v=wait(call('/api/variants/evaluate',{'target':'PTEN','mutants':['R130Q']}));report['pten']={'status':v['status'],'error':v.get('error')};assert v['status']=='complete',report['pten']
 print('Public PTEN assessment complete; starting native docking',flush=True)
 d=wait(call('/api/studies/'+sid+'/dock',{'revision':study['revision'],'candidate_id':candidate['id'],'method':'search'}),600);report['docking']={'status':d['status'],'error':d.get('error')};
 if d['status']=='complete':report['docking']['poses']=len(d['receipt']['result']['result']['poses'])
 print(json.dumps(report,indent=2),flush=True);(OUT/'daytona-public-api-smoke.json').write_text(json.dumps(report,indent=2),encoding='utf8')
except Exception as exc:
 report['error']=str(exc);print(json.dumps(report,indent=2),flush=True);(OUT/'daytona-public-api-smoke.json').write_text(json.dumps(report,indent=2),encoding='utf8');raise

