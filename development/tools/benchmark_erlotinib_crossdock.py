"""Diagnostic cross-dock: symmetry-aware RMSD to independently deposited erlotinib."""
from argparse import ArgumentParser
import json
from pathlib import Path
import sys

import numpy as np
from rdkit import Chem
from rdkit.Chem import AllChem, rdMolAlign

stage = Path(__file__).resolve().parents[1]
build = stage.parent / "build"
sys.path[:0] = [str(build), str(build / "scripts")]
from align_crossdock_receptor import align

results = stage / "tests/results"
source = results / "reference-ligand-sources/1M17.pdb"
reference = build / "data/targets/EGFR/rcsb/2ITY/2ITY.pdb"
pocket = build / "data/terrain/EGFR/2ITY/input_out/pockets/pocket1_vert.pqr"
ligand_ideal = results / "reference-ligand-sources/AQ4_ideal.sdf"
poses = results / "erlotinib-2ity-poses.sdf"


def prepare():
    alignment = results / "erlotinib-1m17-2ity-alignment.json"
    if not alignment.is_file():
        aligned = results / "erlotinib-1m17-2ity-aligned.pdb"
        align(source, reference, pocket, aligned, alignment)
    transform = json.loads(alignment.read_text(encoding="utf-8"))
    # Preserve author chain and instance, with bond orders assigned from RCSB CCD.
    lines = source.read_text(encoding="ascii").splitlines()
    atom_lines = [line for line in lines if line.startswith("HETATM") and line[17:26] == "AQ4 A 999"]
    crystal = Chem.MolFromPDBBlock("\n".join([*atom_lines, "END", ""]), removeHs=True)
    template = Chem.MolFromMolFile(str(ligand_ideal), removeHs=True)
    assert crystal is not None and template is not None
    crystal = AllChem.AssignBondOrdersFromTemplate(template, crystal)
    assert Chem.MolToInchiKey(crystal) == "AAKJLRGGTJKAMG-UHFFFAOYSA-N"
    rotation, translation = np.array(transform["rotation"]), np.array(transform["translation"])
    conf = crystal.GetConformer()
    for index, xyz in enumerate(conf.GetPositions() @ rotation + translation):
        conf.SetAtomPosition(index, xyz)
    return crystal, transform


def score(crystal, transform, path):
    distances = []
    for rank, pose in enumerate(Chem.SDMolSupplier(str(path), removeHs=True), 1):
        assert pose is not None and Chem.MolToInchiKey(pose) == Chem.MolToInchiKey(crystal), rank
        rmsd = rdMolAlign.CalcRMS(pose, crystal)
        distances.append({"rank": rank, "heavy_atom_rmsd_angstrom": rmsd})
    best = min(distances, key=lambda x: x["heavy_atom_rmsd_angstrom"])
    return {
        "test": "Known-site EGFR 2ITY pocket 1, erlotinib cross-dock against held-out 1M17/AQ4 deposition",
        "aligned_ca": transform["local_aligned_ca"],
        "alignment_rmsd_angstrom": transform["local_ca_rmsd_angstrom"],
        "ligand_heavy_atoms": crystal.GetNumHeavyAtoms(),
        "top_pose": distances[0],
        "best_pose": best,
        "poses_within_2_angstrom": sum(row["heavy_atom_rmsd_angstrom"] <= 2 for row in distances),
        "poses": distances,
        "limits": "Single retrospective diagnostic with a known pocket. Symmetry-aware in-place RMSD, no ligand superposition. No PoseBusters pass is implied.",
    }


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument("--poses", type=Path, default=poses)
    parser.add_argument("--report", type=Path, default=results / "erlotinib-2ity-crossdock.json")
    args = parser.parse_args()
    crystal, transform = prepare()
    if not args.prepare_only:
        report = score(crystal, transform, args.poses)
        args.report.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(json.dumps({key: value for key, value in report.items() if key != "poses"}))
