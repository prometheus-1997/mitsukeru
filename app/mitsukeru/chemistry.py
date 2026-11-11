"""Real RDKit profiling and exact represented-target kernel inference."""
import json,math
from .contracts import load_hit_model,supported_rows
ENDPOINT='Molecular profiling and represented Kd<=100nM binding proxy'
UNITS='Da, logP, square Angstrom, counts, QED and raw kernel score'
SCOPE='Descriptors are computed chemical properties, not validated ADMET. Binding scores are exploratory and use sequence/ligand features, not the chosen pocket or structure. No novel molecules are generated in this operation.'
DESCRIPTORS=['molecular_weight_Da','logP','TPSA_A2','HBD','HBA','rotatable_bonds','QED']
def analyze(snapshot_path,model_path,affinity_model=None,binding_classifier=None):
 import numpy as np
 from rdkit import Chem,DataStructs
 from rdkit.Chem import Descriptors,Crippen,rdMolDescriptors,QED,rdFingerprintGenerator
 snapshot=json.loads(snapshot_path.read_text(encoding='utf-8'));context=snapshot['context'];z=load_hit_model(model_path)
 row=context['target'] if context['variant']=='WT' else context['target']+'('+context['variant']+')';supported=row in supported_rows(z);index=list(map(str,z['target_ids'])).index(row) if supported else None
 generator=rdFingerprintGenerator.GetMorganGenerator(radius=2,fpSize=2048);fps=[generator.GetFingerprint(Chem.MolFromSmiles(str(z['smiles'][i]))) for i in z['train']];output=[]
 for item in snapshot['candidates']:
  from .resources import checkpoint
  checkpoint()
  mol=Chem.MolFromSmiles(item['smiles'])
  if mol is None or Chem.MolToSmiles(mol)!=item['smiles']:raise ValueError('Candidate canonical identity changed')
  descriptor=dict(zip(DESCRIPTORS,[float(Descriptors.MolWt(mol)),float(Crippen.MolLogP(mol)),float(rdMolDescriptors.CalcTPSA(mol)),int(rdMolDescriptors.CalcNumHBD(mol)),int(rdMolDescriptors.CalcNumHBA(mol)),int(rdMolDescriptors.CalcNumRotatableBonds(mol)),float(QED.qed(mol))]))
  binding={'status':'unavailable','reason':'No trained assay row for this target/variant. Chemistry profiling remains available.','score':None,'probability':None,'model_row':None}
  if supported:
   k=np.array(DataStructs.BulkTanimotoSimilarity(generator.GetFingerprint(mol),fps));p=k@z['alpha']@z['protein_kernel']+z['mean'];score=float(p[index]);binding={'status':'experimental','model_row':row,'score':score,'threshold':float(z['threshold']),'above_threshold':bool(score>=float(z['threshold'])),'maximum_training_Tanimoto':float(k.max()),'probability':None,'scope':'Uncalibrated biochemical binding proxy, not affinity, docking or clinical efficacy'}
  candidate={'id':item['id'],'name':item['name'],'smiles':item['smiles'],'descriptors':descriptor,'binding':binding}
  if affinity_model:
   affinity=affinity_model.predict(item['smiles'],context['target'],context['variant']);candidate['affinity']=affinity
   candidate['specificity']=specificity_panel(affinity_model,item['smiles'],context['target'])
  if binding_classifier:candidate['binding_classifier']=binding_classifier.predict(item['smiles'],context['target'],context['variant'])
  output.append(candidate)
 return {'study_id':snapshot['study_id'],'study_revision':snapshot['revision'],'context':context,'candidates':output,'endpoint':ENDPOINT,'units':UNITS,'scope':SCOPE,'structure_used_in_prediction':False,'mutation_structure_generated':False}
def specificity_panel(model,smiles,target):
 panel=[]
 for other in model.bundle['target_names']:
  if other==target:continue
  value=model.predict(smiles,other,'WT')
  if value['status']!='unavailable':panel.append({'target':other,'status':value['status'],'pKd':value.get('pKd'),'pKd_interval':value.get('pKd_interval'),'training_compound':value.get('training_compound',False)})
 return {'panel':panel,'scope':'Cross-assay model comparison, not validated biological specificity; absent targets and variants remain unknown','selectivity_claim':False}

def validate_result(value,snapshot_path,model_path,affinity_model=None,binding_classifier=None):
 from rdkit import Chem
 snapshot=json.loads(snapshot_path.read_text(encoding='utf-8'));z=load_hit_model(model_path);context=snapshot['context'];row=context['target'] if context['variant']=='WT' else context['target']+'('+context['variant']+')';supported=row in supported_rows(z)
 if value.get('study_id')!=snapshot['study_id'] or value.get('study_revision')!=snapshot['revision'] or value.get('context')!=context:raise ValueError('Study context/result mismatch')
 if value.get('endpoint')!=ENDPOINT or value.get('units')!=UNITS or value.get('scope')!=SCOPE:raise ValueError('Study endpoint, units or scientific scope mismatch')
 rows=value.get('candidates');expected=snapshot['candidates']
 if not isinstance(rows,list) or len(rows)!=len(expected):raise ValueError('Candidate result count mismatch')
 for actual,source in zip(rows,expected):
  if any(actual.get(k)!=source[k] for k in ['id','name','smiles']):raise ValueError('Candidate result identity mismatch')
  ds=actual.get('descriptors',{})
  if set(ds)!=set(DESCRIPTORS) or any(type(x) not in (int,float) or not math.isfinite(x) for x in ds.values()):raise ValueError('Invalid descriptor result')
  if ds['molecular_weight_Da']<=0 or ds['TPSA_A2']<0 or not 0<=ds['QED']<=1:raise ValueError('Descriptor domain violation')
  if any(type(ds[k]) is not int or ds[k]<0 for k in ['HBD','HBA','rotatable_bonds']):raise ValueError('Chemical counts must be nonnegative integers')
  if affinity_model:
   expected_affinity=affinity_model.predict(source['smiles'],context['target'],context['variant'])
   def same(a,b):
    if type(a) in (int,float) and type(b) in (int,float):return math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-10)
    if isinstance(a,dict) and isinstance(b,dict):return a.keys()==b.keys() and all(same(a[k],b[k]) for k in a)
    if isinstance(a,list) and isinstance(b,list):return len(a)==len(b) and all(same(x,y) for x,y in zip(a,b))
    return type(a)==type(b) and a==b
   if not same(actual.get('affinity'),expected_affinity):raise ValueError('Affinity result is not bound to the exact molecule, target and model')
   if not same(actual.get('specificity'),specificity_panel(affinity_model,source['smiles'],context['target'])):raise ValueError('Specificity panel is not bound to the exact molecule and model')
  elif 'affinity' in actual or 'specificity' in actual:raise ValueError('Affinity estimate or specificity panel has no registered model')
  if binding_classifier:
   expected_classifier=binding_classifier.predict(source['smiles'],context['target'],context['variant'])
   actual_classifier=actual.get('binding_classifier')
   if not isinstance(actual_classifier,dict) or set(actual_classifier)!=set(expected_classifier):raise ValueError('Binding classifier identity mismatch')
   for key,expected_value in expected_classifier.items():
    actual_value=actual_classifier[key]
    if type(expected_value) in (float,int):
     if type(actual_value) not in (float,int) or not math.isclose(actual_value,expected_value,rel_tol=1e-10,abs_tol=1e-10):raise ValueError('Binding classifier numeric result mismatch')
    elif type(actual_value)!=type(expected_value) or actual_value!=expected_value:raise ValueError('Binding classifier result mismatch')
  elif 'binding_classifier' in actual:raise ValueError('Binding classifier has no registered model')
  b=actual.get('binding',{})
  if b.get('probability') is not None:raise ValueError('Uncalibrated binding cannot publish a probability')
  if supported:
   similarity=b.get('maximum_training_Tanimoto')
   if type(similarity) not in (int,float) or not math.isfinite(similarity) or not 0<=similarity<=1:raise ValueError('Invalid training similarity')
   if b.get('status')!='experimental' or b.get('model_row')!=row or b.get('threshold')!=float(z['threshold']) or type(b.get('score')) not in (int,float) or not math.isfinite(b['score']) or type(b.get('above_threshold')) is not bool or b['above_threshold']!=(b['score']>=float(z['threshold'])):raise ValueError('Binding score contract mismatch')
  elif b.get('status')!='unavailable' or b.get('score') is not None or b.get('model_row') is not None or any(k in b for k in ['threshold','above_threshold','maximum_training_Tanimoto']):raise ValueError('Unsupported target returned a fabricated binding score')
 if value.get('structure_used_in_prediction') is not False or value.get('mutation_structure_generated') is not False:raise ValueError('Incorrect structure/physics claim')