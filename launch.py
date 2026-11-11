"""Create a writable operating copy outside the immutable distribution."""
from pathlib import Path
import os,shutil,subprocess,sys,json,threading,time,urllib.request,webbrowser
PACKAGE=Path(__file__).resolve().parent
WORK=PACKAGE.parent/'Mitsukeru-v2-userdata'/'application'
def stage():
 for src in (PACKAGE/'app').rglob('*'):
  if not src.is_file():continue
  dst=WORK/src.relative_to(PACKAGE/'app');dst.parent.mkdir(parents=True,exist_ok=True)
  if dst.exists() and dst.stat().st_size==src.stat().st_size and dst.stat().st_mtime_ns==src.stat().st_mtime_ns:continue
  if dst.exists():dst.unlink()
  if src.suffix.lower() in ('.json','.py','.js','.mjs','.html','.css','.txt','.svg'):shutil.copy2(src,dst)
  else:
   try:os.link(src,dst)
   except OSError:shutil.copy2(src,dst)
 return WORK
def existing_service():
 try:
  with urllib.request.urlopen('http://127.0.0.1:4382/api/health',timeout=1) as response:health=json.load(response)
  return health.get('root')==str(WORK.resolve())
 except Exception:return False

def open_when_ready():
 for _ in range(120):
  if existing_service():webbrowser.open('http://127.0.0.1:4382');return
  time.sleep(.5)

if __name__=='__main__':
 if '--stage-only' not in sys.argv and existing_service():
  webbrowser.open('http://127.0.0.1:4382');sys.exit(0)
 root=stage();env=dict(os.environ);env.update(MITSUKERU_RUNTIME_ROOT=str(PACKAGE/'runtime'),PYTHONPATH=str(PACKAGE/'runtime/python/Lib/site-packages'),PYTHONDONTWRITEBYTECODE='1',PYTHONNOUSERSITE='1',TEMP=str(root/'temp'),TMP=str(root/'temp'))
 (root/'temp').mkdir(exist_ok=True)
 if '--stage-only' in sys.argv:print(root)
 else:
  threading.Thread(target=open_when_ready,daemon=True).start()
  sys.exit(subprocess.call([str(PACKAGE/'runtime/python/python.exe'),'-B','-m','mitsukeru.server','--port','4382'],cwd=root,env=env))
