"""Execute repository probes in the authorized IntelQuest AI sandbox."""
import json,sys
from pathlib import Path
stage=Path(__file__).resolve().parents[1]
research=stage.parent/"research/docking-methods-2026-11-09"
sys.path.insert(0,str(research/"operator-lib"))
from daytona import Daytona,DaytonaConfig
key=json.loads((stage/"private/daytona/service-key.json").read_text())["value"]
sandbox=Daytona(DaytonaConfig(api_key=key,target="us",otel_enabled=False)).get("mitsukeru-v2-engine")
if str(sandbox.state).lower().split(".")[-1]!="started":sandbox.start(timeout=180)
r=sandbox.process.exec("id; command -v cmake; command -v g++; command -v conda; command -v micromamba; free -m; uname -m",timeout=40)
print(r.result)
(research/"remote-environment.txt").write_text(r.result,encoding="utf8")
remote="/opt/mitsukeru/research/docking-audit-2026-11-09"
sandbox.process.exec("mkdir -p "+remote,timeout=20)
for name in ("Protenix-Dock","haddock3","meetdock"):
    sandbox.fs.upload_file(str(research/name/"source.zip"),remote+"/"+name+".zip")
print("Uploaded pinned repository sources to the existing authorized CPU sandbox.")
