"""Development experiment on alternate EGFR receptor conformations."""
import hashlib,json,os,subprocess,sys,time
from pathlib import Path
import numpy as np
from rdkit import Chem
from rdkit.Chem import AllChem,rdMolAlign
stage=Path(__file__).resolve().parents[1];build=stage.parent/"build"
out=stage/"tests/results/egfr-transfer/alternate-conformations"
out.mkdir(exist_ok=True)
sys.path[:0]=[str(build),str(build/"scripts")]
from align_crossdock_receptor import align
from template_docking import run
from dock_pocket import pocket_box
source=stage/"tests/results/egfr-transfer"
library=json.loads((stage/"app/web/reference-ligands.js").read_text().split("=",1)[1].strip().rstrip(";"))
cases=[("TAK-285","3POZ","03P","1XKK","FMM"),("Lapatinib","1XKK","FMM","3POZ","03P")]
protocol={"stage":"Development after opening the first two transfer outcomes","change":"Use a different independently deposited same-WT-target receptor and its different ligand as the scaffold prior","cases":cases,"limits":"No independent test remains after tuning to these outcomes. No automatic production promotion."}
(out/"protocol.json").write_text(json.dumps(protocol,indent=2))
reports=[]
def load_ligand(pdb,ccd):
    lines=(source/(pdb+".pdb")).read_text(encoding="ascii").splitlines()
    atoms=[line for line in lines if line.startswith("HETATM")and line[17:20]==ccd]
    instance=atoms[0][21:27];atoms=[line for line in atoms if line[21:27]==instance]
    actual=Chem.MolFromPDBBlock("\n".join([*atoms,"END",""]),removeHs=True)
    ideal=Chem.MolFromMolFile(str(source/(ccd+"-ideal.sdf")),removeHs=True)
    return AllChem.AssignBondOrdersFromTemplate(ideal,actual)
for name,query_pdb,query_ccd,receptor_pdb,prior_ccd in cases:
    w=out/(name+"-"+receptor_pdb);w.mkdir(exist_ok=True)
    report={"name":name,"query_deposition":query_pdb,"receptor":receptor_pdb,"prior":prior_ccd}
    start=time.monotonic()
    try:
        prior=load_ligand(receptor_pdb,prior_ccd)
        prior_path=w/"prior.sdf"
        with Chem.SDWriter(str(prior_path))as writer:writer.write(prior)
        box=w/"prior-box.pqr"
        box.write_text("".join("ATOM   %4d  C   BOX A   1    %.3f %.3f %.3f 0.0 2.0\n"%(i+1,*xyz)for i,xyz in enumerate(prior.GetConformer().GetPositions())),encoding="ascii")
        protein=w/"protein.pdb"
        lines=(source/(receptor_pdb+".pdb")).read_text(encoding="ascii").splitlines()
        protein.write_text("\n".join(line for line in lines if line.startswith("ATOM  ")and line[21]=="A"and line[16]in" A"and line[76:78].strip()not in("H","D"))+"\nEND\n",encoding="ascii")
        with (w/"preparation.txt").open("w") as log:
            subprocess.run([sys.executable,"-m","meeko.cli.mk_prepare_receptor","--read_pdb",str(protein),"-o",str(w/"receptor"),"-p","-a","--default_altloc","A"],stdout=log,stderr=subprocess.STDOUT,check=True)
        predicted=w/"predictions";predicted.mkdir(exist_ok=True)
        smiles=next(row["smiles"]for row in library if row["name"]==name)
        run(w/"receptor.pdbqt",protein,box,smiles,prior_path,predicted)
        transform=w/"query-alignment.json"
        align(source/(query_pdb+".pdb"),source/(receptor_pdb+".pdb"),box,w/"query-protein-aligned.pdb",transform)
        alignment=json.loads(transform.read_text())
        actual=load_ligand(query_pdb,query_ccd);conf=actual.GetConformer()
        for i,xyz in enumerate(conf.GetPositions()@np.array(alignment["rotation"])+np.array(alignment["translation"])):conf.SetAtomPosition(i,xyz)
        rmsds=[rdMolAlign.CalcRMS(m,actual)for m in Chem.SDMolSupplier(str(predicted/"ranked-poses.sdf"),removeHs=True)]
        report.update(status="complete",n=len(rmsds),top_rmsd=rmsds[0],best_rmsd=min(rmsds),alignment_ca_rmsd=alignment["local_ca_rmsd_angstrom"])
    except Exception as error:
        report.update(status="unavailable",reason=str(error))
    report["wall_seconds"]=time.monotonic()-start
    reports.append(report)
    (out/"results.json").write_text(json.dumps(reports,indent=2))
    print(json.dumps(report),flush=True)
