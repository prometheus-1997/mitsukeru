import json,hashlib,shutil,os
from pathlib import Path
P=Path('E:/Codex-Projects/Mitsureku v2');B=P/'build';S=P/'release-work';F=Path('E:/Codex-Projects/MetaStability-x-Mitsukeru-v2');A=F/'app'
I=json.loads((S/'backend-runtime-inventory.json').read_text());copied=[]
def cp(src,dst):
 src=Path(src);dst=Path(dst)
 if not src.is_file():raise FileNotFoundError(str(src))
 dst.parent.mkdir(parents=True,exist_ok=True)
 if dst.exists():
  if dst.stat().st_size==src.stat().st_size and dst.stat().st_mtime_ns==src.stat().st_mtime_ns:return
  dst.unlink()
 if src.suffix.lower() in ('.json','.py','.js','.mjs','.html','.css','.txt','.md','.svg'):shutil.copy2(src,dst)
 else:
  try:os.link(src,dst)
  except OSError:shutil.copy2(src,dst)
 copied.append(dst.relative_to(F).as_posix())
def rel(n):cp(S/'app'/n if (S/'app'/n).is_file() else B/n,A/n)
def tree(n):
 for p in sorted((B/n).rglob('*')):
  if p.is_file() and not any(s in p.parts for s in ('__pycache__','.git')) and p.suffix.lower() not in ('.log','.pyc','.md'):cp(p,A/p.relative_to(B))
for k in ('backend_modules','required_script_closure','required_models','small_generated_runtime_manifests','required_lookup_data'):
 for n in I[k]:rel(n)
for n in ('data/targets','data/geometry','data/pocket-depth-v2','data/structure-mapping','data/docking'):tree(n)
rel('data/terrain/index.json')
for row in json.loads((B/'data/terrain/index.json').read_text())['runs']:
 n=row['result_path'];rel(n);d=json.loads((B/n).read_text())
 for pocket in d.get('pockets',[]):
  for k in ('alpha_spheres_pqr_path','contact_atoms_pdb_path'):
   if pocket.get(k):rel(pocket[k])
# Retain numerical fields and their preparation provenance; omit solver run logs.
ei=json.loads((B/'data/electrostatics/index.json').read_text())
for row in ei['structures']:
 n=row['path'];d=json.loads((B/n).read_text());art=d.get('artifacts',{})
 if isinstance(art,dict):
  keep={k:v for k,v in art.items() if 'log' not in k.lower()}
  d['artifacts']=keep
  for v in keep.values():
   if isinstance(v,dict) and v.get('path') and (B/v['path']).is_file():rel(v['path'])
   elif isinstance(v,str) and (B/v).is_file():rel(v)
 rel(row['potential_path']);out=A/n;out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(d,separators=(',',':'))+'\n');row['sha256']=hashlib.sha256(out.read_bytes()).hexdigest()
(A/'data/electrostatics/index.json').write_text(json.dumps(ei,indent=2)+'\n')
for n in ('deployment/docking/vina_1.2.7_win.exe','deployment/docking/VINA-LICENSE.txt','deployment/docking/gnina/gnina.cuda12.8.static'):rel(n)
gbase=B/'deployment/docking/gnina';gm=json.loads((gbase/'runtime-manifest.json').read_text())
for pkg in gm['packages']:
 for item in pkg['extracted_files']:
  n=item['path'];dest=n+'.txt' if n.lower().endswith('.md') else n
  cp(gbase/n,A/'deployment/docking/gnina'/dest);item['path']=dest
out=A/'deployment/docking/gnina/runtime-manifest.json';out.write_text(json.dumps(gm,indent=2)+'\n')
for p in gbase.glob('*'):
 if p.is_file() and any(x in p.name.lower() for x in ('license','release','notice')):cp(p,A/'deployment/docking/gnina'/(p.name+'.txt' if p.suffix.lower()=='.md' else p.name))
WEB=S/'app/web' if (S/'app/web/index.html').is_file() else B/'web'
for p in WEB.rglob('*'):
 if p.is_file() and p.suffix.lower() not in ('.log','.pyc'):
  dest=A/'web'/p.relative_to(WEB);cp(p,dest.with_name(dest.name+'.txt') if dest.suffix.lower()=='.md' else dest)
for p in (S/'media').glob('*'):
 if p.is_file() and p.suffix.lower()!='.md':cp(p,F/'media'/p.name)
for p in (S/'docs').glob('*.md'):cp(p,F/p.name)
cp(S/'backend-runtime-inventory.json',A/'deployment/backend-runtime-inventory.json')
print(json.dumps({'copied':len(copied),'app_files':sum(p.is_file() for p in A.rglob('*')),'md_files':[p.relative_to(F).as_posix() for p in F.rglob('*.md')]}))
