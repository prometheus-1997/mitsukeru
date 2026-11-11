import json,sys
from pathlib import Path
stage=Path(__file__).resolve().parents[1];research=stage.parent/"research/docking-methods-2026-11-09"
sys.path.insert(0,str(research/"operator-lib"))
from daytona import Daytona,DaytonaConfig
key=json.loads((stage/"private/daytona/service-key.json").read_text())["value"]
s=Daytona(DaytonaConfig(api_key=key,target="us",otel_enabled=False)).get("mitsukeru-v2-engine")
base="/opt/mitsukeru/research/docking-audit-2026-11-09"
pids=[]
for name in ("geodock-job.json","protenix-job.json","meetdock-job.json"):
 record=json.loads((research/name).read_text());pids.append(int(record["pid"].splitlines()[-1]))
code=r"""import json,os,shutil,time
from pathlib import Path
import psutil
base=Path('/opt/mitsukeru/research/docking-audit-2026-11-09').resolve()
pids=PIDS
terminated=[]
for pid in pids:
 try:
  process=psutil.Process(pid)
  if not any(str(base) in arg for arg in process.cmdline()):continue
  children=process.children(recursive=True)
  for child in children:
   try:child.terminate();terminated.append(child.pid)
   except psutil.Error:pass
  process.terminate()
  _,alive=psutil.wait_procs([*children,process],timeout=4)
  for child in alive:
   try:child.kill()
   except psutil.Error:pass
 except psutil.Error:pass
removed=[]
for relative in ('geodock-env','geodock-model-cache'):
 target=(base/relative).resolve()
 assert target.is_relative_to(base) and target!=base
 if target.is_dir():shutil.rmtree(target);removed.append(relative)
# The source archives and completed numerical runs are preserved.
disk=shutil.disk_usage(base)
memory=Path('/sys/fs/cgroup/memory.current').read_text().strip()
print(json.dumps({'terminated_research_children':terminated,'removed_redundant_environments':removed,
 'disk_total_bytes':disk.total,'disk_free_bytes':disk.free,'cgroup_memory_current_bytes':int(memory)}))
""".replace("PIDS",repr(pids))
s.fs.upload_file(code.encode(),base+"/recover-storage.py")
r=s.process.exec("/opt/mitsukeru/runtime/python/bin/python -u "+base+"/recover-storage.py",timeout=90)
(research/"storage-recovery.json").write_text(r.result)
print(r.result)
