from pathlib import Path
import json,sys,subprocess,time,os
from rdkit import Chem
from rdkit.Chem import AllChem,rdMolAlign
from meeko import MoleculePreparation,PDBQTWriterLegacy,PDBQTMolecule,RDKitMolCreate
stage=Path.cwd()
build=stage.parent/"build"
sys.path[:0]=[str(build),str(build/"scripts")]
from dock_pocket import native_backend,resource_plan,validate_pdbqt
research=stage.parent/"research/docking-methods-2026-11-09"
source=research/"Protenix-Dock/execution"
out=source/"mitsukeru-structural-control"
out.mkdir(exist_ok=True)
started=time.monotonic()
native=Chem.SDMolSupplier(str(source/"5s8i_ligand_prepared.sdf"),removeHs=True)[0]
smiles=Chem.MolToSmiles(native)
molecule=Chem.AddHs(Chem.MolFromSmiles(smiles))
parameters=AllChem.ETKDGv3()
parameters.randomSeed=179
assert AllChem.EmbedMolecule(molecule,parameters)==0
assert AllChem.MMFFOptimizeMolecule(molecule,maxIters=1000)==0
[setup]=MoleculePreparation().prepare(molecule)
pdbqt,ok,error=PDBQTWriterLegacy.write_string(setup)
assert ok,error
ligand=out/"ligand.pdbqt"
ligand.write_text(pdbqt,encoding="ascii")
with (out/"receptor-preparation.txt").open("w") as log:
 subprocess.run([sys.executable,"-m","meeko.cli.mk_prepare_receptor","--read_pdb",str(source/"5s8i_protein_prepared.pdb"),"-o",str(out/"receptor"),"-p","-a"],stdout=log,stderr=subprocess.STDOUT,check=True)
receptor=out/"receptor.pdbqt"
validate_pdbqt(receptor)
validate_pdbqt(ligand)
config={}
for line in (research/"Protenix-Dock/source/examples/5s8i_pocket.config").read_text().splitlines():
 key,value=line.split("=")
 config[key.strip()]=float(value)
box=[value for axis in "xyz" for value in ("--center_"+axis,str(config["center_"+axis]),"--size_"+axis,str(config["size_"+axis]))]
threads=resource_plan()["threads"]
protocol={"source":"5S8I", "same_ligand_source_receptor_search_box_as_protenix":True,"input_preparation":"Meeko and independent ETKDGv3/MMFF conformer; rigid receptor","methods":{"vina":179,"vinardo":352},"search_exhaustiveness":8,"requested_modes_per_method":20,"threads":threads,"scope":"One supplied known-pocket redocking control. Windows laptop vs Daytona; different preparation and search budgets. Native rank preserved per method."}
(out/"protocol.json").write_text(json.dumps(protocol,indent=2))
reports=[]
for model,seed in protocol["methods"].items():
 began=time.monotonic()
 predicted=out/(model+".pdbqt")
 command=[str(native_backend()),"--receptor",str(receptor),"--ligand",str(ligand),"--scoring",model,"--cpu",str(threads),"--seed",str(seed),"--exhaustiveness","8","--num_modes","20","--energy_range","5","--out",str(predicted),*box]
 with (out/(model+".txt")).open("w") as log:
  subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,check=True,env=os.environ | {"TEMP":str(out),"TMP":str(out)})
 sdf,failures=RDKitMolCreate.write_sd_string(PDBQTMolecule.from_file(str(predicted),skip_typing=True))
 assert not failures,failures
 pose_file=out/(model+".sdf")
 pose_file.write_text(sdf)
 poses=list(Chem.SDMolSupplier(str(pose_file),removeHs=True))
 rmsd=[rdMolAlign.CalcRMS(pose,native) for pose in poses]
 report={"method":model,"poses":len(poses),"top_rmsd":rmsd[0],"best_rmsd":min(rmsd),"seconds":time.monotonic()-began,"rmsd_by_rank":rmsd}
 reports.append(report)
 print(json.dumps(report),flush=True)
result={**protocol,"ligand_smiles":smiles,"box":config,"arms":reports,"wall_seconds":time.monotonic()-started}
(out/"evaluation.json").write_text(json.dumps(result,indent=2))
