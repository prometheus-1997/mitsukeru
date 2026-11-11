"""Read-only FP32 affinity thread-order comparison and conservative error probe."""
import json,math,sys
from pathlib import Path
import numpy as np
from threadpoolctl import threadpool_limits,threadpool_info
WORK=Path(__file__).resolve().parents[2];sys.path.insert(0,str(WORK/'app'))
from mitsukeru.affinity import AffinityModel,features,fingerprints
from mitsukeru.chemistry import specificity_panel

root=Path(sys.argv[1]);out=WORK/'tests/results/Linuxparity';out.mkdir(parents=True,exist_ok=True)
model=AffinityModel(root);smiles='COc1cc2ncnc(Nc3ccc(F)c(Cl)c3)c2cc1OCCCN1CCOCC1'
values={}
for threads in (1,4):
 with threadpool_limits(limits=threads):
  values[str(threads)]={'affinity':model.predict(smiles,'EGFR'),'specificity':specificity_panel(model,smiles,'EGFR')}
diffs=[]
def walk(a,b,path=''):
 if type(a) in (int,float) and type(b) in (int,float):
  if a!=b:diffs.append({'path':path,'cpu1':a,'cpu4':b,'absolute_difference':abs(a-b),'relative_difference':abs(a-b)/max(abs(a),abs(b),1e-300)})
 elif isinstance(a,dict):
  for key in a:walk(a[key],b[key],path+'.'+key)
 elif isinstance(a,list):
  for i,(x,y) in enumerate(zip(a,b)):walk(x,y,path+f'[{i}]')
 elif a!=b:raise AssertionError((path,a,b))
walk(values['1'],values['4'])
fp=fingerprints([smiles]);bounds=[]
u=np.finfo(np.float32).eps/2
for target in model.bundle['target_names']:
 row=model.bundle['rows'].get(target,{})
 if row.get('status')!='available':continue
 x=features([{'target':target,'variant':'WT'}],fp,model.bundle['target_names']).astype(np.float64)
 error=np.zeros_like(x)
 for i in range(3):
  weight=model.circuit.arrays['w'+str(i)].astype(np.float64);bias=model.circuit.arrays['b'+str(i)].astype(np.float64)
  n=x.shape[1];gamma=(n*u)/(1-n*u)
  product=x@weight+bias
  error=error@np.abs(weight)+gamma*(np.abs(x)@np.abs(weight))+u*(np.abs(x)@np.abs(weight)+np.abs(bias))
  x=np.maximum(product,0) if i<2 else product
 error=float(error.ravel()[0]*model.circuit.scale*row['neural_weight'])
 bounds.append({'target':target,'neural_weight':row['neural_weight'],'conservative_two_execution_pKd_bound':2*error})
result={'smiles':smiles,'model_sha256':model.sha,'arrays_sha256':model.bundle['arrays_sha256'],'threadpools':threadpool_info(),'values':values,'differences':diffs,'bounds':bounds}
(out/'windows-fp32-thread-probe.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({'differences':diffs,'bounds':bounds},indent=2))
