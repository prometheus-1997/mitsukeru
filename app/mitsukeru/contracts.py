"""Validate model geometry and bind scientific results to exact inputs/targets."""
import math,re
HIT_ENDPOINT='biochemical Kd <= 100 nM binding proxy'
HIT_UNITS='uncalibrated kernel score'
def load_hit_model(path):
 import numpy as np
 with np.load(path,allow_pickle=False) as source:z={key:source[key] for key in source.files}
 required={'alpha','mean','train','threshold','protein_kernel','drug_kernel','drug_ids','smiles','target_ids','target_sequences'}
 if not required.issubset(z):raise ValueError('Model bundle is missing required arrays')
 nd=len(z['drug_ids']);nt=len(z['target_ids']);train=z['train']
 if train.ndim!=1 or train.dtype.kind not in 'iu' or not len(train) or len(set(map(int,train)))!=len(train) or train.min()<0 or train.max()>=nd:raise ValueError('Invalid model training indices')
 shapes={'alpha':(len(train),nt),'mean':(nt,),'protein_kernel':(nt,nt),'drug_kernel':(nd,nd),'smiles':(nd,),'target_sequences':(nt,),'target_ids':(nt,),'drug_ids':(nd,),'threshold':()}
 for key,shape in shapes.items():
  if z[key].shape!=shape:raise ValueError('Model array dimension mismatch: '+key)
 for key in ['alpha','mean','threshold','protein_kernel','drug_kernel']:
  if not np.isfinite(z[key]).all():raise ValueError('Non-finite model values: '+key)
 if len(set(map(str,z['target_ids'])))!=nt:raise ValueError('Duplicate model target identities')
 return z
def supported_rows(z):return [str(n) for n in z['target_ids'] if re.match(r'^(EGFR|ERBB2|BRAF|ALK|MET|KIT|PIK3CA|AKT1)(?:$|\(|-)',str(n))]
def validate_hit_result(value,parameters,path):
 from rdkit import Chem
 z=load_hit_model(path);mol=Chem.MolFromSmiles(parameters['smiles'])
 if mol is None or value.get('canonical_smiles')!=Chem.MolToSmiles(mol):raise ValueError('Result does not match the requested molecule')
 if value.get('endpoint')!=HIT_ENDPOINT or value.get('units')!=HIT_UNITS or value.get('probability') is not False or value.get('threshold')!=float(z['threshold']):raise ValueError('HIT endpoint, units or decision threshold mismatch')
 rows=value.get('predictions');expected=supported_rows(z)
 if not isinstance(rows,list) or len(rows)!=len(expected) or [r.get('target') for r in rows]!=expected:raise ValueError('Missing, duplicate, unexpected or reordered prediction targets')
 for row in rows:
  score=row.get('score')
  if type(score) not in (int,float) or not math.isfinite(score) or type(row.get('predicted_binding_hit')) is not bool or row['predicted_binding_hit']!=(score>=value['threshold']):raise ValueError('Invalid score or threshold decision')
 similarity=value.get('maximum_training_Tanimoto')
 if type(similarity) not in (int,float) or not math.isfinite(similarity) or not 0<=similarity<=1:raise ValueError('Invalid training similarity')