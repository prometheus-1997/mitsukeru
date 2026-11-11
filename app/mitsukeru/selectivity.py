"""Matched kinase evidence with assay, parent-identity and censoring boundaries."""
from collections import defaultdict
from functools import lru_cache
import json
import math

from rdkit import Chem

from .admet import identity


def _query_identity(smiles):
    parent, canonical, _ = identity(smiles)
    molecule = Chem.MolFromSmiles(smiles)
    carbon_fragments = sum(any(atom.GetAtomicNum() == 6 for atom in fragment.GetAtoms())
                           for fragment in Chem.GetMolFrags(molecule, asMols=True))
    return parent, canonical, Chem.MolToSmiles(molecule), carbon_fragments > 1


def _identity_scope(parent, canonical, match):
    return {
        "canonical_parent_smiles": canonical,
        "compound_match": match,
        "stereochemistry": (
            "Potential stereochemistry unspecified in the matching parent record"
            if any(s.specified == Chem.StereoSpecified.Unspecified
                   for s in Chem.FindPotentialStereo(parent))
            else "Canonical parent preserves specified stereochemistry"
        ),
    }


def _bound(kd_a, kd_b, ceiling):
    if kd_a == ceiling and kd_b == ceiling:
        return None, None
    relation = ">=" if kd_b == ceiling else "<=" if kd_a == ceiling else "="
    return kd_b / kd_a, relation


@lru_cache(maxsize=4)
def _davis_index(raw):
    data = json.loads(raw)
    by_parent, by_formulation = defaultdict(list), defaultdict(list)
    for row in data["rows"]:
        _, parent, whole, _ = _query_identity(row["smiles"])
        by_parent[parent].append(row)
        by_formulation[whole].append(row)
    return data, by_parent, by_formulation


def measured_panel(root, smiles, target, variant):
    source = root / "data/phase5-docking-selectivity.json"
    if variant != "WT":
        return {"status": "unavailable", "reason": "Panel measurements cover source-assigned WT only",
                "comparisons": []}
    if not source.is_file():
        return {"status": "unavailable", "reason": "Matched Davis assay archive unavailable",
                "comparisons": []}
    data, by_parent, by_formulation = _davis_index(source.read_bytes())
    parent, canonical, whole, multiple_organic = _query_identity(smiles)
    # An archived salt can match its full recorded formulation. Unknown
    # mixtures do not inherit measurements from an inferred active parent.
    rows = by_formulation.get(whole, []) if multiple_organic else by_parent.get(canonical, [])
    if multiple_organic and not rows:
        return {"status": "no exact compound and target match",
                "reason": "Multiple organic fragments without an exact archived formulation",
                "comparisons": []}
    if len(rows) != 1 or target not in rows[0]["values_nM"]:
        return {"status": "no exact compound and target match", "comparisons": []}
    row = rows[0]
    limit = data["limit_nM"]
    values = row["values_nM"]
    if not math.isfinite(limit) or limit <= 0 or any(
            not math.isfinite(kd) or not 0 < kd <= limit for kd in values.values()):
        raise ValueError("Invalid archived Davis Kd or censoring limit")
    value = values[target]
    comparisons = []
    for other, off_target in values.items():
        if other == target:
            continue
        ratio, relation = _bound(value, off_target, limit)
        comparison = {"target": other, "kd_nM": off_target,
                      "kd_relation": ">=" if off_target == limit else "=",
                      "fold_preference_for_selected_target": ratio, "fold_relation": relation}
        if relation is None:
            comparison["fold_reason"] = "Both Kd observations are censored"
        comparisons.append(comparison)
    return {"status": "measured same-panel evidence", "target": target, "kd_nM": value,
            "kd_relation": ">=" if value == limit else "=", "comparisons": comparisons,
            "censoring_limit_nM": limit, "censoring": data.get("censoring"),
            "pubchem": row["pubchem"], "reference": data["reference"],
            **_identity_scope(parent, canonical, "archived formulation" if multiple_organic
                              else "standardized parent")}


def _matched_profile(source, smiles, variant):
    if variant != "WT" or not source.is_file():
        return None
    parent, canonical, _, multiple_organic = _query_identity(smiles)
    if multiple_organic:
        return None
    data = json.loads(source.read_text(encoding="utf-8"))
    row = data["rows"].get(canonical)
    if row is None:
        return None
    return row | {"assay": data["assay"], "reference": data["reference"],
                  **_identity_scope(parent, canonical, "standardized parent")}


def measured_pkis2(root, smiles, variant):
    return _matched_profile(root / "data/phase5-pkis/measured.json", smiles, variant)


def measured_lincs(root, smiles, variant):
    return _matched_profile(root / "data/phase5-lincs/measured.json", smiles, variant)

