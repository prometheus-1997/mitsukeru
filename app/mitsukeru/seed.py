"""Register packaged immutable inference artifacts; never copy experiments."""
import json
from .foundation import Foundation,ROOT,sha

def seed(f):
 model=f.root/'models/Davis-HIT-kernel-model.npz';provenance=f.root/'data/provenance/hit-kernel.json'
 if not model.is_file() or not provenance.is_file():raise FileNotFoundError('Packaged baseline binding model or provenance is missing')
 record=json.loads(provenance.read_text(encoding='utf8'))
 if sha(model)!=record['model_sha256']:raise ValueError('Packaged baseline model integrity mismatch')
 metadata={'source':'Public Davis2011 matched biochemical panel; audited historical experiment','endpoint':'Kd <= 100 nM biochemical binding proxy','units':'raw kernel score; threshold0.15; not calibrated probability','scope':'Exploratory previously inspected evaluation. Uneven family support; not validated specificity, clinical efficacy or ADMET. KRAS/ESR1 absent.','metrics':record['metrics'],'targets':['EGFR','ERBB2','BRAF','ALK','MET','KIT','PIK3CA','AKT1'],'unsupported_targets':['KRAS','ESR1'],'dependencies':[{'path':provenance.relative_to(f.root).as_posix(),'sha256':sha(provenance)}]}
 return [f.register('model','Oncology binding HIT kernel / exploratory',model,metadata)]

if __name__=='__main__':
 f=Foundation(autostart=False)
 try:print(json.dumps({'registered':seed(f)},indent=2))
 finally:f.close()
