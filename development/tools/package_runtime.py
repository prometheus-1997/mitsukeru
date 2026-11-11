"""Assemble only the Windows scientific inference runtime; all paths stay on E:."""
import json,os,shutil,sys,re
from pathlib import Path
from importlib import metadata
from packaging.requirements import Requirement
BASE=Path(r'E:\Codex-Projects\Mitsureku v2');RELEASE=Path(r'E:\Codex-Projects\MetaStability-x-Mitsukeru-v2');OUT=RELEASE/'runtime/python'
SITES=[BASE/'execution-2026-11-04/envs/science/Lib/site-packages',BASE/'execution-2026-11-04-extended/envs/terra-dock/Lib/site-packages']
PY=BASE/'execution-2026-11-04/tools/python/cpython-3.11-windows-x86_64-none'
normal=lambda n:re.sub(r'[-_.]+','-',n).lower()
dists={}
for root in SITES:
 for d in metadata.distributions(path=[str(root)]):dists[normal(d.metadata['Name'])]=(root,d)
needed=['numpy','rdkit','psutil','scipy','scikit-learn','joblib','threadpoolctl','pandas','meeko','gemmi','biopython','pillow','packaging','setuptools','tqdm']
selected={};pending=list(needed)
while pending:
 name=normal(pending.pop())
 if name in selected:continue
 if name not in dists:raise ValueError('Missing runtime distribution '+name)
 root,dist=dists[name];selected[name]=(root,dist)
 for raw in dist.requires or []:
  req=Requirement(raw)
  if req.marker is None or req.marker.evaluate({'extra':''}):pending.append(req.name)
renamed=[];copied=[]
def ignore(folder,names):
 return [n for n in names if n in {'__pycache__','.git','tests','test','docs','doc','examples','examples_','Scripts','include','tcl','libs'} or n.endswith(('.whl','.pyc','.pyo','.log'))]
def clone(src,dst):
 if dst.exists():return
 if src.is_dir():shutil.copytree(src,dst,ignore=ignore,copy_function=clone_file)
 else:dst.parent.mkdir(parents=True,exist_ok=True);clone_file(src,dst)
def clone_file(src,dst):
 # Assets remain self-contained if another linked path is removed.
 try:os.link(src,dst)
 except OSError:shutil.copy2(src,dst)
 return str(dst)
OUT.mkdir(parents=True,exist_ok=True)
for name in ('python.exe','pythonw.exe','python3.dll','python311.dll','vcruntime140.dll','vcruntime140_1.dll','DLLs','Lib','LICENSE.txt'):
 src=PY/name
 if src.exists():clone(src,OUT/name)
site=OUT/'Lib/site-packages';site.mkdir(parents=True,exist_ok=True)
for name,(root,dist) in sorted(selected.items()):
 tops=sorted({str(p).replace('\\','/').split('/')[0] for p in dist.files or [] if not str(p).startswith('..')})
 for top in tops:
  src=root/top
  if src.exists() and not top.endswith(('.whl','-stubs')):clone(src,site/top)
 copied.append({'name':dist.metadata['Name'],'version':dist.version})
# Exactly two authored Markdown handoffs: preserve third-party license text as TXT.
for p in sorted(set(OUT.rglob('*.md')) | set(OUT.rglob('*.MD'))):
 if not p.exists():continue
 dest=p.with_suffix(p.suffix+'.txt');p.rename(dest);renamed.append({'original':str(p.relative_to(OUT)),'packaged':str(dest.relative_to(OUT))})
(RELEASE/'runtime/runtime-manifest.json').write_text(json.dumps({'python':'3.11.15','scope':'Windows x64 inference runtime; development packages, cached wheels, experiments and test suites excluded','distributions':copied,'third_party_markdown_preserved_as_text':renamed},indent=2),encoding='utf-8')
print(json.dumps({'distributions':copied,'python':str(OUT/'python.exe'),'renamed_notices':len(renamed)},indent=2))
