"""Verified coordinate geometry and real fpocket cavity artifacts."""
import json,pathlib,threading,copy
from .foundation import sha
from .structure_geometry import distance_angstrom,angle_degrees
from .structure_contacts import contact_layers
from .structure_mapping import apply_mapping,sequence_sha
class StructureData:
 def __init__(self,root,catalog):
  self.root=pathlib.Path(root).resolve();self.catalog=catalog;self.cache={};self.lock=threading.RLock();self.index_path=self.root/'data/geometry/index.json';self.index=json.loads(self.index_path.read_text(encoding='utf-8'));self.index_sha256=sha(self.index_path)
  from .foundation import canonical
  self.catalog_hash=sha(self.root/'data/targets/catalog.json') if (self.root/'data/targets/catalog.json').exists() else None
  if self.catalog_hash and self.index.get('catalog_sha256')!=self.catalog_hash:raise ValueError('Structure geometry catalog does not match the target catalog')
  self.mapping_index_path=self.root/'data/structure-mapping/index.json';self.mapping_index_sha256=sha(self.mapping_index_path) if self.mapping_index_path.exists() else None
  self.mapping_index=json.loads(self.mapping_index_path.read_text(encoding='utf-8')) if self.mapping_index_sha256 else None
  if self.mapping_index and self.catalog_hash and self.mapping_index.get('catalog_sha256')!=self.catalog_hash:raise ValueError('SIFTS mapping catalog mismatch')
  terrain=self.root/'data/terrain/index.json';self.terrain_index_sha256=sha(terrain) if terrain.exists() else None
  self.depth_index_path=next((self.root/path for path in ['data/pocket-depth-v2/index.json','data/pocket-depth/index.json'] if (self.root/path).exists()),None);self.depth_index_sha256=sha(self.depth_index_path) if self.depth_index_path else None
 def _path(self,relative,digest=None):
  p=(self.root/relative).resolve()
  if not p.is_relative_to(self.root) or not p.is_file() or digest and sha(p)!=digest:raise ValueError('Scientific structure artifact changed or missing')
  return p
 def source(self,target,id):
  t=next((t for t in self.catalog['targets'] if t['symbol']==target),None)
  if t is None:raise KeyError('Unknown oncology target')
  s=next((s for s in t['structures'] if s.get('id',t['accession']+'-AF')==id),None)
  if s is None:raise KeyError('Unknown structure for this target')
  self._path(s['path'],s['sha256']);return t,s
 def geometry(self,target,id):
  t,s=self.source(target,id)
  if sha(self.index_path)!=self.index_sha256:raise ValueError('Structure geometry catalog changed; reopen the local service')
  entry=next((e for e in self.index['structures'] if e['target']==target and e['structure_id']==id),None)
  if not entry or entry['source_sha256']!=s['sha256']:raise ValueError('Geometry does not match the chosen structure')
  path=self._path(entry['path'],entry['sha256'])
  with self.lock:
   if entry['sha256'] not in self.cache:self.cache[entry['sha256']]=json.loads(path.read_text(encoding='utf-8'))
   data=self.cache[entry['sha256']]
   provenance=data.get('provenance',{})
   if data.get('target')!=target or data.get('structure_id')!=id or data.get('accession')!=t['accession'] or data.get('coordinate_units')!='angstrom' or provenance.get('source_sha256',provenance.get('input_sha256'))!=s['sha256']:raise ValueError('Geometry payload does not match the selected target/source')
   if s['kind']=='rcsb_experimental' and self.mapping_index is not None:
    if sha(self.mapping_index_path)!=self.mapping_index_sha256:raise ValueError('SIFTS mapping catalog changed; reopen the local service')
    me=next((e for e in self.mapping_index['entries'] if e['target']==target and e['structure_id']==id),None)
    if not me or me['source_sha256']!=s['sha256'] or me['canonical_sequence_sha256']!=sequence_sha(t['sequence']):raise ValueError('SIFTS mapping source mismatch')
    mp=self._path(me['path'],me['sha256']);self._path(me['sifts_path'],me['sifts_sha256'])
    mapped=json.loads(mp.read_text(encoding='utf-8'))
    if mapped.get('sifts_sha256')!=me['sifts_sha256']:raise ValueError('SIFTS source fingerprint mismatch')
    data=apply_mapping(data,mapped,t);data['provenance']['residue_mapping']['artifact_sha256']=me['sha256']
   return data
 def geometry_public(self,target,id):
  data=self.geometry(target,id);key=("contacts",data["provenance"]["source_sha256"],target,id)
  with self.lock:
   if key not in self.cache:self.cache[key]=contact_layers(data)
   contacts=self.cache[key]
  return {"chemical_contacts":contacts}|{k:v for k,v in data.items() if k!='atoms'}|{'artifact_sha256':next(e['sha256'] for e in self.index['structures'] if e['target']==target and e['structure_id']==id)}
 def pockets(self,target,id):
  t,s=self.source(target,id);index=self.root/'data/terrain/index.json'
  if not index.exists():return {'status':'unavailable','pockets':[],'reason':'Pocket geometry is not available for this structure.'}
  if self.terrain_index_sha256 and sha(index)!=self.terrain_index_sha256:raise ValueError('Pocket catalog changed; reopen the local service')
  entries=json.loads(index.read_text(encoding='utf-8'))['runs'];key='alphafold' if s['kind']=='alphafold_predicted' else id;entry=next((e for e in entries if e['symbol']==target and e['structure_id']==key),None)
  if not entry:return {'status':'unavailable','pockets':[],'reason':'Pocket geometry is not available for this structure.'}
  if not entry.get('result_sha256'):raise ValueError('Pocket result fingerprint is missing')
  path=self._path(entry['result_path'],entry['result_sha256']);data=json.loads(path.read_text(encoding='utf-8'))
  if data['input_sha256']!=s['sha256'] or data.get('symbol')!=target or data.get('structure_id')!=key or data.get('accession')!=t['accession']:raise ValueError('Pocket data does not match the selected coordinates')
  if data['execution']['status']!='success':return {'status':'failed','pockets':[],'reason':'Pocket calculation did not finish for this structure.'}
  data=copy.deepcopy(data)
  depth_path=self.depth_index_path
  if depth_path:
   if sha(depth_path)!=self.depth_index_sha256:raise ValueError('Pocket-depth catalog changed; reopen the local service')
   depth_index=json.loads(depth_path.read_text(encoding='utf-8'))
   if depth_index['source_index_sha256']!=self.terrain_index_sha256:raise ValueError('Pocket-depth source catalog mismatch')
   de=next((r for r in depth_index['runs'] if r['symbol']==target and r['structure_id']==key),None)
   if de:
    dv=json.loads(self._path(de['result_path'],de['result_sha256']).read_text(encoding='utf-8'))
    if dv['source_result_sha256']!=entry['result_sha256'] or dv['input_structure_sha256']!=s['sha256'] or dv['symbol']!=target or dv['structure_id']!=key:raise ValueError('Pocket-depth identity mismatch')
    if len(dv['pockets'])!=len(data['pockets']) or len({p['pocket_id'] for p in dv['pockets']})!=len(dv['pockets']):raise ValueError('Pocket-depth record coverage mismatch')
    for pocket in data['pockets']:
     depth=next((d for d in dv['pockets'] if d['pocket_id']==pocket['id']),None)
     if not depth or depth['unit']!='angstrom' or depth['source_alpha_spheres_sha256']!=pocket['alpha_spheres_pqr_sha256']:raise ValueError('Pocket-depth sphere or units mismatch')
     pocket['solvent_path_depth']=depth
    data['depth_method']={'method':depth_index['method'],'parameters':depth_index['parameters'],'limitations':depth_index['limitations'],'artifact_sha256':de['result_sha256'],'result_path':de['result_path'],'grid_spacing_angstrom':dv.get('grid_spacing_angstrom',depth_index['parameters'].get('grid_spacing_angstrom'))}
  return data|{'status':'ready','artifact_sha256':sha(path),'result_path':entry['result_path']}
 def pocket(self,target,id,number):
  data=self.pockets(target,id);p=next((p for p in data['pockets'] if p['id']==number),None)
  if p is None:raise ValueError('Choose a computed pocket from the current structure')
  return data,p
 def spheres(self,target,id,number):
  data,p=self.pocket(target,id,number);path=self._path(p['alpha_spheres_pqr_path'],p['alpha_spheres_pqr_sha256']);return path.read_text(encoding='utf-8')
 def pocket_context(self,target,id,number):
  if number is None:return None
  if type(number) is not int or number<1:raise ValueError('Invalid pocket selection')
  data,p=self.pocket(target,id,number)
  depth=data.get('depth_method');depth_context={'result_path':depth['result_path'],'sha256':depth['artifact_sha256'],'method':depth['method'],'grid_spacing_angstrom':depth['grid_spacing_angstrom'],'measurement':p.get('solvent_path_depth')} if depth else None
  return {'depth':depth_context,'id':p['id'],'structure_id':id,'result_path':data['result_path'],'result_sha256':data['artifact_sha256'],'input_sha256':data['input_sha256'],'alpha_spheres_path':p['alpha_spheres_pqr_path'],'alpha_spheres_sha256':p['alpha_spheres_pqr_sha256'],'definition':'fpocket cavity; structural study context, not a binding-model input'}
 def measure(self,target,id,body):
  if not isinstance(body,dict) or set(body)-{'kind','residue_ids'}:raise ValueError('Invalid measurement request')
  kind=body.get('kind');ids=body.get('residue_ids');count=2 if kind=='distance' else 3 if kind=='angle' else None
  if not count or not isinstance(ids,list) or len(ids)!=count or any(not isinstance(i,str) for i in ids) or len(set(ids))!=count:raise ValueError('Select two distinct C-alpha residues for distance or three for an angle')
  geometry=self.geometry(target,id);residues={r['id']:r for r in geometry['residues'] if r['ca_xyz'] is not None}
  if any(i not in residues for i in ids):raise ValueError('Measurement residue is not present in this structure')
  points=[residues[i]['ca_xyz'] for i in ids];value=distance_angstrom(*points) if count==2 else angle_degrees(*points)
  return {'kind':kind,'value':value,'unit':'angstrom' if count==2 else 'degrees','atom':'CA','residue_ids':ids,'coordinates':points,'source_sha256':geometry['provenance']['input_sha256'] if 'input_sha256' in geometry['provenance'] else self.source(target,id)[1]['sha256']}
