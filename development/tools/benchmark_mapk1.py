"""New assay-specific scaffold benchmark. No modification to the released model."""
from collections import defaultdict
from hashlib import sha256
from math import ceil
from pathlib import Path
import json
import tarfile
from time import perf_counter

import numpy as np
from rdkit import Chem, DataStructs, RDLogger
from rdkit.Chem import rdFingerprintGenerator
from rdkit.Chem.Scaffolds import MurckoScaffold
from scipy.sparse import csr_matrix
from scipy.stats import rankdata
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score

HERE = Path(__file__).resolve().parents[1]
ARCHIVE = HERE.parent / "build/outputs/build2-validation-acceleration/affinity/LIT-PCBA_AVE_unbiased.tar.gz"
OUT = HERE / "tests/results/mapk1-assay-benchmark.json"
VERSION = "mitsukeru-mapk1-scaffold-v1"
RDLogger.DisableLog("rdApp.*")

def part(scaffold):
    n = int(sha256((VERSION + ":" + scaffold).encode()).hexdigest()[:8], 16) % 100
    return "fit" if n < 60 else "dev" if n < 80 else "test"

def metrics(y, scores):
    order = np.argsort(-scores, kind="stable")
    n = max(1, ceil(len(y)*.01))
    hits = int(y[order[:n]].sum())
    return {"n":len(y), "actives":int(y.sum()), "average_precision":float(average_precision_score(y,scores)),
            "auroc":float(roc_auc_score(y,scores)), "top_1_percent":{"n":n,"actives":hits,"enrichment":hits/n/float(y.mean())}}

start = perf_counter()
rows = defaultdict(set)
invalid = 0
with tarfile.open(ARCHIVE, "r|gz") as tf:
    for item in tf:
        if not (item.isfile() and item.name.startswith("LIT-PCBA_AVE_unbiased/MAPK1/") and item.name.endswith(".smi")):
            continue
        label = int(Path(item.name).name.startswith("active_"))
        for line in tf.extractfile(item):
            fields = line.decode().split()
            if not fields:
                continue
            mol = Chem.MolFromSmiles(fields[0])
            if mol is None:
                invalid += 1
                continue
            fragments = Chem.GetMolFrags(mol, asMols=True)
            parent = max(fragments, key=lambda m: (m.GetNumHeavyAtoms(),Chem.MolToSmiles(m)))
            rows[Chem.MolToSmiles(parent)].add(label)

generator = rdFingerprintGenerator.GetMorganGenerator(radius=2,fpSize=2048)
splits = {name:[] for name in ("fit","dev","test")}
for smiles, labels in sorted(rows.items()):
    if len(labels)!=1:
        continue
    mol = Chem.MolFromSmiles(smiles)
    scaffold = MurckoScaffold.MurckoScaffoldSmiles(mol=mol) or "acyclic"
    splits[part(scaffold)].append((scaffold,generator.GetFingerprint(mol),next(iter(labels))))
counts = {name:{"n":len(group),"active":sum(row[2] for row in group),"scaffolds":len({r[0] for r in group})} for name,group in splits.items()}
assert all(v["active"]>5 and v["n"]>v["active"] for v in counts.values()), counts
for a,b in (("fit","dev"),("fit","test"),("dev","test")):
    assert not {r[0] for r in splits[a]} & {r[0] for r in splits[b]}
def matrix(group):
    indices, pointers = [], [0]
    for _, fp, _ in group:
        indices.extend(fp.GetOnBits())
        pointers.append(len(indices))
    return csr_matrix((np.ones(len(indices),dtype=np.float32),indices,pointers),shape=(len(group),2048))
training = splits["fit"]
positives = [fp for _,fp,y in training if y]
model = LogisticRegression(class_weight="balanced",C=1,solver="liblinear",random_state=42,max_iter=400)
train = perf_counter()
model.fit(matrix(training),[r[2] for r in training])
fit_seconds = perf_counter()-train
model_dir = Path("E:/Codex-Projects/Mitsureku v2/research/docking-methods-2026-11-09/MAPK1-model")
model_dir.mkdir(exist_ok=True)
np.savez_compressed(model_dir/"fingerprint-logistic.npz",coef=model.coef_,intercept=model.intercept_,classes=model.classes_)
(model_dir/"model.json").write_text(json.dumps({
    "endpoint":"LIT-PCBA MAPK1 functional inhibition AID 995",
    "fingerprint":{"radius":2,"bits":2048},"model":"class-balanced logistic regression C=1",
    "fit_molecules":len(training),"protocol":VERSION,"random_state":42,
    "scope":"Research model. Operating threshold, probability calibration and transfer remain unqualified."
},indent=2),encoding="utf8")
if "--fit-only" in __import__("sys").argv:
    print("Saved the same deterministic fitting recipe and learned weights. Existing held-out results retained.")
    raise SystemExit(0)

def score(group):
    ml = model.decision_function(matrix(group))
    nearest = np.asarray([max(DataStructs.BulkTanimotoSimilarity(fp,positives)) for _,fp,_ in group])
    fusion = 1/(20+rankdata(-ml))+1/(20+rankdata(-nearest))
    return {"fingerprint_logistic":ml,"nearest_active":nearest,"rank_fusion":fusion}
dev = score(splits["dev"])
dev_report = {k:metrics(np.asarray([r[2] for r in splits["dev"]]),v) for k,v in dev.items()}
chosen = max(("fingerprint_logistic","rank_fusion"),key=lambda k:dev_report[k]["average_precision"])
frozen = {"scope":"MAPK1 functional inhibition, LIT-PCBA PubChem AID 995",
          "protocol":VERSION,"selection":"development AP only","selected":chosen,"fit_dev_test":counts,
          "rule":"Bemis–Murcko scaffold 60/20/20; all acyclic molecules grouped; fingerprint logistic and fixed rank fusion; nearest-active baseline"}
(OUT.parent/"mapk1-selection.json").write_text(json.dumps(frozen,indent=2),encoding="utf8")
predict = perf_counter()
test_scores = score(splits["test"])
predict_seconds = perf_counter()-predict
y = np.asarray([r[2] for r in splits["test"]])
test_report = {k:metrics(y,v) for k,v in test_scores.items()}
result = dict(frozen,invalid=invalid,conflicting=sum(len(v)>1 for v in rows.values()),development=dev_report,
              test=test_report,fit_seconds=fit_seconds,test_scoring_seconds=predict_seconds,total_seconds=perf_counter()-start,
              limits="Retrospective public assay with held-out scaffolds. Ranking is conditional on this endpoint. No affinity estimate or production promotion.")
OUT.write_text(json.dumps(result,indent=2)+"\n",encoding="utf8")
print(json.dumps(result))
