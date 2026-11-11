"""Compact CPU target-conditioned circuit, kernel affinity and calibrated uncertainty."""
from pathlib import Path
import json,math,hashlib
import numpy as np
from .resources import checkpoint,batch_size
AA='ACDEFGHIKLMNPQRSTVWY'

def fingerprints(smiles):
 from rdkit import Chem,DataStructs
 from rdkit.Chem import rdFingerprintGenerator
 gen=rdFingerprintGenerator.GetMorganGenerator(radius=2,fpSize=2048)
 out=np.zeros((len(smiles),2048),dtype=np.float32)
 for i,s in enumerate(smiles):
  checkpoint();m=Chem.MolFromSmiles(s)
  if m is None:raise ValueError('Invalid molecule')
  DataStructs.ConvertToNumpyArray(gen.GetFingerprint(m),out[i])
 return out

def tanimoto(a,b):
 checkpoint(int(len(a)*len(b)*8));intersection=a@b.T;den=a.sum(1)[:,None]+b.sum(1)[None,:]-intersection
 return np.divide(intersection,den,out=np.zeros_like(intersection),where=den>0)

def features(rows,fps,target_names):
 x=np.zeros((len(rows),2048+len(target_names)+42),np.float32);x[:,:2048]=fps
 for i,r in enumerate(rows):
  x[i,2048+target_names.index(r['target'])]=1;variant=r['variant'];j=2048+len(target_names)
  if variant=='WT':x[i,j]=1
  else:x[i,j+1+AA.index(variant[0])]=1;x[i,j+21+AA.index(variant[-1])]=1;x[i,-1]=int(variant[1:-1])/1500
 return x

class Circuit:
 """Three dense layers, explicit backpropagation, Adam; no downloaded weights."""
 def __init__(self):self.arrays={}
 def fit(self,x,y,vx,vy,epochs=120):
  rng=np.random.default_rng(20261105);self.mean=float(y.mean());self.scale=max(float(y.std()),.1)
  self.arrays={};dims=[x.shape[1],320,224,1]
  for i,(a,b) in enumerate(zip(dims,dims[1:])):self.arrays['w'+str(i)]=(rng.normal(size=(a,b))*np.sqrt(2/a)).astype(np.float32);self.arrays['b'+str(i)]=np.zeros(b,np.float32)
  ms={k:np.zeros_like(v) for k,v in self.arrays.items()};vs={k:np.zeros_like(v) for k,v in self.arrays.items()};step=0;best=float('inf');stale=0;history=[];best_arrays=None
  for epoch in range(epochs):
   order=rng.permutation(len(x));size=min(len(x),batch_size(max(1,(x.shape[1]+320*4+224*4)*4),len(x)))
   for offset in range(0,len(x),size):
    checkpoint();ix=order[offset:offset+size];a=x[ix];target=((y[ix]-self.mean)/self.scale)[:,None].astype(np.float32);p=self.arrays
    h1=np.maximum(a@p['w0']+p['b0'],0);h2=np.maximum(h1@p['w1']+p['b1'],0);out=h2@p['w2']+p['b2'];dz=2*(out-target)/len(ix)
    d2=(dz@p['w2'].T)*(h2>0);d1=(d2@p['w1'].T)*(h1>0)
    grads={'w2':h2.T@dz,'b2':dz.sum(0),'w1':h1.T@d2,'b1':d2.sum(0),'w0':a.T@d1,'b0':d1.sum(0)};step+=1
    norm=np.sqrt(sum(float((g*g).sum()) for g in grads.values()));factor=min(1,5/max(norm,1e-8))
    for k,g in grads.items():
     g=g*factor+(1e-4*p[k] if k[0]=='w' else 0);ms[k]=.9*ms[k]+.1*g;vs[k]=.999*vs[k]+.001*g*g;p[k]-=.001*(ms[k]/(1-.9**step))/(np.sqrt(vs[k]/(1-.999**step))+1e-8)
   score=float(np.mean((self.predict(vx)-vy)**2));history.append({'epoch':epoch+1,'validation_MSE':score})
   if score<best-1e-5:best=score;best_arrays={k:v.copy() for k,v in self.arrays.items()};stale=0
   else:stale+=1
   if stale>=18:break
  self.arrays=best_arrays;self.history=history;return self
 def predict(self,x):
  p=self.arrays;h=np.maximum(x@p['w0']+p['b0'],0);h=np.maximum(h@p['w1']+p['b1'],0);return (h@p['w2']+p['b2']).ravel()*self.scale+self.mean
 def predict_float64(self,x):
  """Evaluate the same trained weights with double-precision accumulation.

  Training retains its original FP32 path. Inference avoids FP32 BLAS reduction
  differences between the service and isolated worker thread configurations.
  """
  p=self.arrays;h=np.asarray(x,dtype=np.float64)
  for i in range(3):
   h=h@p['w'+str(i)].astype(np.float64)+p['b'+str(i)].astype(np.float64)
   if i<2:h=np.maximum(h,0)
  return h.ravel()*self.scale+self.mean




class AffinityModel:
 def __init__(self,root,descriptor_path=None,arrays_path=None):
  self.root=Path(root);self.path=Path(descriptor_path) if descriptor_path else self.root/'models/phase4/affinity.json';self.sha=hashlib.sha256(self.path.read_bytes()).hexdigest();self.bundle=json.loads(self.path.read_text());self.arrays_path=Path(arrays_path) if arrays_path else self.path.parent/'affinity-arrays.npz';self.verify()
  from .resources import estimate_working_bytes
  checkpoint(estimate_working_bytes([{'kind':'model','path':str(self.arrays_path.resolve())}],self.root))
  with np.load(self.arrays_path,allow_pickle=False) as z:self.arrays={k:z[k] for k in z.files}
  self.validate_contract()
  self.circuit=Circuit();self.circuit.arrays={k[len('circuit_'):]:v for k,v in self.arrays.items() if k.startswith('circuit_')};self.circuit.mean=self.bundle['circuit']['mean'];self.circuit.scale=self.bundle['circuit']['scale']
 def validate_contract(self):
  import re
  def finite(value):return type(value) in (int,float) and math.isfinite(value)
  def require(condition):
   if not condition:raise ValueError('Invalid affinity model contract')
  b=self.bundle;names=b.get('target_names');require(b.get('schema')=='mitsukeru.affinity.v1' and isinstance(names,list) and bool(names) and all(isinstance(x,str) and x for x in names) and len(set(names))==len(names))
  require(all(isinstance(b.get(k),str) and re.fullmatch(r'[0-9a-f]{64}',b[k]) for k in ['cohort_sha256','protocol_sha256','arrays_sha256']))
  circuit=b.get('circuit',{});require(finite(circuit.get('mean')) and finite(circuit.get('scale')) and circuit['scale']>0)
  dims=[2048+len(names)+42,320,224,1];expected=set()
  for i,(a,c) in enumerate(zip(dims,dims[1:])):
   for name,shape in [('circuit_w'+str(i),(a,c)),('circuit_b'+str(i),(c,))]:
    expected.add(name);require(name in self.arrays and self.arrays[name].shape==shape)
  require(circuit.get('parameters')==sum(self.arrays[k].size for k in expected))
  rows=b.get('rows');require(isinstance(rows,dict) and bool(rows));prefixes=set()
  for key,entry in rows.items():
   target=entry.get('target');require(target in names and entry.get('model_row')==key and (key==target or re.fullmatch(re.escape(target)+r'\([ACDEFGHIKLMNPQRSTVWY][1-9][0-9]*[ACDEFGHIKLMNPQRSTVWY]\)',key)) and entry.get('status') in ['available','unavailable'])
   counts=entry.get('counts',{});require(set(counts)=={'train','validation','calibration','test'} and all(type(n) is int and n>=0 for n in counts.values()))
   if entry['status']=='unavailable':continue
   require(counts['train']>=15 and counts['validation']>=5 and counts['calibration']>=9)
   prefix=entry.get('prefix');require(isinstance(prefix,str) and prefix not in prefixes);prefixes.add(prefix)
   for suffix,shape in [('train_fps',(counts['train'],2048)),('alpha',(counts['train'],)),('train_y',(counts['train'],))]:
    name=prefix+'_'+suffix;expected.add(name);require(name in self.arrays and self.arrays[name].shape==shape)
   fp=self.arrays[prefix+'_train_fps'];require(np.all((fp==0)|(fp==1)))
   smiles=entry.get('training_smiles');require(isinstance(smiles,list) and len(smiles)==counts['train'] and all(isinstance(x,str) and x for x in smiles) and len(set(smiles))==len(smiles))
   require(finite(entry.get('mean')) and finite(entry.get('lambda')) and entry['lambda']>0 and finite(entry.get('neural_weight')) and 0<=entry['neural_weight']<=1)
   q=entry.get('interval_half_width_pKd');threshold=entry.get('domain_similarity_threshold');require((q is None or finite(q) and q>=0) and (threshold is None or finite(threshold) and 0<=threshold<=1))
   require(entry.get('nominal_coverage')==.9 and entry.get('calibration_sample_count')==counts['calibration'] and isinstance(entry.get('coverage_scope'),str) and bool(entry['coverage_scope']))
   cal=entry.get('calibration');require(cal is None or isinstance(cal,dict) and cal.get('method')=='held-out calibration sigmoid' and finite(cal.get('slope')) and cal['slope']>0 and finite(cal.get('intercept')) and counts['calibration']>=20)
  require(set(self.arrays)==expected)
  require(all(np.issubdtype(a.dtype,np.number) and np.isfinite(a).all() for a in self.arrays.values()))
 def verify(self):
  if hashlib.sha256(self.path.read_bytes()).hexdigest()!=self.sha or hashlib.sha256(self.arrays_path.read_bytes()).hexdigest()!=self.bundle['arrays_sha256']:raise ValueError('Affinity model integrity check failed')
 def predict(self,smiles,target,variant='WT'):
  self.verify();row=target if variant=='WT' else target+'('+variant+')';entry=self.bundle['rows'].get(row);unavailable={'status':'unavailable','model_row':row,'reason':'No qualified target/variant model with independent scaffold support','pKd':None,'Kd_nM':None,'hit_probability':None}
  if not entry or entry['status']!='available':return unavailable
  return self._predict(smiles,target,variant,row,entry)
 def _predict(self,smiles,target,variant,row,entry):
  from rdkit import Chem
  m=Chem.MolFromSmiles(smiles)
  if m is None:raise ValueError('Invalid molecule')
  m=max(Chem.GetMolFrags(m,asMols=True,sanitizeFrags=True),key=lambda x:(x.GetNumHeavyAtoms(),Chem.MolToSmiles(x)));canonical=Chem.MolToSmiles(m,isomericSmiles=True)
  if not 5<=m.GetNumHeavyAtoms()<=150:return {'status':'abstained','model_row':row,'reason':'Outside trained small-molecule size scope','pKd':None,'Kd_nM':None,'hit_probability':None}
  fp=fingerprints([canonical]);prefix=entry['prefix'];k=tanimoto(fp,self.arrays[prefix+'_train_fps']);similarity=float(k.max());kernel=float((k@self.arrays[prefix+'_alpha']+entry['mean'])[0]);neural=float(self.circuit.predict_float64(features([{'target':target,'variant':variant}],fp,self.bundle['target_names']))[0]);point=(1-entry['neural_weight'])*kernel+entry['neural_weight']*neural;q=entry['interval_half_width_pKd'];threshold=entry['domain_similarity_threshold'];ood=threshold is None or similarity<threshold;cal=entry['calibration'];prob=float(1/(1+np.exp(-(np.clip(cal['slope']*point+cal['intercept'],-700,700))))) if cal and not ood else None
  if not math.isfinite(point) or not -299<9-point<299:raise ValueError('Affinity estimate exceeds finite numeric range')
  interval=[point-q,point+q] if q is not None else None;decision='uncertain' if not interval or ood else 'supported_hit' if interval[0]>=7 else 'supported_non_hit' if interval[1]<7 else 'uncertain'
  return {'status':'out_of_domain' if ood else 'estimated','model_row':row,'canonical_parent_smiles':canonical,'pKd':float(point),'Kd_nM':float(10**(9-point)),'pKd_interval':interval,'nominal_coverage':.9 if interval else None,'coverage_scope':entry['coverage_scope'],'hit_probability':prob,'hit_decision':decision,'maximum_training_Tanimoto':similarity,'domain_similarity_threshold':threshold,'training_compound':canonical in entry['training_smiles'],'method':'Exploratory mixture of Tanimoto ridge and target-conditioned from-scratch circuit','endpoint':'Biochemical Kd','units':'pKd and nM','model_sha256':self.sha,'scope':'Cross-assay research estimate, not pocket-conditioned affinity or clinical efficacy','probability_scope':'Held-out calibration sigmoid; not efficacy probability' if prob is not None else 'Probability withheld without adequate calibration or inside-domain support'}
