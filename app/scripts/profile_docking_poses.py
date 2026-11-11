"""CPU pose interaction profile and contact-diverse shortlist for one docking arm."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

import numpy as np
from rdkit import Chem

from receptor_frame import molecules
from pose_distance_backend import choose_distance_backend


def profile(receptor, poses):
    table = Chem.GetPeriodicTable()
    xyz, radii, residue_ids, receptor_elements = [], [], [], []
    residue_bits = {}
    for line in receptor.read_text(encoding="ascii").splitlines():
        if line.startswith("ENDMDL"):
            break
        if not line.startswith("ATOM  ") or line[16] not in " A":
            continue
        element = line[76:78].strip().title()
        if element in {"H", "D"}:
            continue
        if not element:
            raise ValueError("Prepared PDB must provide element symbols")
        residue = (line[21], line[22:26].strip(), line[26].strip(), line[17:20].strip())
        residue_bits.setdefault(residue, len(residue_bits))
        residue_ids.append(residue)
        receptor_elements.append(element)
        radii.append(table.GetRvdw(table.GetAtomicNumber(element)))
        xyz.append([float(line[i:i + 8]) for i in (30, 38, 46)])
    receptor_xyz = np.asarray(xyz)
    if not len(xyz) or not np.isfinite(receptor_xyz).all():
        raise ValueError("Prepared receptor has no valid atoms")
    receptor_radii = np.asarray(radii)
    results, fingerprints = [], []
    ligand_identity = None
    distance_backend = None
    backend_report = None
    pose_count = poses.read_bytes().count(b"$$$$")
    for rank, (mol, positions) in enumerate(molecules(poses), 1):
        identity = Chem.MolToSmiles(mol)
        if ligand_identity is None:
            ligand_identity = identity
        if identity != ligand_identity:
            raise ValueError("Ranked poses must have the same ligand identity")
        if distance_backend is None:
            distance_backend,backend_report=choose_distance_backend(receptor_xyz[:256],positions,
                max(1,pose_count)*((len(receptor_xyz)+255)//256))
        ligand_radii = np.asarray([table.GetRvdw(atom.GetAtomicNum()) for atom in mol.GetAtoms()])
        ligand_elements = [atom.GetSymbol() for atom in mol.GetAtoms()]
        pair_counts = Counter()
        residue_distances = {}
        overlaps = 0
        # Bounded intermediate arrays. Each block preserves exact atom distances.
        for start in range(0, len(xyz), 256):
            stop = start + 256
            distance = distance_backend(receptor_xyz[start:stop],positions)
            cutoff = 0.75 * (receptor_radii[start:stop, None] + ligand_radii)
            overlaps += int(np.count_nonzero(distance < cutoff))
            close_receptor, close_ligand = np.nonzero(distance <= 12.0)
            pair_counts.update(f"{receptor_elements[start + i]}:{ligand_elements[j]}"
                               for i, j in zip(close_receptor, close_ligand))
            for offset, nearest in enumerate(distance.min(axis=1)):
                if nearest <= 4.0:
                    residue = residue_ids[start + offset]
                    residue_distances[residue] = min(float(nearest), residue_distances.get(residue, 4.0))
        mask = sum(1 << residue_bits[key] for key in residue_distances)
        fingerprints.append(mask)
        results.append({"backend_rank": rank, "close_heavy_atom_pairs": overlaps,
                        "element_pair_counts_12A": dict(sorted(pair_counts.items())),
                        "contacts": [{"residue": key, "distance_angstrom": value}
                                     for key, value in sorted(residue_distances.items(), key=lambda entry: entry[1])]})
    if not results:
        raise ValueError("No ligand poses to profile")
    accepted = []
    for result, bits in zip(results, fingerprints):
        if result["close_heavy_atom_pairs"] or not bits:
            continue
        # XOR counts differing contact bits. Divide by the union to get Jaccard distance.
        if all((bits ^ other).bit_count() / (bits | other).bit_count() >= 0.25 for _, other in accepted):
            accepted.append((result["backend_rank"], bits))
    return {"schema": "mitsukeru.pose-contacts.v1", "canonical_smiles": ligand_identity, "distance_backend": backend_report,
            "contact_rule": "Residue heavy atom within 4 angstrom of ligand",
            "overlap_rule": "Distance below 0.75 times summed van der Waals radii, geometric diagnostic",
            "shortlist_rule": "Optional diversity view. Preserve full ranks separately. Require contact Jaccard distance >= 0.25 and exclude severe overlaps.",
            "pair_feature_rule": "Receptor:ligand heavy-atom element pairs within 12 angstrom. Features for model training, no affinity conversion.",
            "shortlist_backend_ranks": [rank for rank, _ in accepted], "poses": results,
            "input_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (receptor, poses)}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receptor", type=Path)
    parser.add_argument("poses", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    report = profile(args.receptor, args.poses)
    with args.output.open("x", encoding="utf-8") as file:
        json.dump(report, file, indent=2, allow_nan=False)


if __name__ == "__main__":
    main()

