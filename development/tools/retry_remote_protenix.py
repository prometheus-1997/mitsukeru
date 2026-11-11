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
import urllib.request
p=Path("tools/micromamba.tar.bz2")
p.write_bytes(urllib.request.urlopen("https://micro.mamba.pm/api/micromamba/linux-64/latest",timeout=120).read())
PY
sed 's|curl -L --fail https://micro.mamba.pm/api/micromamba/linux-64/latest -o tools/micromamba.tar.bz2|true|' run-protenix.sh >run-protenix-fixed.sh
bash run-protenix-fixed.sh
"""
s.fs.upload_file(script.encode(),remote+"/retry-protenix.sh")
r=s.process.exec("nohup bash "+remote+"/retry-protenix.sh >"+remote+"/protenix.log 2>&1 < /dev/null & echo $!",timeout=15)
(research/"protenix-job.json").write_text(json.dumps({"pid":r.result.strip(),"remote":remote,"log":"protenix.log"}))
print("Using Python download in the minimal Linux image; Protenix-Dock CPU setup restarted.")
