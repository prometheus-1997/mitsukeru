"""Inference-only readers for fixed receptor and ligand coordinate frames."""
import numpy as np
from rdkit import Chem


def molecules(path):
    for index, molecule in enumerate(Chem.SDMolSupplier(str(path), removeHs=True), 1):
        if molecule is None or molecule.GetNumConformers() != 1:
            raise ValueError(f"Invalid SDF pose {index} in {path.name}")
        positions = molecule.GetConformer().GetPositions()
        if not len(positions) or not np.isfinite(positions).all():
            raise ValueError(f"Invalid coordinates for pose {index} in {path.name}")
        yield molecule, positions


def receptor_atoms(path):
    coordinates, residues = [], []
    for line in path.read_text(encoding="ascii").splitlines():
        if line.startswith("ENDMDL"):
            break
        if not line.startswith("ATOM  ") or line[16] not in " A":
            continue
        if line[76:78].strip().upper() in {"H", "D"}:
            continue
        coordinates.append([float(line[i:i+8]) for i in (30, 38, 46)])
        residues.append((line[21].strip(), line[22:26].strip(), line[26].strip(), line[17:20].strip()))
    array = np.asarray(coordinates)
    if not len(array) or not np.isfinite(array).all():
        raise ValueError("Prepared receptor must contain finite heavy-atom coordinates")
    return array, residues
