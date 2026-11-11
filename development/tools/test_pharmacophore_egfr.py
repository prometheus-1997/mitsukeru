"""Development-only CPU atom-property overlay proposals after strict-MCS admission."""
from pathlib import Path
import json,sys,time
import numpy as np
from rdkit import Chem
from rdkit.Chem import AllChem,rdMolAlign,rdMolDescriptors
from meeko import MoleculePreparation,PDBQTWriterLegacy,PDBQTMolecule,RDKitMolCreate
stage=Path(__file__).resolve().parents[1];build=stage.parent/"build"
sys.path[:0]=[str(build),str(build/"scripts")]
from refine_docking_poses import refine
from align_crossdock_receptor import align
source=stage/"tests/results/egfr-transfer"
root=source/"pharmacophore-development";root.mkdir(exist_ok=True)
(root/"protocol.json").write_text(json.dumps({
 "stage":"Development after inspecting two transfer outcomes",
 "proposal":"ETKDGv3 conformers, full MMFF relaxation, MMFF atom-property O3A overlay to a different deposited ligand, local Vina refinement",
 "reference_source":"Open3DALIGN 2011, DOI 10.1007/s10822-011-9462-9; RDKit O3A implementation",
 "rule":"Native refined energy order. No label-fit reranker or pose-coordinate feedback.",
 "limits":"Molecular alignment supplies proposals; receptor and pose validity need independent checks. This is not a new blinded test."
},indent=2))
library=json.loads((stage/"app/web/reference-ligands.js").read_text().split("=",1)[1].strip().rstrip(";"))
reports=[]
for name,qp,rc,priorcc in [("TAK-285","3POZ","1XKK","FMM"),("Lapatinib","1XKK","3POZ","03P")]:
 start=time.monotonic();report={"name":name,"receptor":rc,"method":"atom-property-overlay"}
 w=root/(name+"-"+rc);w.mkdir(exist_ok=True)
 try:
  prepared=source/"alternate-conformations"/(name+"-"+rc)
  prior=Chem.AddHs(Chem.SDMolSupplier(str(prepared/"prior.sdf"),removeHs=True)[0],addCoords=True)
  smiles=next(row["smiles"]for row in library if row["name"]==name)
  query=Chem.MolFromSmiles(smiles)
  if Chem.MolToSmiles(Chem.RemoveHs(prior))==Chem.MolToSmiles(query):raise ValueError("Same-compound template is excluded")
  refprops=AllChem.MMFFGetMoleculeProperties(prior);preparer=MoleculePreparation()
  seedfile=w/"seeds.pdbqt";count=0
  with seedfile.open("w")as file:
   for seed in range(1501,1501+8+2*rdMolDescriptors.CalcNumRotatableBonds(query)):
    mol=Chem.AddHs(query);params=AllChem.ETKDGv3();params.randomSeed=seed
    if AllChem.EmbedMolecule(mol,params)!=0:continue
    if AllChem.MMFFOptimizeMolecule(mol,maxIters=1000)!=0:continue
    props=AllChem.MMFFGetMoleculeProperties(mol)
    rdMolAlign.GetO3A(mol,prior,props,refprops).Align()
    [setup]=preparer.prepare(mol)
    text,ok,error=PDBQTWriterLegacy.write_string(setup)
    if not ok:continue
    count+=1;file.write("MODEL "+str(count)+"\n"+text.rstrip()+"\nENDMDL\n")
  if not count:raise ValueError("No overlay conformers converged")
  refined=w/"refined"
  refine(prepared/"receptor.pdbqt",prepared/"prior-box.pqr",seedfile,refined,skip_outside=True)
  models=PDBQTMolecule.from_file(str(refined/"ranked.pdbqt"),skip_typing=True)
  sdf,failures=RDKitMolCreate.write_sd_string(models)
  if failures:raise ValueError("Molecule reconstruction failed")
  predicted=w/"predictions.sdf";predicted.write_text(sdf)
  transform=w/"alignment.json"
  align(source/(qp+".pdb"),source/(rc+".pdb"),prepared/"prior-box.pqr",w/"query-aligned.pdb",transform)
  metadata=json.loads(transform.read_text())
  actual=Chem.SDMolSupplier(str(source/(name+"-reference.sdf")),removeHs=True)[0]
  # The stored follow-up reference is in 2ITY frame. Reconstruct the query's original frame before applying the new transform.
  old=json.loads((source/(qp+"-alignment.json")).read_text())
  xyz=(actual.GetConformer().GetPositions()-np.array(old["translation"]))@np.array(old["rotation"]).T
  xyz=xyz@np.array(metadata["rotation"])+np.array(metadata["translation"])
  for i,point in enumerate(xyz):actual.GetConformer().SetAtomPosition(i,point)
  poses=list(Chem.SDMolSupplier(str(predicted),removeHs=True))
  rmsd=[rdMolAlign.CalcRMS(mol,actual)for mol in poses]
  report.update(status="complete",converged_seeds=count,poses=len(poses),top_rmsd=rmsd[0],best_rmsd=min(rmsd))
 except Exception as error:report.update(status="unavailable",reason=str(error))
 report["seconds"]=time.monotonic()-start;reports.append(report)
 (root/"results.json").write_text(json.dumps(reports,indent=2))
 print(json.dumps(report),flush=True)
