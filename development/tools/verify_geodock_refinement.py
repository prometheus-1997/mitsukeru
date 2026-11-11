from pathlib import Path
import os,sys,time,json,shutil
stage=Path(__file__).resolve().parents[1]
research=stage.parent/"research/docking-methods-2026-11-09/GeoDock"
sys.path[:0]=[str(research/"refinement-lib"),str(research/"source"),str(stage.parent/"build")]
from mitsukeru.resources import resource_plan
threads=resource_plan()["threads"]
os.environ["OPENMM_CPU_THREADS"]=str(threads)
import openmm
import importlib.metadata
# OpenMM 8.2 validates force dimensions. Preserve 2.39 kcal/mol as
# 2.39 kcal/(mol nm) to retain the legacy numeric convergence threshold.
source=research/"source/geodock/refine/openmm_ref.py"
upstream=source.read_text(encoding="utf8")
assert upstream.count("tolerance = tolerance * ENERGY")==1
adapted=upstream.replace("tolerance = tolerance * ENERGY","tolerance = tolerance * ENERGY / openmm.unit.nanometer")
namespace={}
exec(compile(adapted,str(source),"exec"),namespace)
refine=namespace["refine"]
out=research/"execution"
candidate=out/"mitsukeru-PD1-PDL1-OpenMM.pdb"
shutil.copy2(out/"mitsukeru-PD1-PDL1.pdb",candidate)
start=time.monotonic()
refine(str(candidate),use_gpu=False)
result={"method":"Upstream GeoDock restrained CPU OpenMM refinement","seconds":time.monotonic()-start,"threads":threads,"tolerance_kj_per_mol_nm":2.39*4.184,"compatibility_adjustment":"Explicit force units on the original numeric tolerance","openmm":openmm.__version__,"pdbfixer":importlib.metadata.version("pdbfixer"),"coordinate_file":candidate.name}
(out/"openmm-refinement.json").write_text(json.dumps(result,indent=2))
print(json.dumps(result),flush=True)
