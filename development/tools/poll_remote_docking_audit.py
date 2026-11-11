import json,sys
from pathlib import Path
stage=Path(__file__).resolve().parents[1]
research=stage.parent/"research/docking-methods-2026-11-09"
sys.path.insert(0,str(research/"operator-lib"))
from daytona import Daytona,DaytonaConfig
key=json.loads((stage/"private/daytona/service-key.json").read_text())["value"]
sandbox=Daytona(DaytonaConfig(api_key=key,target="us",otel_enabled=False)).get("mitsukeru-v2-engine")
if hasattr(sandbox,"refresh_activity"):sandbox.refresh_activity()
record=json.loads((research/"remote-job.json").read_text())
r=sandbox.process.exec("tail -n 18 "+record["remote"]+"/cpu-continuation.log; tail -n 14 "+record["remote"]+"/meetdock-retry.log; df -m /; cat /sys/fs/cgroup/memory.current",timeout=35)
(research/"remote-progress.txt").write_text(r.result,encoding="utf8")
print(r.result.encode("ascii","replace").decode())
