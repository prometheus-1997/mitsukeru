import json,sys
from pathlib import Path
stage=Path(__file__).resolve().parents[1];research=stage.parent/"research/docking-methods-2026-11-09"
sys.path.insert(0,str(research/"operator-lib"))
from daytona import Daytona,DaytonaConfig
key=json.loads((stage/"private/daytona/service-key.json").read_text())["value"]
s=Daytona(DaytonaConfig(api_key=key,target="us",otel_enabled=False)).get("mitsukeru-v2-engine")
if hasattr(s,"refresh_activity"):s.refresh_activity()
remote="/opt/mitsukeru/research/docking-audit-2026-11-09"
r=s.process.exec("du -m -d 1 "+remote+" /root/.cache/pip 2>/dev/null; tail -n 15 "+remote+"/protenix.log; tail -n 8 "+remote+"/geodock.log; find "+remote+"/haddock3/examples/docking-protein-ligand/run-mitsukeru-audit -name 'capri_ss.tsv' | tail -n 3",timeout=40)
(research/"storage-and-progress.txt").write_text(r.result,encoding="utf8")
print(r.result.encode("ascii","replace").decode())
