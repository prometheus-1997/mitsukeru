"""Censor-aware biochemical hit classification; independent of pKd regression."""
from pathlib import Path
import hashlib,json,math,re
import numpy as np
from .resources import checkpoint
def definite_hit(relation,value,threshold=100.):
 if type(value) not in (int,float) or not math.isfinite(value) or value<=0:return None
 if relation=='=':return bool(value<=threshold)
 if relation in ('<','<=') and value<=threshold:return True
 if relation=='>' and value>=threshold:return False
 if relation=='>=' and value>threshold:return False
 return None

class BindingClassifier:
 def __init__(self,root,descriptor_path=None,arrays_path=None):
  self.root=Path(root);self.path=Path(descriptor_path) if descriptor_path else self.root/'models/affinity-censored-upgrade/model.json';self.digest=hashlib.sha256(self.path.read_bytes()).hexdigest();self.meta=json.loads(self.path.read_text(encoding='utf-8'));self.array_path=Path(arrays_path) if arrays_path else self.path.parent/'arrays.npz';self.verify()
  from .resources import estimate_working_bytes
  checkpoint(estimate_working_bytes([{'kind':'model','path':str(self.array_path.resolve())}],self.root))
  with np.load(self.array_path,allow_pickle=False) as z:self.arrays={k:z[k] for k in z.files}
  self.validate_contract();from rdkit import Chem
  from rdkit.Chem import rdFingerprintGenerator,MACCSkeys
  self.generators=[rdFingerprintGenerator.GetMorganGenerator(radius=r,fpSize=2048) for r in [2,3]];self.fps={}
  for name,entry in self.meta['rows'].items():
   mol=[Chem.MolFromSmiles(s) for s in entry['train_smiles']]
   if any(m is None for m in mol):raise ValueError('Invalid training molecule in binding model')
   self.fps[name]=[[g.GetFingerprint(m) for m in mol] for g in self.generators]+[[MACCSkeys.GenMACCSKeys(m) for m in mol]]
 def verify(self):
  if hashlib.sha256(self.path.read_bytes()).hexdigest()!=self.digest or hashlib.sha256(self.array_path.read_bytes()).hexdigest()!=self.meta['arrays_sha256']:raise ValueError('Binding classifier integrity check failed')
 def validate_contract(self):
  def finite(v):return type(v) in (int,float) and math.isfinite(v)
  m=self.meta;sel=m.get('selection',{});w=sel.get('weights',[])
  if m.get('schema')!='mitsukeru.binding-classifier.v2' or len(w)!=3 or not all(finite(v) and 0<=v<=1 for v in w) or not math.isclose(sum(w),1) or not finite(sel.get('threshold')) or not 0<sel['threshold']<1:raise ValueError('Invalid binding classifier recipe')
  expected=set();prefixes=set()
  for name,entry in m['rows'].items():
   if not re.fullmatch(r'(EGFR|ERBB2|BRAF|ALK|MET|KIT|PIK3CA|AKT1|KRAS|ESR1)(?:\([ACDEFGHIKLMNPQRSTVWY]\d+[ACDEFGHIKLMNPQRSTVWY]\))?',name):raise ValueError('Invalid target-state identity')
   prefix=entry['prefix'];smiles=entry['train_smiles'];counts=entry['counts'];array=prefix+'_alpha';expected.add(array)
   if prefix in prefixes or len(smiles)!=counts['train'] or len(set(smiles))!=len(smiles) or array not in self.arrays or self.arrays[array].shape!=(len(smiles),) or not np.isfinite(self.arrays[array]).all() or not finite(entry['mean']) or not 0<=entry['mean']<=1:raise ValueError('Invalid binding model arrays')
   prefixes.add(prefix);domain=entry['domain_similarity_threshold']
   if not finite(domain) or not 0<=domain<=1:raise ValueError('Invalid binding model domain')
   cal=entry['calibration']
   if cal and (not finite(cal['slope']) or cal['slope']<=0 or not finite(cal['intercept']) or counts['calibration']<20):raise ValueError('Invalid binding calibration')
  if set(self.arrays)!=expected:raise ValueError('Unexpected binding model arrays')
 def predict(self,smiles,target,variant='WT'):
  self.verify();row=target if variant=='WT' else target+'('+variant+')';base={'model_row':row,'endpoint':'Biochemical Kd <=100 nM','scope':'Definitive exact/censored assay classification, not exact affinity or cellular efficacy','model_sha256':self.digest,'probability':None,'predicted_binding_hit':None,'score':None}
  if row not in self.meta['rows']:return base|{'status':'unavailable','reason':'No qualified classifier for this exact target state'}
  from rdkit import Chem,DataStructs
  from rdkit.Chem import MACCSkeys
  mol=Chem.MolFromSmiles(smiles)
  if mol is None:raise ValueError('Invalid molecule')
  parts=Chem.GetMolFrags(mol,asMols=True,sanitizeFrags=True)
  if not parts:return base|{'status':'abstained','reason':'Empty molecule'}
  mol=max(parts,key=lambda x:(x.GetNumHeavyAtoms(),Chem.MolToSmiles(x)))
  if not 5<=mol.GetNumHeavyAtoms()<=150 or any(a.GetAtomicNum()==0 or a.HasQuery() for a in mol.GetAtoms()):return base|{'status':'abstained','reason':'Outside complete small-molecule scope'}
  checkpoint();entry=self.meta['rows'][row];fp=[g.GetFingerprint(mol) for g in self.generators]+[MACCSkeys.GenMACCSKeys(mol)];similarity=[np.array(DataStructs.BulkTanimotoSimilarity(f,train)) for f,train in zip(fp,self.fps[row])];kernel=sum(w*k for w,k in zip(self.meta['selection']['weights'],similarity));score=float(kernel@self.arrays[entry['prefix']+'_alpha']+entry['mean']);nearest=float(similarity[0].max());ood=nearest<entry['domain_similarity_threshold'];threshold=self.meta['selection']['threshold'];cal=entry['calibration'];prob=None;prob_cutoff=None
  if cal and not ood:
   prob=float(1/(1+np.exp(-np.clip(cal['slope']*score+cal['intercept'],-700,700))));prob_cutoff=float(1/(1+np.exp(-np.clip(cal['slope']*threshold+cal['intercept'],-700,700))))
  return base|{'status':'out_of_domain' if ood else 'estimated','score':score,'score_threshold':threshold,'probability':prob,'decision_threshold_probability':prob_cutoff,'predicted_binding_hit':None if ood else bool(score>=threshold),'maximum_training_Tanimoto':nearest,'domain_similarity_threshold':entry['domain_similarity_threshold'],'training_compound':Chem.MolToSmiles(mol,isomericSmiles=True) in entry['train_smiles'],'method':'Morgan2/3 Tanimoto ridge; logically admitted exact and interval labels','calibration_scope':'Target-state held-out calibration; probability withheld outside domain or without adequate class support'}
