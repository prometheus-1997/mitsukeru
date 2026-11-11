"""Allowlisted scientific operations. Invoked in an isolated child process."""
import json,pathlib,sys,time,csv,math,hashlib,platform,importlib.metadata
from .resources import ResourceRuntime,checkpoint

def run(spec):
 op=spec['operation'];path=pathlib.Path(spec['artifact_path'])
 if op=='validate_dataset':
  count=0;seen=set();duplicates=0;positions=set();positive=0;score_range=[float('inf'),float('-inf')];sequence=None
  with path.open(encoding='utf-8',newline='') as f:
   reader=csv.DictReader(f)
   if not {'mutant','position','DMS_score','target_seq'}.issubset(reader.fieldnames or []):raise ValueError('Dataset needs mutant, position, DMS_score and target_seq columns')
   for row in reader:
    if count%256==0:checkpoint()
    import re
    m=row['mutant'];pos=int(row['position']);score=float(row['DMS_score']);seq=row['target_seq']
    if not re.fullmatch('[ACDEFGHIKLMNPQRSTVWY][0-9]+[ACDEFGHIKLMNPQRSTVWY]',m) or pos!=int(m[1:-1]) or not 1<=pos<=len(seq) or seq[pos-1]!=m[0] or not math.isfinite(score):raise ValueError('Invalid mutation, coordinate mapping or finite score on CSV row '+str(count+2))
    if sequence is not None and sequence!=seq:raise ValueError('Multiple reference sequences in this assay file')
    sequence=seq;duplicates+=int(m in seen);seen.add(m);positions.add(pos);score_range=[min(score_range[0],score),max(score_range[1],score)];positive+=int(score<=-1.11);count+=1
  if not count or duplicates:raise ValueError('Dataset empty or contains duplicate mutation identities')
  result={'rows':count,'unique_variants':len(seen),'unique_residues':len(positions),'reference_length':len(sequence),'score_range':score_range,'reduced_activity_at_minus_1_11':positive,'assay':'PTEN Mighell 2018','endpoint':'Reduced lipid-phosphatase activity surrogate','units':'published fitness score','scope':'Schema, finite values and sequence mapping verified; this does not establish predictive accuracy or clinical validity'}
 elif op=='predict_hit':
  import numpy as np
  from rdkit import Chem,DataStructs
  from rdkit.Chem import rdFingerprintGenerator
  import re
  mol=Chem.MolFromSmiles(spec['parameters']['smiles'])
  if mol is None:raise ValueError('Invalid SMILES: molecule could not be parsed')
  from .contracts import load_hit_model
  z=load_hit_model(path);gen=rdFingerprintGenerator.GetMorganGenerator(radius=2,fpSize=2048);fp=gen.GetFingerprint(mol);train=z['train'];fps=[gen.GetFingerprint(Chem.MolFromSmiles(str(z['smiles'][i]))) for i in train];k=np.array(DataStructs.BulkTanimotoSimilarity(fp,fps));p=k@z['alpha']@z['protein_kernel']+z['mean']
  if p.shape!=(len(z['target_ids']),):raise ValueError('Prediction dimension mismatch')
  rows=[{'target':str(n),'score':float(v),'predicted_binding_hit':bool(v>=float(z['threshold']))} for n,v in zip(z['target_ids'],p) if re.match(r'^(EGFR|ERBB2|BRAF|ALK|MET|KIT|PIK3CA|AKT1)(?:$|\(|-)',str(n))]
  if not np.isfinite(p).all():raise ValueError('Model returned non-finite predictions')
  result={'canonical_smiles':Chem.MolToSmiles(mol),'threshold':float(z['threshold']),'maximum_training_Tanimoto':float(k.max()),'predictions':rows,'endpoint':'biochemical Kd <= 100 nM binding proxy','units':'uncalibrated kernel score','scope':spec['metadata']['scope'],'probability':False,'unsupported_targets':['KRAS','ESR1']}
 elif op=='pocket_design':
  from .pocket_design_jobs import execute
  result=execute(spec)
 elif op=='score_esr1_functional':
  from .esr1_functional_jobs import execute
  result=execute(spec)
 elif op=='dock_candidate':
  from .docking_jobs import execute
  result=execute(spec)
 elif op=='predict_variants':
  from .variant_jobs import execute
  result=execute(spec)
 elif op=='analyze_candidates':
  from .chemistry import analyze
  support=spec['supporting_artifacts'];snapshot=json.loads(path.read_text(encoding='utf-8'));catalog=pathlib.Path(support[0]['absolute_path'])
  if hashlib.sha256(catalog.read_bytes()).hexdigest()!=snapshot['catalog_sha256'] or support[0]['id']!=snapshot['context']['catalog_id']:raise ValueError('Catalog/snapshot mismatch')
  affinity_model=None;binding_classifier=None
  for extra in support[2:]:
   if extra['metadata'].get('format')=='binding-classifier.v2':
    from .binding_classifier import BindingClassifier
    binding_classifier=BindingClassifier(path.parent,extra['absolute_path'],spec['archived_dependencies']['models/affinity-censored-upgrade/arrays.npz'])
   else:
    from .affinity import AffinityModel
    affinity_model=AffinityModel(path.parent,extra['absolute_path'],spec['archived_dependencies']['models/phase4/affinity-arrays.npz'])
  result=analyze(path,pathlib.Path(support[1]['absolute_path']),affinity_model,binding_classifier)
 else:raise ValueError('Operation not supported')
 versions={}
 for name in ['numpy','rdkit','psutil']:
  try:versions[name]=importlib.metadata.version(name)
  except importlib.metadata.PackageNotFoundError:pass
 return {'operation':op,'success':True,'result':result,'environment':{'python':sys.version,'platform':platform.platform(),'packages':versions}}
def main():
 spec=json.loads(pathlib.Path(sys.argv[1]).read_text(encoding='utf-8'));out=pathlib.Path(sys.argv[2]);print('Scientific worker started: '+spec['operation'],flush=True)
 with ResourceRuntime(spec.get('resource_policy')) as runtime:
  result=run(spec);result['environment']['resource_policy']=runtime.plan
 raw=json.dumps(result,indent=2,allow_nan=False);out.write_text(raw,encoding='utf-8');print('Calculation finished; awaiting parent validation',flush=True)
if __name__=='__main__':main()
