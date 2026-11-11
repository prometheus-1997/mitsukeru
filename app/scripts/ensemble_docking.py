"""Reference-free ensemble sampling and frame-aware pose ranking (research pipeline)."""
import argparse
import hashlib
import io
import json
import math
from pathlib import Path
import sys

import numpy as np
from rdkit import Chem
from rdkit.Chem import rdMolAlign

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dock_pocket import dock
from prepare_docking_ligand import prepare
from gnina_rescore import rescore


def identity(mol):
    if mol is None or mol.GetNumConformers() != 1:
        raise ValueError('Missing molecule or coordinates')
    heavy = Chem.RemoveHs(mol)
    if not heavy.GetNumAtoms() or not np.isfinite(heavy.GetConformer().GetPositions()).all():
        raise ValueError('Empty or nonfinite pose')
    return Chem.MolToSmiles(heavy, isomericSmiles=True)


def symmetry_rmsd(a, b, max_matches=100000):
    """No alignment: caller must guarantee a shared receptor coordinate frame."""
    if identity(a) != identity(b):
        raise ValueError('Cannot compare different chemical identities')
    a, b = Chem.RemoveHs(a), Chem.RemoveHs(b)
    matches = b.GetSubstructMatches(a, uniquify=False, useChirality=True, maxMatches=max_matches)
    if len(matches) >= max_matches:
        raise ValueError('Symmetry enumeration exhausted; RMSD is uncertain')
    if not matches:
        raise ValueError('No identity-preserving atom map')
    xyz, other = a.GetConformer().GetPositions(), b.GetConformer().GetPositions()
    return min(float(np.sqrt(np.mean(np.sum((xyz-other[list(m)])**2, axis=1)))) for m in matches)


def receptor_atoms(path):
    """Heavy ATOM/HETATM coordinates; explicit element required, waters excluded."""
    xyz, radii = [], []
    table = Chem.GetPeriodicTable()
    for line in Path(path).read_text().splitlines():
        if not line.startswith(('ATOM  ', 'HETATM')) or line[17:20].strip() in {'HOH', 'WAT', 'DOD'}:
            continue
        element = line[76:78].strip().title()
        if element in {'H', 'D'}:
            continue
        if not element:
            raise ValueError('Receptor PDB needs explicit element columns')
        number = table.GetAtomicNumber(element)
        coords = [float(line[i:i+8]) for i in (30,38,46)]
        if not number or not np.isfinite(coords).all():
            raise ValueError('Invalid receptor atom')
        xyz.append(coords); radii.append(table.GetRvdw(number))
    if not xyz:
        raise ValueError('No receptor heavy atoms')
    return np.asarray(xyz), np.asarray(radii)


def verify_receptor_frame(pdbqt, receptor):
    """Require every docking heavy atom at its scoring-receptor position."""
    found = 0
    for line in Path(pdbqt).read_text().splitlines():
        if not line.startswith(('ATOM  ', 'HETATM')) or line.split()[-1] in {'H','HD','HS'}:
            continue
        xyz = np.array([float(line[i:i+8]) for i in (30,38,46)])
        if not np.isfinite(xyz).all() or np.min(np.linalg.norm(receptor[0]-xyz,axis=1)) > 0.02:
            raise ValueError('Docking and scoring receptor coordinates differ')
        found += 1
    if not found:
        raise ValueError('Empty docking receptor')


def steric_gate(mol, receptor, minimum_ratio=0.55):
    """Severe noncovalent heavy-atom overlap screen, not full pose validity.

    A pose fails if any distance/(sum of elemental van der Waals radii) < 0.55.
    Waters and hydrogens are excluded; covalent ligands require another protocol.
    """
    if not math.isfinite(minimum_ratio) or not 0 < minimum_ratio <= 1:
        raise ValueError('Invalid steric threshold')
    identity(mol)
    heavy = Chem.RemoveHs(mol); table = Chem.GetPeriodicTable()
    xyz = heavy.GetConformer().GetPositions()
    radii = np.array([table.GetRvdw(a.GetAtomicNum()) for a in heavy.GetAtoms()])
    minimum = float('inf')
    for start in range(0, len(receptor[0]), 2048):
        coords, rr = receptor[0][start:start+2048], receptor[1][start:start+2048]
        ratio = np.linalg.norm(xyz[:,None,:]-coords[None,:,:], axis=2)/(radii[:,None]+rr[None,:])
        minimum = min(minimum, float(ratio.min()))
    if not math.isfinite(minimum):
        raise ValueError('Nonfinite steric result')
    return {'passes': minimum >= minimum_ratio, 'minimum_vdw_ratio': minimum}


def rank_and_cluster(rows, molecules, threshold=2.0, shortlist_size=10):
    if not math.isfinite(threshold) or threshold <= 0 or type(shortlist_size) is not int or shortlist_size < 1 or len(rows) != len(molecules):
        raise ValueError('Invalid clustering settings/count')
    for row in rows:
        if not math.isfinite(row['cnn_pose_score']) or not 0 <= row['cnn_pose_score'] <= 1:
            raise ValueError('Invalid CNN score')
    # Energies are deliberately excluded: no cross-state/protonation energy comparison.
    ordered = sorted(range(len(rows)), key=lambda i:(not rows[i]['steric']['passes'], -rows[i]['cnn_pose_score'], rows[i]['pose_id']))
    representatives = []; shortlisted = []
    for rank, i in enumerate(ordered, 1):
        row = rows[i]; row['rank'] = rank
        cluster = None
        for c, j in enumerate(representatives, 1):
            if rows[j]['receptor_id'] == row['receptor_id'] and symmetry_rmsd(molecules[i], molecules[j]) < threshold:
                cluster = c; break
        if cluster is None:
            representatives.append(i); cluster = len(representatives)
            if row['steric']['passes'] and len(shortlisted) < shortlist_size:
                shortlisted.append(row['pose_id'])
        row['cluster_id'] = cluster
    return [rows[i] for i in ordered], shortlisted


def write_sdf(path, molecules):
    with Chem.SDWriter(str(path)) as writer:
        for molecule in molecules:
            writer.write(molecule)


def select_conformers(folder, rows, count, minimum_rmsd=0.5):
    """Energy-first greedy diversity after MMFF, aligned heavy-atom symmetry RMSD."""
    selected, molecules = [], []
    for row in sorted(rows, key=lambda r:(r['mmff_energy'],r['file'])):
        path = Path(folder)/Path(row['file']).with_suffix('.sdf')
        source = list(Chem.SDMolSupplier(str(path),removeHs=False))
        if len(source) != 1:
            raise ValueError('Expected exactly one prepared conformer')
        identity(source[0]); mol = Chem.RemoveHs(source[0])
        diverse = True
        for previous in molecules:
            if identity(mol) != identity(previous):
                raise ValueError('Prepared conformers have different identities')
            matches = previous.GetSubstructMatches(mol,uniquify=False,useChirality=True,maxMatches=100000)
            if not matches or len(matches) >= 100000:
                raise ValueError('Conformer symmetry map missing or exhausted')
            maps = [[(i,j) for i,j in enumerate(match)] for match in matches]
            rmsd = rdMolAlign.GetBestRMS(Chem.Mol(mol),previous,map=maps,maxMatches=100000)
            if rmsd < minimum_rmsd:
                diverse = False; break
        if diverse:
            selected.append(row); molecules.append(mol)
            if len(selected) == count:
                break
    if not selected:
        raise ValueError('No prepared conformer survived selection')
    return selected


def source_snapshot(manifest):
    paths = [Path(__file__)]
    paths.extend(Path(__file__).parent/name for name in
                 ['dock_pocket.py','prepare_docking_ligand.py','gnina_rescore.py'])
    paths.append(Path(__file__).parents[1]/'mitsukeru/resources.py')
    for receptor in manifest['receptors']:
        paths.extend(Path(receptor[key]) for key in ['receptor_pdb','receptor_pdbqt'])
        paths.extend(Path(pocket['path']) for pocket in receptor['pockets'])
    return {str(path.resolve()):hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}


def run(manifest, output):
    from meeko import PDBQTMolecule, RDKitMolCreate
    output = Path(output).resolve(); output.mkdir(parents=True, exist_ok=False)
    manifest = json.loads(json.dumps(manifest,allow_nan=False))
    sources = source_snapshot(manifest)
    protocol = {'manifest':manifest,'source_sha256':sources,'conformer_selection':'energy-first greedy aligned heavy symmetry RMSD >= 0.5 A'}
    (output/'protocol.json').write_text(json.dumps(protocol,indent=2,allow_nan=False))
    expected = Chem.MolFromSmiles(manifest['smiles'])
    if expected is None:
        raise ValueError('Invalid SMILES')
    expected = Chem.MolToSmiles(Chem.RemoveHs(expected), isomericSmiles=True)
    count = manifest.get('conformer_count', 3)
    if type(count) is not int or count < 1:
        raise ValueError('conformer_count must be a positive integer')
    folder = output/'preparation'
    prepare(manifest['smiles'], folder, manifest.get('seed', 20261107))
    report = json.loads((folder/'preparation.json').read_text())
    if report['canonical_smiles'] != expected:
        raise ValueError('Preparation changed chemical identity')
    if any(not math.isfinite(r['mmff_energy']) for r in report['conformers']):
        raise ValueError('Nonfinite preparation energy')
    selected = select_conformers(folder, report['conformers'], count)
    conformers = [folder/row['file'] for row in selected]
    rows, molecules = [], []
    receptor_ids = set()
    for ri, receptor in enumerate(manifest['receptors']):
        rid = receptor['id']
        if not isinstance(rid, str) or rid in receptor_ids:
            raise ValueError('Receptor ids must be unique strings')
        receptor_ids.add(rid)
        folder = output/f'receptor-{ri+1}'; folder.mkdir()
        atoms = receptor_atoms(receptor['receptor_pdb'])
        verify_receptor_frame(receptor['receptor_pdbqt'], atoms)
        local_rows, local_mols = [], []
        pocket_ids = set()
        for pi, pocket in enumerate(receptor['pockets']):
            if pocket['id'] in pocket_ids:
                raise ValueError('Pocket ids must be unique per receptor')
            pocket_ids.add(pocket['id'])
            for ci, conformer in enumerate(conformers):
                arm = folder/f'pocket-{pi+1}-conformer-{ci+1}'
                dock(Path(receptor['receptor_pdbqt']), conformer, Path(pocket['path']), arm,
                     scoring=tuple(manifest.get('scoring', ['vina'])), seed_base=manifest.get('seed',20261107)+ci*1009+pi*100003+ri*1000003,
                     exhaustiveness=manifest.get('exhaustiveness',8), num_modes=manifest.get('num_modes',20))
                report = json.loads((arm/'report.json').read_text())
                for search in report['arms']:
                    sdf, errors = RDKitMolCreate.write_sd_string(PDBQTMolecule.from_file(str(arm/(search['scorer']+'.pdbqt')),skip_typing=True))
                    if errors:
                        raise ValueError('Pose decoding failed: '+str(errors))
                    decoded = list(Chem.ForwardSDMolSupplier(io.BytesIO(sdf.encode()),removeHs=False))
                    if len(decoded) != len(search['scores_in_backend_order']):
                        raise ValueError('Pose decoding dropped outputs')
                    for mi, (mol, energy) in enumerate(zip(decoded, search['scores_in_backend_order']),1):
                        if identity(mol) != expected or not math.isfinite(energy):
                            raise ValueError('Search changed identity or returned nonfinite energy')
                        pid = f'r{ri+1}:p{pi+1}:c{ci+1}:{search["scorer"]}:m{mi}'
                        mol.SetProp('ensemble_pose_id',pid)
                        mol.SetProp('receptor_id',rid); mol.SetProp('frame',rid)
                        mol.SetProp('pocket_id',str(pocket['id'])); mol.SetIntProp('conformer_id',ci+1)
                        local_rows.append({'pose_id':pid,'receptor_id':rid,'pocket_id':pocket['id'],'conformer_id':ci+1,
                            'scorer':search['scorer'],'seed':search['seed'],'backend_mode':mi,'receptor_input_rank':len(local_rows)+1,'raw_energy':energy,
                            'chemical_identity':expected,'frame':rid,'arm_report':str((arm/'report.json').relative_to(output)),
                            'steric':steric_gate(mol,atoms)})
                        local_mols.append(mol)
        if not local_mols:
            raise ValueError('Receptor has no sampled poses')
        batch = folder/'all-poses.sdf'; write_sdf(batch,local_mols)
        scoring = rescore(Path(receptor['receptor_pdb']),batch,folder/'gnina-default',model='default')
        if len(scoring['ranked']) != len(local_rows) or {r['input_rank'] for r in scoring['ranked']} != set(range(1,len(local_rows)+1)):
            raise ValueError('Rescoring dropped or duplicated outputs')
        for score in scoring['ranked']:
            local_rows[score['input_rank']-1]['cnn_pose_score'] = score['cnn_pose_score']
        rows.extend(local_rows); molecules.extend(local_mols)
    if not rows:
        raise ValueError('No receptor arms')
    ranked, shortlist = rank_and_cluster(rows,molecules,manifest.get('cluster_rmsd',2.0),manifest.get('shortlist_size',10))
    byid = {r['pose_id']:m for r,m in zip(rows,molecules)}
    write_sdf(output/'all-poses.sdf',molecules)
    write_sdf(output/'ranked-poses.sdf',[byid[row['pose_id']] for row in ranked])
    write_sdf(output/'shortlist.sdf',[byid[pid] for pid in shortlist])
    if source_snapshot(manifest) != sources:
        raise ValueError('Protocol input or source code changed during execution')
    result = {'source_sha256':sources,'qualified_top_id':shortlist[0] if shortlist else None,'raw_cnn_ranking':[r['pose_id'] for r in sorted(rows,key=lambda r:(-r['cnn_pose_score'],r['pose_id']))],'selected_conformers':selected,'schema':'mitsukeru.ensemble-docking.v1','manifest':manifest,'actual_conformer_count':len(conformers),'ranked':ranked,'shortlist':shortlist,
              'scope':'One specified chemical state; official default GNINA ranking after severe noncovalent overlap screen. No reference pose. Clusters never cross receptor frames. CNN score is not Kd; steric pass is not full physical validity.',
              'implementation_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    (output/'result.json').write_text(json.dumps(result,indent=2,allow_nan=False))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest',type=Path); parser.add_argument('output',type=Path)
    args = parser.parse_args()
    run(json.loads(args.manifest.read_text()),args.output)



