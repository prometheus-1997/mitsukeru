import json,sys
from pathlib import Path
stage=Path(__file__).resolve().parents[1];research=stage.parent/"research/docking-methods-2026-11-09"
sys.path.insert(0,str(research/"operator-lib"))
from daytona import Daytona,DaytonaConfig
key=json.loads((stage/"private/daytona/service-key.json").read_text())["value"]
s=Daytona(DaytonaConfig(api_key=key,target="us",otel_enabled=False)).get("mitsukeru-v2-engine")
base="/opt/mitsukeru/research/docking-audit-2026-11-09"
script=r"""set -eu
cd /opt/mitsukeru/research/docking-audit-2026-11-09
/opt/mitsukeru/runtime/python/bin/python - <<'PY'
from pathlib import Path
import shutil,json
base=Path.cwd().resolve()
cache=Path("/root/.cache/pip/http-v2").resolve()
assert cache==Path("/root/.cache/pip/http-v2")
if cache.is_dir():shutil.rmtree(cache)
removed=0
for pattern in ("*.conda","*.tar.bz2"):
 for path in (base/"mamba/pkgs").glob(pattern):
  assert path.resolve().is_relative_to(base/"mamba/pkgs")
  removed+=path.stat().st_size;path.unlink()
print(json.dumps({"removed_compressed_package_bytes":removed,"disk_free_bytes":shutil.disk_usage(base).free}),flush=True)
PY
export PIP_NO_CACHE_DIR=1
export PIP_DISABLE_PIP_VERSION_CHECK=1
export MAMBA_ROOT_PREFIX="$PWD/mamba"
tools/bin/micromamba install -y -p "$PWD/meetdock-env" -c conda-forge -c bioconda matplotlib
(cd meetdock; export PATH="/opt/mitsukeru/research/docking-audit-2026-11-09/meetdock-env/bin:$PATH"; printf 'y\n' | python meetdockAZ.py) >meetdock-retry.log 2>&1 || true
echo 'torch==2.3.0+cpu' >cpu-constraints.txt
protenix-env/bin/pip install --index-url https://download.pytorch.org/whl/cpu 'torch==2.3.0+cpu'
cd Protenix-Dock
../protenix-env/bin/pip install -c ../cpu-constraints.txt --extra-index-url https://download.pytorch.org/whl/cpu -r requirements.txt
PXDOCK_ENABLE_AVX2=0 ../protenix-env/bin/python setup.py install
../protenix-env/bin/python - <<'PY'
from pathlib import Path
import os,json,time
from pxdock import ProtenixDock
from pxdock.dock.utils import parse_pocket_config
root=Path.cwd();config=parse_pocket_config(str(root/"examples/5s8i_pocket.config"))
quota=Path("/sys/fs/cgroup/cpu.max").read_text().split()
threads=min(len(os.sched_getaffinity(0)),max(1,int(quota[0])//int(quota[1])))if quota[0]!="max"else len(os.sched_getaffinity(0))
dock=ProtenixDock(str(root/"examples/5s8i_protein_prepared.pdb"),nthreads=threads)
dock.set_box([config["center_"+axis]for axis in "xyz"],[config["size_"+axis]for axis in "xyz"])
start=time.monotonic();dock.generate_cache_maps(spacing=0.5)
output=dock.run_docking(str(root/"examples/5s8i_ligand_prepared.sdf"),num_walker=16,out_dir=str(root/"mitsukeru-example-output"))
Path("mitsukeru-execution.json").write_text(json.dumps({"example":"5S8I","walkers":16,"spacing":0.5,"threads":threads,"seconds":time.monotonic()-start,"output":str(output),"affinity":False}))
print("PROTENIX_CPU_EXAMPLE_COMPLETED",output,flush=True)
PY
cd ..
protenix-env/bin/pip install -c cpu-constraints.txt fair-esm==2.0.0 pytorch-lightning==1.9.5 torchmetrics==0.11.4 einops==0.6.1
export TORCH_HOME="$PWD/geodock-model-cache"
protenix-env/bin/python -u run-geodock.py
"""
s.fs.upload_file(script.encode(),base+"/continue-cpu.sh")
r=s.process.exec("nohup bash "+base+"/continue-cpu.sh >"+base+"/cpu-continuation.log 2>&1 < /dev/null & echo $!",timeout=15)
(research/"cpu-continuation-job.json").write_text(json.dumps({"pid":r.result.strip(),"remote":base,"log":"cpu-continuation.log"}))
print("Removed redundant package caches. Continuing the repository workflows sequentially with an explicitly CPU-only Torch constraint.")
