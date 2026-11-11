"""Prepare a stereochemistry-preserving ligand conformer ensemble for docking."""
import argparse
import json
from pathlib import Path
import sys

from rdkit import Chem
from rdkit.Chem import AllChem
from meeko import MoleculePreparation, PDBQTWriterLegacy

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dock_pocket import resource_plan


def prepare(smiles, output, seed):
    mol = Chem.MolFromSmiles(smiles)
    if (mol is None or len(Chem.GetMolFrags(mol)) != 1 or not mol.GetNumHeavyAtoms()
            or any(atom.GetAtomicNum() == 0 for atom in mol.GetAtoms())):
        raise ValueError("Provide one valid molecule with explicit chemical identity")
    if any(info.specified == Chem.StereoSpecified.Unspecified for info in Chem.FindPotentialStereo(mol)):
        raise ValueError("Specify stereochemistry before preparing a docking ligand")
    identity = Chem.MolToSmiles(mol)
    mol = Chem.AddHs(mol)
    params = AllChem.ETKDGv3()
    params.randomSeed = seed
    params.numThreads = resource_plan()["threads"]
    params.pruneRmsThresh = 0.75
    rotatable = AllChem.CalcNumRotatableBonds(Chem.RemoveHs(mol))
    conformer_ids = AllChem.EmbedMultipleConfs(mol, numConfs=1 + 2 * rotatable, params=params)
    if not conformer_ids:
        raise ValueError("No conformer could be generated")
    if not AllChem.MMFFHasAllMoleculeParams(mol):
        raise ValueError("MMFF parameters are unavailable for this ligand")
    results = AllChem.MMFFOptimizeMoleculeConfs(mol, numThreads=params.numThreads, maxIters=1000)
    output.mkdir(parents=True, exist_ok=False)
    preparer = MoleculePreparation()
    rows = []
    for index, (conformer, (status, energy)) in enumerate(zip(conformer_ids, results), 1):
        if status != 0:
            continue
        single = Chem.Mol(mol)
        single.RemoveAllConformers()
        single.AddConformer(mol.GetConformer(conformer), assignId=True)
        [setup] = preparer.prepare(single)
        pdbqt, ok, error = PDBQTWriterLegacy.write_string(setup)
        if not ok:
            raise ValueError(error)
        name = f"conformer-{index}"
        (output / f"{name}.pdbqt").write_text(pdbqt, encoding="ascii")
        with Chem.SDWriter(str(output / f"{name}.sdf")) as writer:
            writer.write(single)
        rows.append({"file": f"{name}.pdbqt", "mmff_energy": energy})
    if not rows:
        raise ValueError("No conformers passed MMFF minimization")
    report = {"canonical_smiles": identity, "seed": seed, "threads": params.numThreads,
              "method": "ETKDGv3 and MMFF, one input protonation state", "conformers": rows}
    (output / "preparation.json").write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("smiles")
    parser.add_argument("output", type=Path)
    parser.add_argument("--seed", type=int, default=20261105)
    args = parser.parse_args()
    prepare(args.smiles, args.output, args.seed)

