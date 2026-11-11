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
export MAMBA_ROOT_PREFIX="$PWD/mamba"
while [ ! -x tools/bin/micromamba ]; do sleep 2; done
tools/bin/micromamba create -y -p "$PWD/meetdock-env" -c conda-forge -c bioconda python=3.9 'numpy<1.24' 'pandas<2' biopython=1.78 'scikit-learn<1' scipy joblib pyteomics msms
export PATH="$PWD/meetdock-env/bin:$PATH"
cd meetdock
printf 'y\n' | python meetdockAZ.py
echo MEETDOCK_EXAMPLE_COMPLETED
"""
s.fs.upload_file(script.encode(),remote+"/run-meetdock.sh")
r=s.process.exec("nohup bash "+remote+"/run-meetdock.sh >"+remote+"/meetdock.log 2>&1 < /dev/null & echo $!",timeout=15)
(research/"meetdock-job.json").write_text(json.dumps({"pid":r.result.strip(),"remote":remote,"log":"meetdock.log"}))
print("Started the original MeetDock sampling-and-scoring example in an isolated legacy-compatible environment.")
