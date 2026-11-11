"""Archived PTEN assessment jobs, independent of the current model files."""
from pathlib import Path
import json,shutil,math
from .foundation import sha
FILES=['PTEN-activity.json','PTEN-activity.npz','feature-provenance.json','SaProt-features.npz']
def register_variant_model(f):
 directory=f.root/'models/pten-upgrade'
 if not (directory/'PTEN-activity.json').exists():return None
 dependencies=[{'path':(directory/name).relative_to(f.root).as_posix(),'sha256':sha(directory/name)} for name in FILES[1:]]
 for relative in ['data/provenance/pten-upgrade.json','data/validation/variants.json']:
  if (f.root/relative).exists():dependencies.append({'path':relative,'sha256':sha(f.root/relative)})
 return f.register('model','PTEN activity / structure-aware CPU upgrade',directory/'PTEN-activity.json',{'format':'PTEN-activity.v2','source':'Measured ProteinGym PTEN Mighell2018, genuine local SaProt35M features and source AlphaFold structure','endpoint':'Reduced PTEN phosphatase-activity surrogate','units':'calibrated activity-loss probability; validation-selected decision threshold','scope':'Same-assay internal residue holdout, not clinical pathogenicity or external validation','dependencies':dependencies})
def validate_request(params,descriptor):
 if not isinstance(params,dict) or set(params)!={'target','mutants'} or params['target']!='PTEN':raise ValueError('Provide PTEN and a list of canonical single substitutions')
 mutants=params['mutants']
 if not isinstance(mutants,list) or not 1<=len(mutants)<=200 or any(not isinstance(m,str) for m in mutants) or len(set(mutants))!=len(mutants):raise ValueError('Provide1–200distinct PTEN substitutions')
 from .variants_upgrade import AA
 import re
 seq=descriptor['sequence']
 for mutant in mutants:
  m=re.fullmatch(r'([ACDEFGHIKLMNPQRSTVWY])(\d+)([ACDEFGHIKLMNPQRSTVWY])',mutant)
  if not m or not 1<=int(m[2])<=len(seq) or seq[int(m[2])-1]!=m[1] or m[1]==m[3]:raise ValueError('Substitution does not match the canonical PTEN sequence')
def execute(spec):
 root=Path(spec['execution_directory'])/'variant-model-view';directory=root/'models/pten-upgrade';directory.mkdir(parents=True,exist_ok=True)
 shutil.copyfile(spec['artifact_path'],directory/FILES[0])
 for name in FILES[1:]:shutil.copyfile(spec['archived_dependencies']['models/pten-upgrade/'+name],directory/name)
 from .variants_upgrade import VariantModel
 return VariantModel(root).predict(**spec['parameters'])
def validate_result(value,params,root):
 from .variants_upgrade import VariantModel
 expected=VariantModel(root).predict(**params)
 def same(a,b):
  if type(a) in (int,float) and type(b) in (int,float):return math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-10)
  if isinstance(a,dict) and isinstance(b,dict):return a.keys()==b.keys() and all(same(a[k],b[k]) for k in a)
  if isinstance(a,list) and isinstance(b,list):return len(a)==len(b) and all(same(x,y) for x,y in zip(a,b))
  return type(a)==type(b) and a==b
 if not same(value,expected):raise ValueError('Variant result does not match the requested variants and registered model')
