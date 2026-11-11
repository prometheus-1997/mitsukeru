"""Compare fixed ranking rules on previously scored archives. No production promotion."""
from collections import defaultdict
from hashlib import sha256
import json
from math import ceil, sqrt
from pathlib import Path
import tarfile

from rdkit import Chem, DataStructs, RDLogger
from rdkit.Chem import rdFingerprintGenerator
from sklearn.metrics import average_precision_score, balanced_accuracy_score

ROOT = Path(__file__).resolve().parents[2] / "build/outputs"
OUT = Path(__file__).resolve().parents[1] / "tests/results/refinement-benchmark.json"
RR_K = 20

def read(relative):
    return json.loads((ROOT / relative).read_text(encoding="utf8"))

def rank(values, reverse=False):
    return {index: position for position, index in enumerate(sorted(range(len(values)),
            key=lambda i: (-values[i] if reverse else values[i], i)), 1)}

def fusion(a, b, reverse=False):
    ra, rb = rank(a, reverse), rank(b, reverse)
    return [1 / (RR_K + ra[i]) + 1 / (RR_K + rb[i]) for i in range(len(a))]

def docking():
    base = "phase5-blind-scale"
    rows = read(base + "/vinardo-rescore/locked-scores.json")
    gold = {r["case"]: r for r in read(base + "/multisite-replay/results.json")["test"]}
    report = []
    for row in rows:
        case, poses = row["case"], row["scores"]
        entry = {"case": case, "vina": False, "vinardo": False, "consensus": False, "any_valid": False}
        receptor = ROOT / base / "test" / case / "receptor.pdbqt"
        if row["errors"] or not poses or receptor.stat().st_size == 0:
            entry["error"] = "incomplete scores or empty receptor"
        else:
            vina, vinardo = [p["vina"] for p in poses], [p["vinardo"] for p in poses]
            scores = fusion(vina, vinardo)
            indices = (min(range(len(poses)), key=vina.__getitem__), min(range(len(poses)), key=vinardo.__getitem__),
                       max(range(len(poses)), key=scores.__getitem__))
            valid = gold[case]["valid_ranks"]
            for key, i in zip(("vina","vinardo","consensus"), indices, strict=True):
                pose = poses[i]
                entry[key] = pose["rank"] in valid.get(str(pose["site"]), [])
            entry["any_valid"] = any(valid.values())
        report.append(entry)
    return {"n":len(report), "rows":report, **{k:sum(r[k] for r in report) for k in
            ("vina","vinardo","consensus","any_valid")}}

def esr1():
    base = "build2-validation-acceleration/affinity/"
    candidates = read(base+"lit-pcba-esr1-antagonist-predictions-locked.json")["predictions"]
    test = read(base+"lit-pcba-esr1-classifier-predictions-locked.json")["predictions"]
    def fit(scaffold):
        digest = sha256(("build2-esr1-functional-v1:"+scaffold).encode()).hexdigest()
        return int(digest[:8], 16) % 100 < 50
    fit_rows = [r for r in candidates if fit(r["scaffold"])]
    fit_ids = {sid:i for i,r in enumerate(fit_rows) for sid in r["sids"]}
    test_ids = {sid:i for i,r in enumerate(test) for sid in r["sids"]}
    archive = ROOT / base / "LIT-PCBA_AVE_unbiased.tar.gz"
    def labels_for(sids):
        labels = defaultdict(set)
        with tarfile.open(archive, "r|gz") as tf:
            for item in tf:
                if not (item.isfile() and item.name.startswith("LIT-PCBA_AVE_unbiased/ESR1_ant/") and item.name.endswith(".smi")):
                    continue
                label = int(Path(item.name).name.startswith("active_"))
                for line in tf.extractfile(item):
                    fields = line.decode().split()
                    if len(fields)>1 and fields[1] in sids:
                        labels[sids[fields[1]]].add(label)
        return labels
    fit_labels = labels_for(fit_ids)
    generator = rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=1024)
    def fp(row):
        return generator.GetFingerprint(Chem.MolFromSmiles(row["smiles"]))
    actives = [fp(fit_rows[i]) for i in range(len(fit_rows)) if fit_labels[i] == {1}]
    assert len(actives)==34
    classifier = [r["classifier_score"] for r in test]
    neighbour = [max(DataStructs.BulkTanimotoSimilarity(fp(row),actives)) for row in test]
    consensus = fusion(classifier,neighbour,reverse=True)
    test_labels = labels_for(test_ids)
    valid = [i for i in range(len(test)) if len(test_labels[i])==1]
    y = [next(iter(test_labels[i])) for i in valid]
    assert (len(y),sum(y))==(482,16)
    def metric(scores):
        values = [scores[i] for i in valid]
        ordered = sorted(range(len(values)), key=lambda i: (-values[i],i))
        return {"average_precision":float(average_precision_score(y,values)),
                "top5_hits":sum(y[i] for i in ordered[:5]),
                "top25_hits":sum(y[i] for i in ordered[:25])}
    return {"n":len(y),"actives":sum(y),"fit_actives":len(actives),
            "classifier":metric(classifier),"nearest_active":metric(neighbour),"consensus":metric(consensus)}

def affinity():
    rows = read("phase5-lincs-kd-blind/results.json")["test"]
    rows = [r for r in rows if r["prediction"] is not None and r["observed"] is not None]
    y = [r["observed"]>=7 for r in rows]
    p = [r["prediction"]>=7 for r in rows]
    calls = [r["interval"][0]>=7 if r["interval"][0]>=7 or r["interval"][1]<7 else None for r in rows]
    assert len(rows)==10
    return {"n":len(rows),"positive":sum(y),"rmse_pkd":sqrt(sum((r["prediction"]-r["observed"])**2 for r in rows)/len(rows)),
            "threshold_accuracy":sum(a==b for a,b in zip(y,p))/len(y),
            "threshold_balanced_accuracy":float(balanced_accuracy_score(y,p)),
            "positive_interval_calls":sum(v is True for v in calls),
            "negative_interval_calls":sum(v is False for v in calls),"withheld":calls.count(None)}

RDLogger.DisableLog("rdApp.*")
result={"scope":"Retrospective fixed-rule replay on previously scored cohorts. No new blind test or promotion.",
        "rrf_k":RR_K, "docking":docking(), "esr1":esr1(), "affinity":affinity()}
OUT.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf8")
print(json.dumps({k:{a:b for a,b in v.items() if a!="rows"} if isinstance(v,dict) else v for k,v in result.items()}))
