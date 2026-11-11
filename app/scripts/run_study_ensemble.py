"""Archive-compatible single-reference conformer sampling and CNN pose ranking."""
import argparse
import json
import shutil
from pathlib import Path

from rdkit import Chem
import gnina_rescore
import ensemble_docking
import template_contact_ranking
from profile_docking_poses import profile


def run(receptor, atoms, pocket, smiles, output, runtime_root, ranking_template=None, ranking_template_sha256=None, acceleration_proof=None):
    # Operational archive adapter v2: native GNINA/OpenBabel infers receptor
    # format from its suffix, while content-addressed archive blobs have none.
    # Copy exact archived bytes into the run, keeping the scientific input fixed.
    output.mkdir(parents=True, exist_ok=False)
    named_inputs = output / 'named-inputs'; named_inputs.mkdir()
    archived_atoms = Path(atoms)
    atoms = named_inputs / 'archived-reference-receptor.pdb'
    shutil.copyfile(archived_atoms, atoms)
    if gnina_rescore.digest(atoms) != gnina_rescore.digest(archived_atoms):
        raise ValueError('Archived receptor staging integrity check failed')
    if ranking_template:
        if gnina_rescore.digest(ranking_template) != ranking_template_sha256:
            raise ValueError('Ranking template integrity check failed')
        template = Chem.SDMolSupplier(str(ranking_template), removeHs=False)[0]
        if template is None or Chem.MolToSmiles(Chem.RemoveHs(template)) == Chem.MolToSmiles(Chem.MolFromSmiles(smiles)):
            raise ValueError('Ranking requires a different independent template ligand')
    # The caller supplies the trusted deployment root, never a study body field.
    from workbench_acceleration import runtime_acceleration
    manifest = {'smiles': smiles, 'conformer_count': 2, 'scoring': ['vina'],
                'receptors': [{'id': 'reference', 'receptor_pdbqt': str(receptor),
                               'receptor_pdb': str(atoms), 'pockets': [{'id': 'selected', 'path': str(pocket)}]}]}
    search = output / 'search'
    with runtime_acceleration(runtime_root, acceleration_proof) as acceleration:
        binary, _, runtime_sha = gnina_rescore.runtime()
        pins = {'binary_sha256': gnina_rescore.BINARY_SHA,
                'runtime_manifest_sha256': runtime_sha, 'model': 'default',
                'scope': 'Verified external deployment runtime; shared libraries are not copied into the job archive. Default pretrained CNN is embedded in the pinned binary.'}
        result = ensemble_docking.run(manifest, search)
    result['workbench_acceleration'] = acceleration
    for row in result['ranked']:
        if row.get('arm_report'): row['arm_report'] = 'search/' + row['arm_report']
    for name in ('all-poses.sdf', 'ranked-poses.sdf'):
        shutil.copyfile(search / name, output / name)
    (output / 'result.json').write_text(json.dumps(result, indent=2, allow_nan=False))
    result['ranking_method'] = 'steric_then_cnn'
    if ranking_template:
        ranking = template_contact_ranking.rank(output / 'result.json', {'reference': {'protein_pdb': str(atoms), 'template_sdf': str(ranking_template)}})
        features = {row['pose_id']: row for row in ranking['ranked']}
        result['ranked'] = [dict(row, contact_tanimoto=features[row['pose_id']]['contact_tanimoto']) for row in result['ranked']]
        result['ranking_method'] = 'steric_then_cnn_with_reference_contacts'
        ranking['selection_applied'] = False
        result['contact_ranking'] = ranking
        result['ranking_template_sha256'] = ranking_template_sha256
        result['scope'] += ' Independent reference ligand residue-contact similarity is explanatory only and does not change CNN pose ordering. Known binding footprint; not an unknown-site prediction.'
    source = output / 'ranked-poses.sdf'
    by_id = {mol.GetProp('ensemble_pose_id'): mol for mol in Chem.SDMolSupplier(str(source), removeHs=False)}
    molecules = [by_id[row['pose_id']] for row in result['ranked']]
    if len(molecules) != len(result['ranked']):
        raise ValueError('Ensemble pose count changed')
    for mol, row in zip(molecules, result['ranked']):
        if mol is None or mol.GetProp('ensemble_pose_id') != row['pose_id']:
            raise ValueError('Ensemble pose order changed')
        mol.SetDoubleProp('mitsukeru_cnn_pose_score', row['cnn_pose_score'])
        mol.SetDoubleProp('mitsukeru_raw_vina_energy', row['raw_energy'])
        mol.SetProp('mitsukeru_ranking_method', result['ranking_method'])
        if 'contact_tanimoto' in row:
            mol.SetDoubleProp('mitsukeru_reference_contact_jaccard', row['contact_tanimoto'])
    ensemble_docking.write_sdf(source, molecules)
    result['external_runtime'] = pins
    result['ranked_sdf_sha256'] = gnina_rescore.digest(source)
    (output / 'result.json').write_text(json.dumps(result, indent=2, allow_nan=False))
    (output / 'interactions.json').write_text(json.dumps(profile(atoms, source), indent=2, allow_nan=False))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('receptor', 'atoms', 'pocket'):
        parser.add_argument(name, type=Path)
    parser.add_argument('smiles')
    parser.add_argument('output', type=Path)
    parser.add_argument('--runtime-root', type=Path, required=True)
    parser.add_argument('--ranking-template', type=Path)
    parser.add_argument('--ranking-template-sha256')
    parser.add_argument('--acceleration-proof', type=Path)
    args = parser.parse_args()
    run(args.receptor, args.atoms, args.pocket, args.smiles, args.output, args.runtime_root, args.ranking_template, args.ranking_template_sha256, args.acceleration_proof)
