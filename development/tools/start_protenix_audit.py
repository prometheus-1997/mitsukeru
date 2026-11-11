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
mkdir -p tools
curl -L --fail https://micro.mamba.pm/api/micromamba/linux-64/latest -o tools/micromamba.tar.bz2
tar -xjf tools/micromamba.tar.bz2 -C tools bin/micromamba
export MAMBA_ROOT_PREFIX="$PWD/mamba"
tools/bin/micromamba create -y -p "$PWD/protenix-env" -c conda-forge python=3.11 ambertools=23 boost=1.82 cmake pip rdkit
protenix-env/bin/python -m pip install --disable-pip-version-check --index-url https://download.pytorch.org/whl/cpu torch
cd Protenix-Dock
../protenix-env/bin/pip install --disable-pip-version-check -r requirements.txt
PXDOCK_ENABLE_AVX2=0 ../protenix-env/bin/python setup.py install
../protenix-env/bin/python - <<'PY'
from pathlib import Path
import os,json,time
from pxdock import ProtenixDock
from pxdock.dock.utils import parse_pocket_config
root=Path.cwd()
config=parse_pocket_config(str(root/"examples/5s8i_pocket.config"))
dock=ProtenixDock(str(root/"examples/5s8i_protein_prepared.pdb"),nthreads=len(os.sched_getaffinity(0)))
dock.set_box([config["center_"+axis]for axis in "xyz"],[config["size_"+axis]for axis in "xyz"])
start=time.monotonic()
dock.generate_cache_maps(spacing=0.5)
out=dock.run_docking(str(root/"examples/5s8i_ligand_prepared.sdf"),num_walker=16,out_dir=str(root/"mitsukeru-example-output"))
Path("mitsukeru-execution.json").write_text(json.dumps({"example":"5S8I official example","walkers":16,"grid_spacing_angstrom":0.5,"wall_seconds":time.monotonic()-start,"output":str(out),"include_affinity":False},indent=2))
print("PROTENIX_CPU_EXAMPLE_COMPLETED",out)
PY
"""
s.fs.upload_file(script.encode(),remote+"/run-protenix.sh")
r=s.process.exec("nohup bash "+remote+"/run-protenix.sh >"+remote+"/protenix.log 2>&1 < /dev/null & echo $!",timeout=15)
(research/"protenix-job.json").write_text(json.dumps({"pid":r.result.strip(),"remote":remote,"log":"protenix.log"}))
print("Started an isolated Protenix-Dock CPU environment and official example.")
