import json,sys
from pathlib import Path
stage=Path(__file__).resolve().parents[1];research=stage.parent/"research/docking-methods-2026-11-09"
sys.path.insert(0,str(research/"operator-lib"))
from daytona import Daytona,DaytonaConfig
key=json.loads((stage/"private/daytona/service-key.json").read_text())["value"]
s=Daytona(DaytonaConfig(api_key=key,target="us",otel_enabled=False)).get("mitsukeru-v2-engine")
remote="/opt/mitsukeru/research/docking-audit-2026-11-09"
script=r"""set -eu
cd /opt/mitsukeru/research/docking-audit-2026-11-09
/opt/mitsukeru/runtime/python/bin/python - <<'PY'
from pathlib import Path
import zipfile,stat,shutil
root=Path("haddock3").resolve()
with zipfile.ZipFile("haddock3.zip") as z:
 for info in z.infolist():
  parts=Path(info.filename).parts[1:]
  if not parts:continue
  p=root.joinpath(*parts)
  if p.is_file() and p.resolve().is_relative_to(root):
   mode=stat.S_IMODE(info.external_attr>>16)
   if mode:p.chmod(mode)
build=root/"build"
if build.is_dir() and build.resolve().is_relative_to(root):shutil.rmtree(build)
PY
haddock-env/bin/pip install --disable-pip-version-check ./haddock3
cd haddock3/examples/docking-protein-ligand
../../../haddock-env/bin/python - <<'PY'
import os
from pathlib import Path
p=Path("docking-protein-ligand-test.cfg")
Path("mitsukeru-audit.cfg").write_text(p.read_text().replace("ncores = 10","ncores = "+str(len(os.sched_getaffinity(0)))).replace('run_dir = "run1-test"','run_dir = "run-mitsukeru-audit"'))
PY
../../../haddock-env/bin/haddock3 mitsukeru-audit.cfg
echo HADDOCK_EXAMPLE_COMPLETED
"""
s.fs.upload_file(script.encode(),remote+"/retry-haddock.sh")
r=s.process.exec("nohup bash "+remote+"/retry-haddock.sh >"+remote+"/haddock-retry.log 2>&1 < /dev/null & echo $!",timeout=15)
(research/"haddock-retry-job.json").write_text(json.dumps({"pid":r.result.strip(),"remote":remote,"log":"haddock-retry.log"}))
print("Restored the source archive’s executable permissions and restarted the HADDOCK3 build.")
