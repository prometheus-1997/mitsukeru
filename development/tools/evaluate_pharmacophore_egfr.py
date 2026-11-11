from pathlib import Path
import json,sys
import numpy as np
from rdkit import Chem
from rdkit.Chem import rdMolAlign
stage=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(stage.parent/"research/docking-methods-2026-11-09/physics-lib"))
from posebusters import PoseBusters
source=stage/"tests/results/egfr-transfer";root=source/"pharmacophore-development"
results=[]
for name,qp,rc in [("TAK-285","3POZ","1XKK"),("Lapatinib","1XKK","3POZ")]:
 w=root/(name+"-"+rc)
 old=json.loads((source/(qp+"-alignment.json")).read_text(encoding="utf8"))
 new=json.loads((w/"alignment.json").read_text(encoding="utf8"))
 actual=Chem.SDMolSupplier(str(source/(name+"-reference.sdf")),removeHs=True)[0]
 xyz=(actual.GetConformer().GetPositions()-np.array(old["translation"]))@np.array(old["rotation"]).T
 xyz=xyz@np.array(new["rotation"])+np.array(new["translation"])
 for i,point in enumerate(xyz):actual.GetConformer().SetAtomPosition(i,point)
 ref=w/"reference.sdf"
 with Chem.SDWriter(str(ref))as writer:writer.write(actual)
 receptor=source/"alternate-conformations"/(name+"-"+rc)/"protein.pdb"
 poses=list(Chem.SDMolSupplier(str(w/"predictions.sdf"),removeHs=True))
 checks=PoseBusters("dock").bust(w/"predictions.sdf",ref,receptor,full_report=False)
 checks.to_csv(w/"physical-checks.csv")
 columns=[column for column in checks if checks[column].dtype==bool]
 assert len(columns)>=10 and len(checks)==len(poses)
 records=[]
 for rank,pose in enumerate(poses,1):
  rmsd=rdMolAlign.CalcRMS(pose,actual)
  row=checks.iloc[rank-1]
  records.append({"rank":rank,"rmsd":rmsd,"physical":bool(row[columns].all()),"failed_checks":[column for column in columns if not row[column]]})
 passing=[row for row in records if row["physical"]]
 result={"name":name,"records":records,"first_physical_pose":passing[0]if passing else None,
  "near_native_physical_ranks":[row["rank"]for row in records if row["physical"]and row["rmsd"]<=2],
  "selection_rule":"Physical pass then existing native energy order. Development ablation; no held-out qualification."}
 results.append(result)
 print(json.dumps({key:value for key,value in result.items()if key!="records"}),flush=True)
(root/"physical-evaluation.json").write_text(json.dumps(results,indent=2),encoding="utf8")
