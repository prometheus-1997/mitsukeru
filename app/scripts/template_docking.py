"""Congeneric ligand docking with an explicit crystallographic scaffold prior."""
import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from meeko import MoleculePreparation, PDBQTWriterLegacy, PDBQTMolecule, RDKitMolCreate
from rdkit import Chem
from rdkit.Chem import AllChem, rdFMCS, rdMolAlign, rdMolDescriptors

from refine_docking_poses import refine
from profile_docking_poses import profile
from run_phase5_docking import verify_receptor_frame


def core_mapping(query, template):
    result = rdFMCS.FindMCS([query, template], ringMatchesRingOnly=True,
                           completeRingsOnly=True, bondCompare=rdFMCS.BondCompare.CompareOrderExact,
                           timeout=10)
    if result.canceled or result.numAtoms < 10 or result.numAtoms / min(query.GetNumHeavyAtoms(), template.GetNumHeavyAtoms()) < .45:
        raise ValueError("The template has insufficient shared scaffold coverage")
    pattern = Chem.MolFromSmarts(result.smartsString)
    return list(zip(query.GetSubstructMatch(pattern), template.GetSubstructMatch(pattern))), result.smartsString


def seed_poses(query, template, mapping, output):
    anchor = template.GetConformer()
    positions = {i: anchor.GetAtomPosition(j) for i,j in mapping}
    count = 8 + 2 * rdMolDescriptors.CalcNumRotatableBonds(query)
    preparer = MoleculePreparation()
    seen, seeds = [], []
    with output.open("x", encoding="ascii") as file:
        for seed in range(701, 701+count):
            mol = Chem.AddHs(query)
            params = AllChem.ETKDGv3()
            params.randomSeed = seed
            params.SetCoordMap(positions)
            if AllChem.EmbedMolecule(mol, params) != 0:
                continue
            rdMolAlign.AlignMol(mol, template, atomMap=mapping)
            conf = mol.GetConformer()
            for i,point in positions.items():
                conf.SetAtomPosition(i, point)
            properties = AllChem.MMFFGetMoleculeProperties(mol)
            if properties is None:
                raise ValueError("MMFF parameters unavailable")
            field = AllChem.MMFFGetMoleculeForceField(mol,properties)
            for atom in positions:
                field.AddFixedPoint(atom)
            if field.Minimize(maxIts=1000):
                continue
            coordinates=conf.GetPositions()[:query.GetNumAtoms()]
            if any(np.sqrt(np.mean(np.sum((coordinates-other)**2,axis=1)))<0.5 for other in seen):
                continue
            [setup] = preparer.prepare(mol)
            pdbqt, ok, error = PDBQTWriterLegacy.write_string(setup)
            if not ok:
                raise ValueError(error)
            seen.append(coordinates)
            seeds.append(seed)
            file.write(f"MODEL {len(seeds)}\n{pdbqt.rstrip()}\nENDMDL\n")
    if not seeds:
        raise ValueError("No template-anchored conformers converged")
    return seeds


def run(receptor, atoms, pocket, smiles, template_file, output):
    verify_receptor_frame(receptor,atoms)
    query=Chem.MolFromSmiles(smiles)
    template=Chem.SDMolSupplier(str(template_file))[0]
    if query is None or template is None or len(Chem.GetMolFrags(query))!=1:
        raise ValueError("Expected a valid query and one deposited ligand")
    if Chem.MolToSmiles(query)==Chem.MolToSmiles(template):
        raise ValueError("Same-compound coordinate copying is excluded")
    if any(x.specified==Chem.StereoSpecified.Unspecified for x in Chem.FindPotentialStereo(query)):
        raise ValueError("Specify query stereochemistry")
    mapping, smarts=core_mapping(query,template)
    output.mkdir(parents=True, exist_ok=False)
    seed_file=output/"seed-poses.pdbqt"
    seeds=seed_poses(query,template,mapping,seed_file)
    refine(receptor,pocket,seed_file,output/"refined",skip_outside=True)
    refined=output/"refined"
    models=PDBQTMolecule.from_file(str(refined/"ranked.pdbqt"),skip_typing=True)
    sdf, failures=RDKitMolCreate.write_sd_string(models)
    if failures or not sdf:
        raise ValueError("Meeko reconstruction failed")
    sdf_path=refined/"unfiltered.sdf"
    sdf_path.write_text(sdf,encoding="utf-8")
    scores=json.loads((refined/"ranking.json").read_text(encoding="utf-8"))["ranks"]
    poses=list(Chem.SDMolSupplier(str(sdf_path)))
    if len(scores)!=len(poses):
        raise ValueError("Score and molecule records differ")
    ref=template.GetConformer().GetPositions()
    rows=[]
    with Chem.SDWriter(str(output/"ranked-poses.sdf")) as writer:
        for pose,score in zip(poses,scores):
            if pose is None or Chem.MolToSmiles(pose)!=Chem.MolToSmiles(query):
                raise ValueError("Reconstruction changed the molecule")
            match=pose.GetSubstructMatch(query,useChirality=True)
            p=pose.GetConformer().GetPositions()
            drift=math.sqrt(sum(float(np.sum((p[match[i]]-ref[j])**2)) for i,j in mapping)/len(mapping))
            if drift>1.0:
                continue
            pose.SetDoubleProp("mitsukeru_vina_score",score["vina_score"])
            pose.SetDoubleProp("mitsukeru_template_core_drift_A",drift)
            writer.write(pose)
            rows.append({"rank":len(rows)+1,"score":score["vina_score"],"core_drift_angstrom":drift,
                         "seed":seeds[score["original_rank"]-1]})
    if not rows:
        raise ValueError("All refinements moved outside the template core domain")
    report=profile(atoms,output/"ranked-poses.sdf")
    report.update({"method":"Scaffold-constrained embedding, fixed-core MMFF and local Vina refinement",
                   "template_smiles":Chem.MolToSmiles(template),"core_smarts":smarts,
                   "core_atom_count":len(mapping),"candidate_poses":len(seeds),"ranks":rows,
                   "template_sha256":hashlib.sha256(template_file.read_bytes()).hexdigest()})
    (output/"interactions.json").write_text(json.dumps(report,indent=2,allow_nan=False),encoding="utf-8")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ("receptor","atoms","pocket"):
        p.add_argument(arg,type=Path)
    p.add_argument("smiles")
    p.add_argument("template",type=Path)
    p.add_argument("output",type=Path)
    args=p.parse_args()
    run(args.receptor,args.atoms,args.pocket,args.smiles,args.template,args.output)

