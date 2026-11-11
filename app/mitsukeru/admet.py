"""CPU ADMET endpoint screening using molecular descriptors and circular fingerprints."""
from functools import lru_cache
import hashlib
import json
import math

import numpy as np
from rdkit import Chem, DataStructs
from rdkit.Chem import Crippen, Descriptors, rdFingerprintGenerator, rdMolDescriptors
from rdkit.Chem.MolStandardize import rdMolStandardize
from rdkit.Chem.Scaffolds import MurckoScaffold

GENERATOR = rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=1024)
ENDPOINTS = {
    "herg": "hERG inhibition",
    "dili": "Drug-induced liver injury dataset label",
    "hia_hou": "Human intestinal absorption dataset label",
    "bbb_martins": "Blood-brain barrier penetration",
    "cyp3a4_veith": "CYP3A4 inhibition",
}


def identity(smiles):
    if not isinstance(smiles, str) or len(smiles) > 10000:
        raise ValueError("Provide a valid SMILES")
    mol = Chem.MolFromSmiles(smiles)
    if mol is None or not mol.GetNumHeavyAtoms() or any(a.GetAtomicNum() == 0 for a in mol.GetAtoms()):
        raise ValueError("Provide one chemically valid molecule")
    parent = rdMolStandardize.ChargeParent(mol)
    canonical = Chem.MolToSmiles(parent)
    scaffold = MurckoScaffold.MurckoScaffoldSmiles(mol=parent)
    return parent, canonical, scaffold or "acyclic"


def features(mol):
    descriptors = [Descriptors.MolWt(mol), Crippen.MolLogP(mol), rdMolDescriptors.CalcTPSA(mol),
                   rdMolDescriptors.CalcNumHBD(mol), rdMolDescriptors.CalcNumHBA(mol),
                   rdMolDescriptors.CalcNumRotatableBonds(mol), rdMolDescriptors.CalcNumRings(mol),
                   rdMolDescriptors.CalcFractionCSP3(mol), Chem.GetFormalCharge(mol),
                   rdMolDescriptors.CalcNumAromaticRings(mol)]
    fp = GENERATOR.GetFingerprint(mol)
    bits = np.asarray(fp, dtype=float)
    return np.asarray(descriptors), bits, fp


@lru_cache(maxsize=8)
def _read_model(path, digest):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("ADMET model changed while loading")
    model = json.loads(raw)
    if model["schema"] != "mitsukeru.admet.linear.v1":
        raise ValueError("Invalid ADMET model schema")
    fps = [DataStructs.CreateFromBinaryText(bytes.fromhex(x)) for x in model["fit_fingerprints"]]
    return model, fps


def predict(smiles, model_directory):
    mol, canonical, _ = identity(smiles)
    descriptors, bits, fp = features(mol)
    output = []
    for key, endpoint in ENDPOINTS.items():
        path = model_directory / f"{key}.json"
        qualification = model_directory / "herg-qualified.json"
        transfer = json.loads(qualification.read_text(encoding="utf-8")) if key=="herg" and qualification.is_file() else None
        if transfer:
            if transfer["model"]!="herg-karim-candidate.json" or transfer["role"]!="alert-only":
                raise ValueError("Unexpected hERG qualification")
            path = model_directory / transfer["model"]
        if not path.is_file():
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if transfer and digest!=transfer["sha256"]:
            raise ValueError("Qualified hERG artifact changed")
        model, fps = _read_model(path, digest)
        similarity = max(DataStructs.BulkTanimotoSimilarity(fp, fps))
        if key == "herg" and not transfer:
            output.append({"endpoint": endpoint, "status": "withheld after weak external transfer",
                           "similarity": similarity, "prediction": None, "score": None})
            continue
        if similarity < model["domain_minimum"]:
            output.append({"endpoint": endpoint, "status": "outside training domain",
                           "similarity": similarity, "prediction": None, "score": None})
            continue
        scaled = (descriptors - model["mean"]) / model["scale"]
        vector = np.r_[scaled, bits] if model["representation"] == "combined" else (
            bits if model["representation"] == "morgan" else scaled)
        margin = float(vector @ np.asarray(model["coef"]) + model["intercept"])
        if not math.isfinite(margin):
            raise ValueError("Invalid ADMET model result")
        decision=margin >= model["threshold"]
        if transfer:
            output.append({"endpoint":endpoint,"status":"hERG screening alert" if decision else "Inconclusive below alert threshold",
                           "similarity":similarity,"prediction":True if decision else None,"score":margin,
                           "external_sensitivity":transfer["external_sensitivity"]})
        else:
            output.append({"endpoint":endpoint,"status":"estimated","similarity":similarity,
                           "prediction":decision,"score":margin})
    return {"canonical_parent": canonical, "predictions": output,
            "scope": "Dataset-specific screening classifications. Margins are uncalibrated. Experimental exposure, safety and clinical outcomes require separate evidence."}

