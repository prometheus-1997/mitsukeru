"""Measure same pinned FP32 model evaluated in FP64; no model files changed."""
import hashlib,json,math,sys
from pathlib import Path
import numpy as np
from threadpoolctl import threadpool_limits,threadpool_info
WORK=Path(__file__).resolve().parents[2];sys.path.insert(0,str(WORK/'app'))
from mitsukeru.affinity import AffinityModel
from mitsukeru.chemistry import specificity_panel

root=Path(sys.argv[1]);out=WORK/'tests/results/Linuxparity';out.mkdir(parents=True,exist_ok=True)
model=AffinityModel(root);original=model.circuit.predict
def precise(x):
 p=model.circuit.arrays;h=np.asarray(x,dtype=np.float64)
 for i in range(3):
  h=h@p['w'+str(i)].astype(np.float64)+p['b'+str(i)].astype(np.float64)
  if i<2:h=np.maximum(h,0)
 return h.ravel()*model.circuit.scale+model.circuit.mean
smiles=['COc1cc2ncnc(Nc3ccc(F)c(Cl)c3)c2cc1OCCCN1CCOCC1']
for entry in model.bundle['rows'].values():
 if entry['status']=='available':
  for item in entry['training_smiles'][:2]:
   if item not in smiles:smiles.append(item)
rows=[];all_differences=[]
def walk(a,b,path=''):
 if type(a) in (float,int) and type(b) in (float,int):
  if a!=b:all_differences.append({'path':path,'fp32':a,'fp64':b,'absolute_difference':abs(a-b),'relative_difference':abs(a-b)/max(abs(a),abs(b),1e-300)})
 elif isinstance(a,dict):
  for key in a:walk(a[key],b[key],path+'.'+key)
 elif isinstance(a,list):
  for i,(x,y) in enumerate(zip(a,b)):walk(x,y,path+f'[{i}]')
 elif a!=b:raise AssertionError(('Identity/classification changed',path,a,b))
for item in smiles:
 model.circuit.predict=original
 with threadpool_limits(limits=4):before={'affinity':model.predict(item,'EGFR'),'specificity':specificity_panel(model,item,'EGFR')}
 model.circuit.predict=precise
 with threadpool_limits(limits=1):one={'affinity':model.predict(item,'EGFR'),'specificity':specificity_panel(model,item,'EGFR')}
 with threadpool_limits(limits=4):four={'affinity':model.predict(item,'EGFR'),'specificity':specificity_panel(model,item,'EGFR')}
 walk(before,one)
 def same(a,b):
  if type(a) in (float,int) and type(b) in (float,int):return math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-10)
  if isinstance(a,dict):return a.keys()==b.keys() and all(same(a[k],b[k]) for k in a)
  if isinstance(a,list):return len(a)==len(b) and all(same(x,y) for x,y in zip(a,b))
  return type(a)==type(b) and a==b
 assert same(one,four)
 rows.append({'smiles_sha256':hashlib.sha256(item.encode()).hexdigest(),'float64_thread1_thread4_tight_parity':True,'fp32':before,'fp64':one})
result={'schema':'mitsukeru.affinity-float64-probe.v1','model_sha256':model.sha,'arrays_sha256':model.bundle['arrays_sha256'],
 'threadpools':threadpool_info(),'compounds':len(rows),'rows':rows,'all_changed_numeric_leaves':all_differences,
 'maximum_pKd_absolute_difference':max((x['absolute_difference'] for x in all_differences if x['path'].endswith('.pKd') or '.pKd_interval[' in x['path']),default=0),
 'all_identity_classification_domain_source_fields_exact':True,'thread64_parity_rel_abs_tolerance':1e-10}
(out/'windows-fp64-correction-probe.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({k:v for k,v in result.items() if k not in ('rows','all_changed_numeric_leaves','threadpools')},indent=2))
