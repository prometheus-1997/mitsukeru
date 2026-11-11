"""Bounded geometry screening of enumerated fragments; no learned affinity model.

Rigid placement preserves optimized ligand geometry. This is a placement/filtering
experiment, not a full docking search or a pretrained pocket-conditioned generator.
"""
import copy
import hashlib
import itertools
import json
import math

import numpy as np
from rdkit import Chem
from rdkit.Chem import AllChem, rdMolTransforms
from scipy.spatial import cKDTree
from .resources import checkpoint, batch_size

PARAMETERS = {
    'version': 'pocket-geometry-screen.v1', 'seed': 20261109,
    'conformers': 4, 'orientations': 24, 'translation_centers': 12,
    'minimum_vdw_distance_ratio': 0.75, 'minimum_contained_atom_fraction': 0.8,
    'maximum_conformer_energy_above_sample_minimum_kcal_mol': 20.0,
    'contact_cutoff_angstrom': 4.5, 'polar_proximity_cutoff_angstrom': 3.5,
    'containment_radius_tolerance_angstrom': 0.5,
}
LIMITATIONS = [
    'Geometry-conditioned enumeration and rigid conformer placement; not a learned 3D generator, docking affinity, hit probability, or synthesis validation.',
    'Only the selected finite conformer/orientation/translation search is tested; a rejection does not establish that a molecule cannot bind.',
    'Protein heavy atoms and retained non-water cofactors are screened; the original bound organic ligands are excluded. Protein flexibility, waters, protonation and covalent chemistry are not modeled.',
    'Polar distances are proximity evidence, not directional hydrogen bonds or interaction energies. Canonical residue mapping remains null when unresolved.',
    'Packaged fpocket cavities were computed on deposited full complexes and can be ligand-influenced; this is not blind binding-site discovery.',
    'Energy is an isolated-ligand force-field quantity relative to sampled conformers, not a binding free energy. These checks are not the full PoseBusters suite.',
]


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def _radii(elements):
    table = Chem.GetPeriodicTable()
    values = []
    for element in elements:
        try:
            z = table.GetAtomicNumber(element.strip().capitalize())
        except RuntimeError as exc:
            raise ValueError('Unsupported element in pocket geometry') from exc
        if z < 1:
            raise ValueError('Unsupported element in pocket geometry')
        values.append(table.GetRvdw(z))
    return np.asarray(values)


def _rotations():
    result = []
    for permutation in itertools.permutations(range(3)):
        for signs in itertools.product((-1, 1), repeat=3):
            matrix = np.eye(3)[list(permutation)] * np.asarray(signs)[:, None]
            if np.linalg.det(matrix) > 0.5:
                result.append(matrix)
    return np.asarray(result)


def _centers(points, count):
    selected = [int(np.argmin(np.linalg.norm(points-points.mean(axis=0), axis=1)))]
    while len(selected) < min(count, len(points)):
        distance = np.min(np.sum((points[:, None]-points[selected][None])**2, axis=2), axis=1)
        distance[selected] = -1
        selected.append(int(np.argmax(distance)))
    return points[selected]


def load_pocket(structure_data, selection):
    if not isinstance(selection, dict) or set(selection) != {'target', 'structure_id', 'pocket_id'}:
        raise ValueError('Pocket needs target, structure_id and pocket_id')
    target, structure, number = (selection[k] for k in ('target', 'structure_id', 'pocket_id'))
    if not isinstance(target, str) or not isinstance(structure, str) or type(number) is not int or number < 1:
        raise ValueError('Invalid pocket selection')
    if structure_data is None:
        raise ValueError('Verified structure data are required for pocket design')
    try:
        data, pocket = structure_data.pocket(target, structure, number)
        geometry = structure_data.geometry(target, structure)
        sphere_text = structure_data.spheres(target, structure, number)
    except KeyError as exc:
        raise ValueError('Unknown target or structure for pocket design') from exc
    spheres = []
    for line in sphere_text.splitlines():
        if line.startswith(('ATOM  ', 'HETATM')):
            fields = line.split()
            # fpocket PQR records have no chain field: serial/name/residue/number/x/y/z/charge/radius.
            try:
                xyz = [float(line[30:38]), float(line[38:46]), float(line[46:54])]
                radius = float(fields[-1])
            except (ValueError, IndexError) as exc:
                raise ValueError('Invalid pocket sphere coordinates') from exc
            spheres.append(xyz+[radius])
    spheres = np.asarray(spheres, dtype=float)
    if spheres.ndim != 2 or spheres.shape[1] != 4 or not len(spheres) or not np.isfinite(spheres).all() or np.any(spheres[:, 3] <= 0):
        raise ValueError('Invalid or unsupported pocket sphere geometry')
    residues = {r['id']: r for r in geometry['residues']}
    # Water and deposited organic ligands are excluded. Retained elemental ions
    # and common non-organic cofactors remain clash obstacles.
    cofactor_names = {'HEM', 'HEC', 'FES', 'SF4', 'FE2', 'FE', 'ZN', 'MG', 'MN', 'CA', 'NA', 'K', 'CL', 'CU', 'CO', 'NI'}
    atoms = [a for a in geometry['atoms'] if a['element'].upper() not in {'H', 'D'}
             and (residues.get(a['residue_id'], {}).get('polymer') or a['residue_name'] in cofactor_names)]
    xyz = np.asarray([a['xyz'] for a in atoms], dtype=float)
    if not len(atoms) or not np.isfinite(xyz).all():
        raise ValueError('Missing or nonfinite protein geometry')
    # Retain the whole receptor, so larger supported organic compounds do not
    # acquire a hidden distance/atom-count cutoff in their clash calculation.
    radius = _radii([a['element'] for a in atoms])
    profile = []
    for residue in geometry['residues']:
        ids = [i for i, a in enumerate(atoms) if a['residue_id'] == residue['id']]
        if not ids or min(cKDTree(spheres[:, :3]).query(xyz[ids])[0]) > 6.0:
            continue
        profile.append({k: copy.deepcopy(residue.get(k)) for k in (
            'id', 'residue_name', 'author_chain_id', 'author_residue_number',
            'insertion_code', 'selected_altloc', 'canonical_position', 'mapping_status', 'polymer', 'hydropathy',
            'coordinate_matches_canonical', 'construct_substitution', 'canonical_residue', 'canonical_accession')}
            | {'heavy_atom_count': len(ids), 'atom_ids': [atoms[i]['id'] for i in ids]})
    if not profile:
        raise ValueError('Pocket has no nearby receptor residues')
    entry = next(e for e in structure_data.index['structures'] if e['target'] == target and e['structure_id'] == structure)
    provenance = {'selection': selection, 'structure_sha256': data['input_sha256'],
        'geometry_sha256': entry['sha256'], 'pocket_result_sha256': data['artifact_sha256'],
        'alpha_spheres_sha256': pocket['alpha_spheres_pqr_sha256'],
        'geometry_index_sha256': structure_data.index_sha256,
        'mapping_index_sha256': structure_data.mapping_index_sha256,
        'residue_mapping': geometry.get('provenance', {}).get('residue_mapping'),
        'parameters_sha256': _digest(PARAMETERS)}
    return {'atoms': atoms, 'xyz': xyz, 'radii': radius, 'spheres': spheres,
            'profile': profile, 'residues': residues, 'provenance': provenance}


def geometry_checks(molecule, conformer_id):
    xyz = np.asarray(molecule.GetConformer(conformer_id).GetPositions())
    checks = {'finite_coordinates': bool(np.isfinite(xyz).all()), 'bond_lengths': True,
              'aromatic_planarity': True, 'identity_and_stereochemistry': False}
    if not checks['finite_coordinates']:
        return checks
    for bond in molecule.GetBonds():
        distance = np.linalg.norm(xyz[bond.GetBeginAtomIdx()]-xyz[bond.GetEndAtomIdx()])
        if not 0.65 <= distance <= 2.3:
            checks['bond_lengths'] = False
    for ring in molecule.GetRingInfo().AtomRings():
        if len(ring) < 4 or not all(molecule.GetAtomWithIdx(i).GetIsAromatic() for i in ring):
            continue
        points = xyz[list(ring)]; centered = points-points.mean(axis=0)
        _, _, normal = np.linalg.svd(centered)
        if np.max(np.abs(centered@normal[-1])) > 0.15:
            checks['aromatic_planarity'] = False
    original = Chem.MolToSmiles(Chem.RemoveHs(molecule), isomericSmiles=True)
    copy_molecule = Chem.Mol(molecule)
    Chem.AssignStereochemistryFrom3D(copy_molecule, conformer_id, replaceExistingTags=True)
    checks['identity_and_stereochemistry'] = Chem.MolToSmiles(Chem.RemoveHs(copy_molecule), isomericSmiles=True) == original
    return checks


def _measure(poses, radii, context):
    protein, protein_radii = context['xyz'], context['radii']
    spheres = context['spheres']
    results = []
    per_pose = max(1, len(radii)*(len(protein)+len(spheres))*96)
    start = 0
    while start < len(poses):
        # Reserve four working-copy estimates per item; size follows actual
        # available headroom and can shrink between batches.
        count = batch_size(per_pose*4, len(poses)-start)
        checkpoint(per_pose*count)
        batch = poses[start:start+count]
        distances = np.linalg.norm(batch[:, :, None]-protein[None, None], axis=-1)
        ratio = distances/(radii[None, :, None]+protein_radii[None, None])
        minimum = ratio.min(axis=(1, 2))
        severe = (ratio < PARAMETERS['minimum_vdw_distance_ratio']).sum(axis=(1, 2))
        sphere_distance = np.linalg.norm(batch[:, :, None]-spheres[None, None, :, :3], axis=-1)
        contained = np.any(sphere_distance+radii[None, :, None] <= spheres[None, None, :, 3]+PARAMETERS['containment_radius_tolerance_angstrom'], axis=2).mean(axis=1)
        contacts = (distances < PARAMETERS['contact_cutoff_angstrom']).any(axis=1).sum(axis=1)
        for i in range(len(batch)):
            passed = bool(severe[i] == 0 and contained[i] >= PARAMETERS['minimum_contained_atom_fraction'])
            # Feasibility first, then containment and clearance. Contact count is
            # reported but is not optimized: otherwise large molecules gain bias.
            rank = (passed, -int(severe[i]), float(contained[i]), min(float(minimum[i]), 1.0))
            results.append((rank, {'severe_clash_atom_pairs': int(severe[i]),
                'minimum_vdw_distance_ratio': float(minimum[i]),
                'contained_heavy_atom_fraction': float(contained[i]),
                'receptor_heavy_atoms_within_4_5_angstrom': int(contacts[i]), 'passed': passed}))
        start += count
    return results


def screen_candidate(candidate, context, progress=None):
    molecule = Chem.MolFromSmiles(candidate['smiles'])
    if molecule is None or any(a.GetAtomicNum() not in {6, 7, 8, 9, 15, 16, 17, 35, 53} for a in molecule.GetAtoms()) or any(a.GetNumRadicalElectrons() for a in molecule.GetAtoms()):
        return {'status': 'unsupported', 'reason': 'Bounded organic, closed-shell heavy-atom chemistry only'}
    molecule = Chem.AddHs(molecule)
    plan = checkpoint(max(1, molecule.GetNumAtoms()**2*8*20))
    threads = min(PARAMETERS['conformers'], plan['threads'])
    settings = AllChem.ETKDGv3(); settings.randomSeed = PARAMETERS['seed']; settings.numThreads = threads
    settings.enforceChirality = True
    try:
        ids = list(AllChem.EmbedMultipleConfs(molecule, numConfs=PARAMETERS['conformers'], params=settings))
    except (RuntimeError, ValueError):
        return {'status': 'rejected', 'reason': 'Conformer embedding failed for this chemistry', 'placements_tested': 0}
    if not ids:
        return {'status': 'rejected', 'reason': 'No conformer embedded', 'placements_tested': 0}
    method = 'MMFF94' if AllChem.MMFFHasAllMoleculeParams(molecule) else 'UFF'
    try:
        energies = AllChem.MMFFOptimizeMoleculeConfs(molecule, numThreads=threads, maxIters=500) if method == 'MMFF94' else AllChem.UFFOptimizeMoleculeConfs(molecule, numThreads=threads, maxIters=500)
    except (RuntimeError, ValueError):
        return {'status': 'unsupported', 'reason': 'No supported force-field parameters'}
    minimum = min(e for status, e in energies if math.isfinite(e)) if any(math.isfinite(e) for _, e in energies) else None
    heavy = Chem.RemoveHs(molecule); radii = _radii([a.GetSymbol() for a in heavy.GetAtoms()])
    rotations = _rotations(); centers = _centers(context['spheres'][:, :3], PARAMETERS['translation_centers'])
    best = None; tested = 0; conformer_reports = []
    for cid, (status, energy) in zip(ids, energies):
        checkpoint()
        if progress: progress({'phase':'placing_conformer','conformer':cid+1,'conformer_count':len(ids)})
        checks = geometry_checks(molecule, cid)
        valid = status == 0 and math.isfinite(energy) and minimum is not None and energy-minimum <= PARAMETERS['maximum_conformer_energy_above_sample_minimum_kcal_mol'] and all(checks.values())
        conformer_reports.append({'id': cid, 'optimization_converged': status == 0, 'force_field': method,
            'isolated_energy_kcal_mol': float(energy) if math.isfinite(energy) else None,
            'energy_above_sample_minimum_kcal_mol': float(energy-minimum) if minimum is not None and math.isfinite(energy) else None,
            'checks': checks, 'valid': valid})
        if not valid:
            continue
        xyz = np.asarray(heavy.GetConformer(cid).GetPositions()); xyz -= xyz.mean(axis=0)
        poses = (xyz[None]@rotations[:, :, :]).reshape(24, 1, len(xyz), 3)+centers[None, :, None]
        poses = poses.reshape(-1, len(xyz), 3)
        measured = _measure(poses, radii, context)
        tested += len(poses)
        for pose, (rank, measurement) in zip(poses, measured):
            if best is None or rank > best[0]:
                best = (rank, pose.copy(), measurement, cid)
    if best is None:
        return {'status': 'rejected', 'reason': 'No converged chemically consistent conformer',
            'conformers': conformer_reports, 'placements_tested': tested}
    _, xyz, measurement, cid = best
    result_mol = Chem.Mol(heavy)
    conformer = Chem.Conformer(result_mol.GetNumAtoms())
    for i, point in enumerate(xyz):
        conformer.SetAtomPosition(i, point.tolist())
    result_mol.RemoveAllConformers(); result_mol.AddConformer(conformer)
    contacts = []
    distances = np.linalg.norm(xyz[:, None]-context['xyz'][None], axis=-1)
    for residue in context['profile']:
        indices = [i for i, a in enumerate(context['atoms']) if a['residue_id'] == residue['id']]
        d = distances[:, indices]; minimum_distance = float(d.min())
        polar = [(li, pi) for li, atom in enumerate(result_mol.GetAtoms()) if atom.GetSymbol() in {'N', 'O', 'S'}
                 for pi in indices if context['atoms'][pi]['element'] in {'N', 'O', 'S'} and distances[li, pi] <= PARAMETERS['polar_proximity_cutoff_angstrom']]
        contacts.append({k: residue[k] for k in ('id', 'residue_name', 'author_chain_id', 'author_residue_number', 'insertion_code', 'selected_altloc', 'canonical_position', 'mapping_status')}
            | {'minimum_distance_angstrom': minimum_distance, 'contact_atom_pairs': int((d <= PARAMETERS['contact_cutoff_angstrom']).sum()),
               'polar_proximity_atom_pairs': len(polar), 'within_contact_cutoff': minimum_distance <= PARAMETERS['contact_cutoff_angstrom']})
    return {'status': 'accepted' if measurement['passed'] else 'rejected',
        'reason': 'Passed declared geometry screen' if measurement['passed'] else 'No sampled placement passed containment and steric gates',
        'placements_tested': tested, 'conformers': conformer_reports, 'selected_conformer': cid,
        'screening': measurement, 'atom_coordinates_angstrom': [
            {'atom_index': i, 'element': atom.GetSymbol(), 'xyz': xyz[i].tolist()}
            for i, atom in enumerate(result_mol.GetAtoms())],
        'sdf': Chem.MolToMolBlock(result_mol)+'\n$$$$\n', 'residue_contacts': contacts,
        'pose_sha256': _digest({'smiles': candidate['smiles'], 'xyz': xyz.tolist()})}


def condition_candidates(result, structure_data, selection, progress=None):
    context = load_pocket(structure_data, selection)
    for index, candidate in enumerate(result['candidates']):
        checkpoint()
        def report(detail):
            if progress:progress({'candidate':index+1,'candidate_count':len(result['candidates']),'completed_candidates':index,**detail})
        report({'phase':'generating_conformers'})
        candidate['pocket_pose'] = screen_candidate(candidate, context, report)
        if progress:progress({'phase':'candidate_complete','candidate':index+1,'candidate_count':len(result['candidates']),'completed_candidates':index+1})
    result['pocket_design'] = {'method': PARAMETERS['version'], 'parameters': copy.deepcopy(PARAMETERS),
        'provenance': context['provenance'], 'pocket_residue_profile': context['profile'],
        'counts': {status: sum(c['pocket_pose']['status'] == status for c in result['candidates'])
                   for status in ('accepted', 'rejected', 'unsupported')},
        'limitations': LIMITATIONS, 'candidate_policy': 'All original chemical candidates retained; only accepted poses pass the declared geometry filter.'}
    return result
