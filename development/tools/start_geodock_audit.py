import json,sys
from pathlib import Path
stage=Path(__file__).resolve().parents[1];research=stage.parent/"research/docking-methods-2026-11-09"
sys.path.insert(0,str(research/"operator-lib"))
from daytona import Daytona,DaytonaConfig
key=json.loads((stage/"private/daytona/service-key.json").read_text())["value"]
s=Daytona(DaytonaConfig(api_key=key,target="us",otel_enabled=False)).get("mitsukeru-v2-engine")
remote="/opt/mitsukeru/research/docking-audit-2026-11-09"
s.fs.upload_file(str(research/"GeoDock/source.zip"),remote+"/GeoDock.zip")
s.fs.upload_file(str(research/"GeoDock/4ZQK.pdb"),remote+"/4ZQK.pdb")
code=r"""import json,os,sys,time,hashlib
from pathlib import Path
import numpy as np
import torch,esm
from Bio.PDB import PDBParser
from Bio.SeqUtils import seq1
root=Path("/opt/mitsukeru/research/docking-audit-2026-11-09")
sys.path.insert(0,str(root/"GeoDock"))
from geodock.model.GeoDock import GeoDock
from geodock.utils.embed import embed
from geodock.utils.docking import dock
os.chdir(root/"GeoDock")
start=time.monotonic()
quota=Path("/sys/fs/cgroup/cpu.max").read_text().split()
threads=min(len(os.sched_getaffinity(0)),max(1,int(quota[0])//int(quota[1])))if quota[0]!="max"else len(os.sched_getaffinity(0))
torch.set_num_threads(threads)
chains={}
model=PDBParser(QUIET=True).get_structure("4ZQK",root/"4ZQK.pdb")[0]
for chain in model:
    residues=[r for r in chain if r.id[0]==" "and all(a in r for a in ("N","CA","C"))]
    if len(residues)<50:continue
    sequence="".join(seq1(r.resname,custom_map={"MSE":"M"})for r in residues)
    coords=np.array([[r[a].coord for a in ("N","CA","C")]for r in residues],dtype=np.float32)
    chains[chain.id]=(sequence,torch.from_numpy(coords))
assert "A"in chains and "B"in chains
print("INPUT",[(key,len(value[0]))for key,value in chains.items()],flush=True)
esm_model,alphabet=esm.pretrained.esm2_t33_650M_UR50D()
esm_model.eval()
checkpoint=torch.load("geodock/weights/dips_0.3.ckpt",map_location="cpu",weights_only=False)
network=GeoDock(**checkpoint["hyper_parameters"])
network.load_state_dict(checkpoint["state_dict"],strict=True)
network.eval()
embedding_start=time.monotonic()
with torch.inference_mode():
    sequence1,coords1=chains["A"];sequence2,coords2=chains["B"]
    inputs=embed(sequence1,sequence2,coords1,coords2,esm_model,alphabet.get_batch_converter(),"cpu")
    embedding_seconds=time.monotonic()-embedding_start
    dock("mitsukeru-PD1-PDL1",sequence1,sequence2,inputs,network,do_refine=False)
report={"source":"4ZQK chains A and B, PD-1/PD-L1","input_residues":[len(sequence1),len(sequence2)],
    "device":"cpu","threads":threads,"parameters":sum(p.numel()for p in network.parameters()),"embedding_seconds":embedding_seconds,
    "total_seconds":time.monotonic()-start,"checkpoint_sha256":hashlib.sha256(Path("geodock/weights/dips_0.3.ckpt").read_bytes()).hexdigest(),
    "refinement":False,"scope":"Official GeoDock architecture and released weights; complete-backbone source residues. PPI software execution, training overlap not excluded."}
Path("mitsukeru-execution.json").write_text(json.dumps(report,indent=2))
print("GEODOCK_CPU_COMPLETED",json.dumps(report),flush=True)
"""
s.fs.upload_file(code.encode(),remote+"/run-geodock.py")
script=r"""set -eu
cd /opt/mitsukeru/research/docking-audit-2026-11-09
/opt/mitsukeru/runtime/python/bin/python -m venv geodock-env
geodock-env/bin/pip install --disable-pip-version-check --index-url https://download.pytorch.org/whl/cpu torch==2.5.1
geodock-env/bin/pip install --disable-pip-version-check fair-esm==2.0.0 pytorch-lightning==1.9.5 torchmetrics==0.11.4 einops==0.6.1 biopython==1.81 scipy==1.11.4 numpy==1.26.4
geodock-env/bin/python - <<'PY'
from pathlib import Path
import zipfile
with zipfile.ZipFile("GeoDock.zip")as z:
 for info in z.infolist():
  parts=Path(info.filename).parts[1:]
  if not parts:continue
  p=Path("GeoDock").joinpath(*parts)
  if info.is_dir():p.mkdir(parents=True,exist_ok=True)
  else:p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(z.read(info))
p=Path("GeoDock/geodock/utils/embed.py")
p.write_text(p.read_text().replace("from esm.inverse_folding.util import load_coords",""))
PY
export TORCH_HOME="$PWD/geodock-model-cache"
geodock-env/bin/python -u run-geodock.py
"""
s.fs.upload_file(script.encode(),remote+"/run-geodock.sh")
r=s.process.exec("nohup bash "+remote+"/run-geodock.sh >"+remote+"/geodock.log 2>&1 < /dev/null & echo $!",timeout=15)
(research/"geodock-job.json").write_text(json.dumps({"pid":r.result.strip(),"remote":remote,"log":"geodock.log"}))
print("Started exact released-weight GeoDock CPU execution on the PD-1/PD-L1 source.")
