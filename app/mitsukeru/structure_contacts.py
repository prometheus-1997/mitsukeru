"""Heavy-atom contacts for deposited ligands and typed residue graphs."""
from collections import defaultdict
from math import dist

from scipy.spatial import cKDTree

POSITIVE = {"LYS": {"NZ"}, "ARG": {"NH1", "NH2", "NE"}}
NEGATIVE = {"ASP": {"OD1", "OD2"}, "GLU": {"OE1", "OE2"}}
HYDROPHOBIC = {"ALA", "VAL", "LEU", "ILE", "PHE", "TRP", "MET", "PRO"}
CUTOFF = {"salt_bridge_candidate": 4.0, "disulfide_candidate": 2.3, "hydrophobic_contact": 4.5}


def role(atom):
    residue, name = atom["residue_name"], atom["name"]
    if name in POSITIVE.get(residue, ()):
        return "positive"
    if name in NEGATIVE.get(residue, ()):
        return "negative"
    if residue == "CYS" and name == "SG":
        return "sulfur"
    if residue in HYDROPHOBIC and atom["element"] == "C" and name not in {"CA", "C"}:
        return "hydrophobic"
    return None


def contact_layers(geometry):
    polymers = {r["id"] for r in geometry["residues"] if r["polymer"]}
    heavy = [a for a in geometry["atoms"] if a["element"] not in {"H", "D"}]
    protein = [a for a in heavy if a["residue_id"] in polymers]
    tree = cKDTree([a["xyz"] for a in protein])
    roles = [role(atom) for atom in protein]
    types = {frozenset(("positive", "negative")): "salt_bridge_candidate",
             frozenset(("sulfur",)): "disulfide_candidate",
             frozenset(("hydrophobic",)): "hydrophobic_contact"}
    edges = {}
    for i, j in sorted(tree.query_pairs(max(CUTOFF.values()))):
        a, b = protein[i], protein[j]
        if a["residue_id"] == b["residue_id"]:
            continue
        kind = types.get(frozenset((roles[i], roles[j])))
        if kind is None:
            continue
        distance = dist(a["xyz"], b["xyz"])
        if distance > CUTOFF[kind]:
            continue
        source, target = sorted((a["residue_id"], b["residue_id"]))
        key = source, target, kind
        if key not in edges or distance < edges[key]["distance_angstrom"]:
            edges[key] = {"source": source, "target": target, "type": kind,
                          "distance_angstrom": distance, "atom_ids": [a["id"], b["id"]],
                          "inter_chain": a["author_chain_id"] != b["author_chain_id"]}

    hetero_atoms = defaultdict(list)
    for atom in heavy:
        if atom["residue_id"] not in polymers:
            hetero_atoms[atom["residue_id"]].append(atom)
    ligands = []
    for entry in geometry["heteroligands"]:
        if entry["kind"] == "water":
            continue
        nearest = {}
        for atom in hetero_atoms[entry["residue_id"]]:
            for i in tree.query_ball_point(atom["xyz"], 4.5, return_sorted=True):
                neighbour = protein[i]
                residue = neighbour["residue_id"]
                distance = dist(atom["xyz"], neighbour["xyz"])
                if residue not in nearest or distance < nearest[residue]["distance_angstrom"]:
                    nearest[residue] = {"residue_id": residue, "distance_angstrom": distance,
                                        "ligand_atom": atom["name"], "protein_atom": neighbour["name"]}
        ligands.append({**entry, "contacts": sorted(nearest.values(),
                                                    key=lambda r: (r["distance_angstrom"], r["residue_id"]))})
    return {"edges": [edges[key] for key in sorted(edges)], "deposited_ligands": ligands,
            "cutoffs_angstrom": CUTOFF | {"deposited_ligand_contact": 4.5},
            "scope": "Heavy-atom geometry. Salt bridges and disulfides are candidates."}
