"""Run the complete Phase 5 experimental docking workflow from a molecule and prepared pocket."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

from meeko import PDBQTMolecule, RDKitMolCreate
from rdkit import Chem

from receptor_frame import receptor_atoms as read_receptor_atoms
from dock_pocket import dock
from prepare_docking_ligand import prepare
from profile_docking_poses import profile
from refine_docking_poses import refine


def verify_receptor_frame(receptor, receptor_atoms):
    coordinates, _ = read_receptor_atoms(receptor_atoms)
    cofactors = [[float(line[i:i + 8]) for i in (30, 38, 46)]
                 for line in receptor_atoms.read_text(encoding="ascii").splitlines()
                 if line.startswith("HETATM") and line[16] in " A"
                 and line[76:78].strip().upper() not in {"H", "D"}]
    if cofactors:
        coordinates = np.vstack((coordinates, cofactors))
    heavy_atoms = []
    for line in receptor.read_text(encoding="ascii").splitlines():
        if line.startswith(("ATOM  ", "HETATM")) and line.split()[-1] not in {"H", "HD", "HS"}:
            heavy_atoms.append([float(line[i:i + 8]) for i in (30, 38, 46)])
    if not heavy_atoms or not np.isfinite(heavy_atoms).all():
        raise ValueError("Prepared PDBQT must provide finite heavy atoms")
    distance, _ = cKDTree(coordinates).query(heavy_atoms)
    if (distance > 0.02).any():
        raise ValueError("Receptor PDB and PDBQT must use the same prepared coordinates")


def run(receptor, receptor_atoms, pocket, smiles, output, *, protocol="vinardo-refined"):
    verify_receptor_frame(receptor, receptor_atoms)
    output.mkdir(parents=True, exist_ok=False)
    ligands = output / "ligands"
    prepare(smiles, ligands, seed=20261105)
    prep = json.loads((ligands / "preparation.json").read_text(encoding="utf-8"))
    # Two low-energy representatives of the RMSD-pruned conformer pool are
    # the current scientific protocol. CPU and memory sizing happen per job.
    candidates = sorted(prep["conformers"], key=lambda row: row["mmff_energy"])[:2]
    if protocol == "vina-direct":
        candidates = candidates[:1]
    ranked = []
    rejected_outside = 0
    for index, candidate in enumerate(candidates, 1):
        search = output / f"search-{index}"
        refined = output / f"refinement-{index}"
        if protocol == "vina-direct":
            dock(receptor, ligands / candidate["file"], pocket, search, ("vina",))
            scores = json.loads((search / "report.json").read_text())["arms"][0]["scores_in_backend_order"]
            models = PDBQTMolecule.from_file(str(search / "vina.pdbqt"), skip_typing=True)
            sdf, failures = RDKitMolCreate.write_sd_string(models)
            if failures or not sdf:
                raise ValueError("Meeko could not reconstruct direct Vina poses")
            path = search / "vina.sdf"
            path.write_text(sdf, encoding="utf-8")
            for rank, (score, pose) in enumerate(zip(scores, Chem.SDMolSupplier(str(path)), strict=True), 1):
                if pose is None:
                    raise ValueError("Invalid direct Vina pose")
                pose.SetProp("mitsukeru_source_conformer", candidate["file"])
                pose.SetIntProp("mitsukeru_source_pose_rank", rank)
                pose.SetDoubleProp("mitsukeru_vina_score", score)
                ranked.append((score, pose))
            continue
        dock(receptor, ligands / candidate["file"], pocket, search, ("vinardo",), seed_base=179 + 173 * (index - 1))
        refine(receptor, pocket, search / "vinardo.pdbqt", refined, skip_outside=True)
        models = PDBQTMolecule.from_file(str(refined / "ranked.pdbqt"), skip_typing=True)
        sdf, failures = RDKitMolCreate.write_sd_string(models)
        if failures or not sdf:
            raise ValueError("Meeko could not reconstruct all refined poses")
        pose_file = refined / "ranked.sdf"
        pose_file.write_text(sdf, encoding="utf-8")
        ranking = json.loads((refined / "ranking.json").read_text(encoding="utf-8"))
        scores = ranking["ranks"]
        rejected_outside += ranking["rejected_outside"]
        poses = list(Chem.SDMolSupplier(str(pose_file)))
        if len(poses) != len(scores) or any(pose is None for pose in poses):
            raise ValueError("Refined pose and scoring records differ")
        for pose, score in zip(poses, scores):
            pose.SetProp("mitsukeru_source_conformer", candidate["file"])
            pose.SetIntProp("mitsukeru_source_pose_rank", score["original_rank"])
            pose.SetDoubleProp("mitsukeru_vina_score", score["vina_score"])
            ranked.append((score["vina_score"], pose))
    combined = output / "ranked-poses.sdf"
    with Chem.SDWriter(str(combined)) as writer:
        for _, pose in sorted(ranked, key=lambda item: item[0]):
            writer.write(pose)
    report = profile(receptor_atoms, combined)
    report["source_conformers"] = candidates
    report["refinement_rejected_outside"] = rejected_outside
    report["scoring"] = "Vina global search" if protocol == "vina-direct" else "Vina local refinement after Vinardo search"
    (output / "interactions.json").write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receptor", type=Path, help="Prepared receptor PDBQT")
    parser.add_argument("receptor_atoms", type=Path, help="Corresponding receptor PDB in the same coordinate frame")
    parser.add_argument("pocket", type=Path, help="fpocket alpha-sphere PQR")
    parser.add_argument("smiles")
    parser.add_argument("output", type=Path, help="New run directory")
    parser.add_argument("--protocol", choices=("vinardo-refined", "vina-direct"), default="vinardo-refined")
    args = parser.parse_args()
    run(args.receptor, args.receptor_atoms, args.pocket, args.smiles, args.output, protocol=args.protocol)



