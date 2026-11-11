"""Score frozen EGFR transfer experiments after predictions are recorded."""
from pathlib import Path
import json,sys,urllib.request
import numpy as np
from rdkit import Chem
from rdkit.Chem import AllChem,rdMolAlign
stage=Path(__file__).resolve().parents[1];build=stage.parent/"build"
sys.path[:0]=[str(build),str(build/"scripts"),str(stage.parent/"research/docking-methods-2026-11-09/physics-lib")]
from align_crossdock_receptor import align
from posebusters import PoseBusters
out=stage/"tests/results/egfr-transfer"
reference=build/"data/targets/EGFR/rcsb/2ITY/2ITY.pdb"
pocket=build/"data/terrain/EGFR/2ITY/input_out/pockets/pocket1_vert.pqr"
receptor=build/"data/docking/2ITY/interactions.pdb"

def crystal_pose(name,pdb,ccd):
    source=out/(pdb+".pdb")
    manifest=out/(pdb+"-alignment.json")
    if not manifest.exists():align(source,reference,pocket,out/(pdb+"-aligned-protein.pdb"),manifest)
    transform=json.loads(manifest.read_text())
    ideal=out/(ccd+"-ideal.sdf")
    if not ideal.exists():ideal.write_bytes(urllib.request.urlopen("https://files.rcsb.org/ligands/download/"+ccd+"_ideal.sdf",timeout=40).read())
    lines=[line for line in source.read_text(encoding="ascii").splitlines()if line.startswith("HETATM")and line[17:20]==ccd]
    assert lines,(pdb,ccd)
    instance=lines[0][21:27];lines=[line for line in lines if line[21:27]==instance]
    actual=Chem.MolFromPDBBlock("\n".join([*lines,"END",""]),removeHs=True)
    template=Chem.MolFromMolFile(str(ideal),removeHs=True)
    assert actual is not None and template is not None
    actual=AllChem.AssignBondOrdersFromTemplate(template,actual)
    conf=actual.GetConformer()
    for index,xyz in enumerate(conf.GetPositions()@np.array(transform["rotation"])+np.array(transform["translation"])):conf.SetAtomPosition(index,xyz)
    ref=out/(name+"-reference.sdf")
    with Chem.SDWriter(str(ref)) as writer:writer.write(actual)
    return actual,ref,transform

reports=[]
cases=[("Lapatinib","1XKK","FMM"),("TAK-285","3POZ","03P")]
for name,pdb,ccd in cases:
    actual,ref,transform=crystal_pose(name,pdb,ccd)
    for method in ["search","template"]:
        path=out/(name+"-"+method+".sdf")
        if not path.is_file():
            reports.append({"name":name,"method":method,"status":"failed","success":False})
            continue
        poses=list(Chem.SDMolSupplier(str(path),removeHs=True))
        rmsds=[]
        for pose in poses:
            assert pose is not None and Chem.MolToInchiKey(pose)==Chem.MolToInchiKey(actual)
            rmsds.append(rdMolAlign.CalcRMS(pose,actual))
        checks=PoseBusters("dock").bust(path,ref,receptor,full_report=False)
        checks.to_csv(out/(name+"-"+method+"-physical.csv"))
        columns=[column for column in checks if checks[column].dtype==bool]
        assert len(columns)>=10,columns
        physical=checks[columns].all(axis=1).to_numpy()
        assert len(physical)==len(poses)
        success=[rmsd<=2 and bool(ok)for rmsd,ok in zip(rmsds,physical)]
        report={"name":name,"pdb":pdb,"method":method,"n":len(poses),
            "alignment_ca_rmsd":transform["local_ca_rmsd_angstrom"],"top_rmsd":rmsds[0],
            "best_rmsd":min(rmsds),"top_physical":bool(physical[0]),
            "top_failed_checks":[column for column in columns if not checks.iloc[0][column]],
            "valid_first_pose":success[0],"any_valid_pose":any(success),
            "valid_ranks":[i for i,ok in enumerate(success,1)if ok]}
        reports.append(report)
        print(json.dumps(report),flush=True)
        (out/"evaluation.json").write_text(json.dumps(reports,indent=2),encoding="utf8")

# Apply the same physical checks to the earlier development diagnostic.
source=stage/"tests/results"
for method,filename in [("search","erlotinib-2ity-poses.sdf"),("template","erlotinib-2ity-template-poses.sdf")]:
    checks=PoseBusters("dock").bust(source/filename,mol_cond=receptor,full_report=False)
    checks.to_csv(out/("Erlotinib-"+method+"-physical.csv"))
    columns=[column for column in checks if checks[column].dtype==bool]
    report={"name":"Erlotinib","scope":"development diagnostic","method":method,
        "top_physical":bool(checks[columns].iloc[0].all()),
        "top_failed_checks":[column for column in columns if not checks.iloc[0][column]]}
    print(json.dumps(report),flush=True)
    reports.append(report)
(out/"evaluation.json").write_text(json.dumps(reports,indent=2),encoding="utf8")
