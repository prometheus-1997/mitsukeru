import json,sys
from pathlib import Path
stage=Path(__file__).resolve().parents[1]
research=stage.parent/"research/docking-methods-2026-11-09"
sys.path.insert(0,str(research/"operator-lib"))
from daytona import Daytona,DaytonaConfig
key=json.loads((stage/"private/daytona/service-key.json").read_text())["value"]
sandbox=Daytona(DaytonaConfig(api_key=key,target="us",otel_enabled=False)).get("mitsukeru-v2-engine")
remote="/opt/mitsukeru/research/docking-audit-2026-11-09"
script=r"""set -eu
cd /opt/mitsukeru/research/docking-audit-2026-11-09
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y --no-install-recommends build-essential cmake libboost-log-dev libboost-program-options-dev libboost-python-dev libboost-serialization-dev python3-dev git gfortran csh libxrender1 libxext6 procps
/opt/mitsukeru/runtime/python/bin/python - <<'PY'
from pathlib import Path
import zipfile
root=Path(".")
for name in ("Protenix-Dock","haddock3","meetdock"):
    destination=root/name
    destination.mkdir(exist_ok=True)
    with zipfile.ZipFile(name+".zip") as z:
        for info in z.infolist():
            parts=Path(info.filename).parts[1:]
            if not parts:continue
            path=destination/Path(*parts)
            assert path.resolve().is_relative_to(destination.resolve())
            if info.is_dir():path.mkdir(parents=True,exist_ok=True)
            else:path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(z.read(info))
PY
/opt/mitsukeru/runtime/python/bin/python -m venv haddock-env
haddock-env/bin/pip install --disable-pip-version-check ./haddock3
cd haddock3/examples/docking-protein-ligand
../../../haddock-env/bin/python - <<'PY'
import os
from pathlib import Path
p=Path("docking-protein-ligand-test.cfg")
s=p.read_text().replace("ncores = 10","ncores = "+str(len(os.sched_getaffinity(0))))
s=s.replace('run_dir = "run1-test"','run_dir = "run-mitsukeru-audit"')
Path("mitsukeru-audit.cfg").write_text(s)
PY
../../../haddock-env/bin/haddock3 mitsukeru-audit.cfg
echo HADDOCK_EXAMPLE_COMPLETED
"""
sandbox.fs.upload_file(script.encode(),remote+"/run-audit.sh")
result=sandbox.process.exec("nohup bash "+remote+"/run-audit.sh >"+remote+"/run-audit.log 2>&1 < /dev/null & echo $!",timeout=15)
(research/"remote-job.json").write_text(json.dumps({"remote":remote,"pid":result.result.strip(),"state":"started"},indent=2))
print("Started isolated HADDOCK3 installation and official ligand-docking example.")
