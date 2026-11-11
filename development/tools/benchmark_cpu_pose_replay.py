"""Retrospective CPU pose-ranker diagnostic on an already opened replay."""
from pathlib import Path
import hashlib
import json
import math
import time

import numpy as np
from scipy.optimize import minimize
from scipy.spatial import cKDTree
from rdkit import Chem

STAGE = Path(__file__).resolve().parents[1]
SOURCE = STAGE.parent / "build/outputs/phase5-blind-scale"
OUT = STAGE.parent / "research/oncology-benchmark-2026-11-09/pose-ranking/replay-development"
FEATURES = ("vina_preference", "local_contact_coverage", "polar_proximity",
            "carbon_sulfur_proximity", "clash_penalty", "directional_enclosure")
RADII = {"C":1.70, "N":1.55, "O":1.52, "S":1.80, "P":1.80,
         "F":1.47, "Cl":1.75, "Br":1.85, "I":1.98}
ALPHA = .2

def read_json(path):
    return json.loads(path.read_text(encoding="utf8"))

def write_json(path, payload):
    path.write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n", encoding="utf8")

def receptor(path):
    xyz, elements = [], []
    for line in path.read_text(encoding="ascii").splitlines():
        if line.startswith("ENDMDL"):
            break
        if line.startswith("ATOM  ") and line[16] in " A":
            element = line[76:78].strip().title()
            if element in {"H","D"}:
                continue
            xyz.append([float(line[i:i+8]) for i in (30,38,46)])
            elements.append(element)
    return cKDTree(np.asarray(xyz)), np.asarray(elements)

def geometry(molecule, tree, elements):
    points = molecule.GetConformer().GetPositions()
    result = np.zeros(5)
    for atom, point, nearby in zip(molecule.GetAtoms(), points, tree.query_ball_point(points, 5.0)):
        if not nearby:
            continue
        symbol = atom.GetSymbol()
        local = elements[nearby]
        vectors = tree.data[nearby] - point
        distances = np.linalg.norm(vectors, axis=1)
        shell = (distances >= 2.6) & (distances <= 4.3)
        result[0] += shell.any()
        result[1] += symbol in {"N","O"} and np.any((distances >= 2.65) & (distances <= 3.5) & np.isin(local,["N","O"]))
        result[2] += symbol in {"C","S"} and np.any((distances >= 3.3) & (distances <= 4.5) & np.isin(local,["C","S"]))
        floor = .75 * (RADII.get(symbol,1.7) + np.array([RADII.get(e,1.7) for e in local]))
        result[3] -= np.maximum(floor-distances, 0).max()
        if shell.sum() >= 2:
            unit = vectors[shell] / distances[shell,None]
            result[4] += 1-np.linalg.norm(unit.mean(axis=0))
    return result / len(points)

def load_case(split, row):
    case_id = row["case"]
    tree,elements = receptor(SOURCE/split/case_id/"protein-docking.pdb")
    records, features = [], []
    for site, source in row["sources"].items():
        sdf = SOURCE / source["path"]
        if hashlib.sha256(sdf.read_bytes()).hexdigest() != source["sha256"]:
            raise ValueError(f"Pose digest mismatch for {case_id} site {site}")
        native = sdf.parent/"report.json" if int(site) > 1 else sdf.parent/"vina/report.json"
        scores = read_json(native)["arms"][0]["scores_in_backend_order"]
        molecules = list(Chem.SDMolSupplier(str(sdf),removeHs=True))
        if len(scores) != len(molecules) or any(m is None for m in molecules):
            raise ValueError(f"Pose count mismatch for {case_id} site {site}")
        valid = set(row["valid_ranks"][site])
        for rank, (molecule, energy) in enumerate(zip(molecules,scores),1):
            features.append([-energy,*geometry(molecule,tree,elements)])
            records.append({"site":int(site),"rank":rank,"valid":rank in valid})
    matrix = np.asarray(features)
    if not np.isfinite(matrix).all():
        raise ValueError(f"Nonfinite features for {case_id}")
    scale = matrix.std(axis=0)
    scale[scale<1e-7] = 1
    return {"id":case_id,"poses":records,"x":(matrix-matrix.mean(axis=0))/scale,
            "y":np.array([item["valid"] for item in records],dtype=bool)}

def fit(cases):
    differences = [(c["x"][c["y"],None,:] - c["x"][None,~c["y"],:]).reshape(-1,len(FEATURES))
                   for c in cases if c["y"].any() and not c["y"].all()]
    if not differences:
        return None, 0
    def objective(weights):
        loss = .5*ALPHA*float(weights@weights)
        gradient = ALPHA*weights.copy()
        for delta in differences:
            score = delta@weights
            loss += np.logaddexp(0,-score).mean()/len(differences)
            probability = 1/(1+np.exp(np.clip(score,-60,60)))
            gradient -= (delta*probability[:,None]).mean(axis=0)/len(differences)
        return loss,gradient
    result = minimize(objective,np.zeros(len(FEATURES)),jac=True,method="L-BFGS-B")
    if not result.success:
        raise ValueError(result.message)
    return result.x,len(differences)

def main():
    start=time.perf_counter()
    OUT.mkdir(parents=True,exist_ok=True)
    write_json(OUT/"protocol.json",{
        "classification":"Retrospective replay development. Original benchmark labels already opened.",
        "source":"Archived locked three-pocket Vina replay with fixed physical-validity labels.",
        "split":"Leave out each PDB accession for pairwise fitting and rank prediction. No new blind data opened.",
        "features":FEATURES,"pairwise_l2":ALPHA,"normalization":"Within-candidate-pool z-scores",
        "primary":"Valid <=2 A first pose over all planned cases",
        "comparators":["lowest native Vina score","pairwise fit"],
        "promotion":"None. Fresh target/scaffold holdout required, regardless of result."
    })
    source=read_json(SOURCE/"multisite-replay/results.json")
    cases,errors=[],[]
    for split in ("val","test"):
        for row in source[split]:
            try:
                cases.append(load_case(split,row))
            except (ValueError,OSError,KeyError) as error:
                errors.append({"id":row["case"],"error":str(error)})
    records=[]
    for case in cases:
        weights,n=fit([c for c in cases if c["id"].split("_")[0]!=case["id"].split("_")[0]])
        baseline=case["poses"][int(np.argmax(case["x"][:,0]))]
        first=case["poses"][int(np.argmax(case["x"]@weights))] if weights is not None else baseline
        records.append({"id":case["id"],"pool_size":len(case["poses"]),"valid_any":bool(case["y"].any()),
                        "baseline":baseline,"reranker":first,"eligible_training_groups":n})
    weights,n=fit(cases)
    report={"planned":sum(len(v) for v in source.values()),"scored":len(cases),"errors":errors,
            "baseline_top1":sum(r["baseline"]["valid"] for r in records),
            "reranker_top1":sum(r["reranker"]["valid"] for r in records),
            "valid_any":sum(r["valid_any"] for r in records),
            "total_poses":sum(r["pool_size"] for r in records),"wall_seconds":time.perf_counter()-start,
            "development_weights":dict(zip(FEATURES,weights.tolist())) if weights is not None else {},
            "eligible_fit_groups":n,"records":records}
    write_json(OUT/"results.json",report)
    print(json.dumps({k:v for k,v in report.items() if k!="records"}),flush=True)

if __name__ == "__main__":
    main()
