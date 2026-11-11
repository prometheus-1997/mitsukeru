"""Geometry-based contact typing using explicit hydrogens and RDKit atom roles."""
from collections import defaultdict
from functools import lru_cache
import math
from pathlib import Path

import numpy as np
from rdkit import Chem, RDConfig
from rdkit.Chem import ChemicalFeatures


@lru_cache(maxsize=1)
def feature_factory():
    return ChemicalFeatures.BuildFeatureFactory(str(Path(RDConfig.RDDataDir) / "BaseFeatures.fdef"))


def receptor_roles(path):
    residues = defaultdict(list)
    for line in path.read_text(encoding="ascii").splitlines():
        if line.startswith("ENDMDL"):
            break
        if not line.startswith("ATOM  ") or line[16] not in " A":
            continue
        residue = (line[21].strip(), line[22:26].strip(), line[26].strip(), line[17:20].strip())
        coordinates = np.array([float(line[i:i+8]) for i in (30, 38, 46)])
        residues[residue].append((line[12:16].strip(), line[76:78].strip(), coordinates))
    donors, acceptors = [], []
    for residue, atoms in residues.items():
        hydrogens = [position for _, element, position in atoms if element in {"H", "D"}]
        for atom, element, xyz in atoms:
            bonded = [h for h in hydrogens if 0.65 <= np.linalg.norm(h - xyz) <= 1.25]
            if element in {"N", "O"} and bonded:
                donors.extend((residue, atom, xyz, h) for h in bonded)
            is_histidine_acceptor = residue[-1] in {"HIS", "HID", "HIE"} and atom in {"ND1", "NE2"} and not bonded
            if element == "O" or is_histidine_acceptor:
                acceptors.append((residue, atom, xyz))
    return donors, acceptors


def hydrogen_geometry(donor, hydrogen, acceptor):
    distance = float(np.linalg.norm(donor - acceptor))
    ha, hd = acceptor - hydrogen, donor - hydrogen
    h_distance = float(np.linalg.norm(ha))
    norm = h_distance * float(np.linalg.norm(hd))
    if not norm or distance > 3.5 or h_distance > 2.6:
        return None
    angle = math.degrees(math.acos(float(np.clip(np.dot(ha, hd) / norm, -1, 1))))
    return (distance, angle) if angle >= 130 else None


def typed_contacts(molecule, roles):
    mol = Chem.AddHs(Chem.Mol(molecule), addCoords=True)
    xyz = mol.GetConformer().GetPositions()
    ligand = defaultdict(set)
    for feature in feature_factory().GetFeaturesForMol(mol):
        if feature.GetFamily() in {"Donor", "Acceptor"}:
            ligand[feature.GetFamily()].update(feature.GetAtomIds())
    rows = []
    donors, acceptors = roles
    for residue, name, donor, hydrogen in donors:
        for atom in ligand["Acceptor"]:
            if geometry := hydrogen_geometry(donor, hydrogen, xyz[atom]):
                rows.append(("receptor donor", residue, name, atom, *geometry))
    for atom in ligand["Donor"]:
        for neighbor in mol.GetAtomWithIdx(atom).GetNeighbors():
            if neighbor.GetAtomicNum() != 1:
                continue
            for residue, name, acceptor in acceptors:
                if geometry := hydrogen_geometry(xyz[atom], xyz[neighbor.GetIdx()], acceptor):
                    rows.append(("ligand donor", residue, name, atom, *geometry))
    result = {}
    for role, residue, atom, ligand_atom, distance, angle in rows:
        key = (role, residue, atom, ligand_atom)
        if key not in result or angle > result[key]["dha_angle_degrees"]:
            result[key] = {"kind": "hydrogen-bond geometry", "donor": role,
                           "residue": list(residue), "receptor_atom": atom, "ligand_atom_index": ligand_atom,
                           "donor_acceptor_distance_angstrom": distance, "dha_angle_degrees": angle}
    return sorted(result.values(), key=lambda row: row["donor_acceptor_distance_angstrom"])

