"""Reproducible PDB2PQR/PROPKA preparation and APBS continuum electrostatics.

These are real CPU finite-difference LPBE fields, not residue coloring or binding
energies. All run inputs, charge/radius assignments and solver logs are retained.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import time

import numpy as np

from .structure_geometry import AA, _parse

ROOT = Path(__file__).resolve().parents[1]
SOURCES = [
    {'title': 'APBS: Baker et al. 2001', 'doi': '10.1073/pnas.181342398',
     'url': 'https://doi.org/10.1073/pnas.181342398'},
    {'title': 'PDB2PQR: Dolinsky et al. 2004', 'doi': '10.1093/nar/gkh381',
     'url': 'https://doi.org/10.1093/nar/gkh381'},
    {'title': 'PROPKA3: Olsson et al. 2011', 'doi': '10.1021/ct100578z',
     'url': 'https://doi.org/10.1021/ct100578z'},
    {'title': 'APBS focusing method',
     'url': 'https://apbs.readthedocs.io/en/latest/using/input/old/elec/mg-auto.html'},
    {'title': 'APBS potential units',
     'url': 'https://apbs.readthedocs.io/en/latest/using/input/old/elec/write.html'},
    {'title': 'PDB2PQR protonation and parameter assignment',
     'url': 'https://pdb2pqr.readthedocs.io/en/stable/using/algorithms.html'},
]
CONDITIONS = {
    'pH': 7.4, 'temperature_kelvin': 298.15,
    'solute_relative_permittivity': 2.0, 'solvent_relative_permittivity': 78.54,
    'ions': [{'charge_e': 1, 'concentration_molar': .15, 'radius_angstrom': 2.0},
             {'charge_e': -1, 'concentration_molar': .15, 'radius_angstrom': 2.0}],
    'ionic_strength_molar': .15, 'solvent_probe_radius_angstrom': 1.4,
}
RECIPE = {
    'version': '1.1', 'solver': 'APBS 3.5.0', 'equation': 'linearized Poisson-Boltzmann',
    'method': 'mg-auto focused finite differences', 'boundary_condition': 'single Debye-Huckel on coarse grid; focused fine grid',
    'charge_discretization': 'spl2', 'dielectric_surface': 'smol', 'surface_density': 10,
    'spline_window_angstrom': .3, 'solver_relative_error_tolerance': 1e-6,
    'preparation': 'PDB2PQR 3.7.1 / PROPKA 3.5.1', 'forcefield': 'AMBER',
    'conditions': CONDITIONS, 'requested_grid_spacing_angstrom': 1.0,
    'fine_grid_padding_angstrom_each_side': 12.0,
    'scope': 'standard protein residues in first coordinate model; deterministic dominant alternate conformer',
    'excluded': 'waters, heteroligands, ions, nucleic acids, nonstandard amino acids and residues missing N/CA/C/O backbone; no ligand charge inference',
    'termini': 'charged AMBER termini on observed protein constructs; missing loops are not rebuilt',
    'interpretation': 'Approximate continuum-solvent electrostatic potential of a prepared reference protein. Not a measured property, electrostatic force or binding free energy.',
}


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''):
            h.update(block)
    return h.hexdigest()


def atomic_json(path, value):
    path = Path(path)
    temporary = path.with_suffix('.tmp')
    temporary.write_bytes(_json(value))
    os.replace(temporary, path)


def discover_tools(root=ROOT):
    root = Path(root).resolve()
    pqr = root / 'deployment/electrostatics/pdb2pqr30.exe'
    apbs = root / 'deployment/electrostatics/apbs.exe'
    from .runtime_paths import release_mode
    if (not pqr.is_file() or not apbs.is_file()) and not release_mode(root):
        execution = root.parent / 'execution-2026-11-04'
        pqr = execution / 'envs/electrostatics/Scripts/pdb2pqr30.exe'
        apbs = execution / 'tools/electrostatics/APBS-3.5.0/APBS-3.5.0.Windows/bin/apbs.exe'
    if not pqr.is_file() or not apbs.is_file():
        raise FileNotFoundError('Optional local electrostatics recomputation tools are not packaged; precomputed verified maps remain available')
    return pqr, apbs


def prepare_protein_input(source, destination):
    """Write selected standard protein atoms with their actual source coordinates."""
    selected, missing, model_number, discarded = _parse(Path(source).read_text(encoding='ascii', errors='replace'))
    lines, identities, exclusions, xyz = [], [], [], []
    serial, previous_chain = 0, None
    for (chain, number, insertion, name, polymer), atoms, conformer in selected:
        if not polymer or name not in AA or name == 'MSE' or not {'N','CA','C','O'}.issubset({a['name'] for a in atoms}):
            exclusions.append({'author_chain_id': chain, 'author_residue_number': number,
                               'insertion_code': insertion, 'residue_name': name,
                               'reason': 'nonstandard residue or incomplete source N/CA/C/O backbone; excluded without coordinate invention'})
            continue
        if previous_chain is not None and chain != previous_chain:
            lines.append('TER')
        previous_chain = chain
        identities.append({'author_chain_id': chain, 'author_residue_number': number,
                           'insertion_code': insertion, 'residue_name': name})
        for atom in atoms:
            if atom['element'] in ('H', 'D'):
                continue  # PROPKA/PDB2PQR regenerates hydrogens for chosen pH.
            serial += 1
            name_field = f' {atom["name"]:<3}' if len(atom['name']) < 4 else atom['name'][:4]
            x, y, z = atom['xyz']
            lines.append(f'ATOM  {serial:5d} {name_field} {name:3} {chain:1}{number:4d}{insertion:1}   '
                         f'{x:8.3f}{y:8.3f}{z:8.3f}{atom["occupancy"]:6.2f}{atom["b_factor"]:6.2f}          {atom["element"]:>2}')
            xyz.append(atom['xyz'])
    if not identities:
        raise ValueError('No supported protein residues for electrostatic preparation')
    lines.extend(['TER', 'END'])
    Path(destination).write_text('\n'.join(lines)+'\n', encoding='ascii')
    return {'input_heavy_atom_count': serial, 'input_residue_count': len(identities),
            'included_residues': identities, 'excluded_residues': exclusions,
            'source_model_number': model_number, 'discarded_alternate_atoms': discarded,
            'missing_residues_not_rebuilt': missing, 'source_xyz': xyz}


def read_pqr(path):
    atoms = []
    for line in Path(path).read_text().splitlines():
        fields = line.split()
        if not fields or fields[0] not in ('ATOM', 'HETATM'):
            continue
        if len(fields) not in (10, 11):
            raise ValueError('PQR must have whitespace-delimited atom identity, coordinates, charge and radius')
        values = [float(value) for value in fields[-5:]]
        # AMBER assigns zero radii to certain polar H atoms (e.g. Ser HG).
        # Preserve those actual force-field parameters, never invent a radius.
        if (not all(math.isfinite(value) for value in values) or values[-1] < 0
                or values[-1] == 0 and not fields[2].startswith('H')):
            raise ValueError('PQR charge/coordinates must be finite; heavy-atom radii must be positive')
        chain = fields[4] if len(fields) == 11 else ''
        residue_id = fields[-6]
        # PDB2PQR's whitespace mode still emits A1003 for four-digit IDs.
        joined = re.fullmatch(r'([A-Za-z_])(-?\d+[A-Za-z]?)', residue_id) if len(fields) == 10 else None
        if joined:
            chain, residue_id = joined.groups()
        atoms.append({'name': fields[2], 'residue_name': fields[3],
                      'author_chain_id': chain,
                      'author_residue_id': residue_id, 'xyz': values[:3],
                      'charge_e': values[3], 'radius_angstrom': values[4]})
    if not atoms:
        raise ValueError('PQR has no parameterized atoms')
    return atoms


def choose_grid(xyz, available_bytes=None, spacing=1.0):
    """Choose valid multigrid dimensions; coarsen only for measured RAM pressure."""
    coordinates = np.asarray(xyz, dtype=float)
    if coordinates.ndim != 2 or coordinates.shape[1] != 3 or not np.isfinite(coordinates).all():
        raise ValueError('Grid requires finite xyz coordinates')
    extent = coordinates.max(axis=0) - coordinates.min(axis=0)
    fine_lengths = np.maximum(extent + 24., 32.)
    requested = float(spacing)
    if not math.isfinite(requested) or requested <= 0:
        raise ValueError('Grid spacing must be positive')
    # APBS psize uses about 200 bytes/gridpoint; reserve an additional 50%.
    from .resources import machine_snapshot,resource_plan,ResourceUnavailable
    if available_bytes is None:available_bytes=machine_snapshot()['additional_memory_headroom_bytes']
    if type(available_bytes) not in (int,float) or not math.isfinite(available_bytes) or available_bytes<0:raise ValueError('Available memory must be a finite nonnegative byte estimate')
    budget = int(available_bytes*.5)
    if 33**3*300>budget:raise ResourceUnavailable('Current memory headroom cannot hold the smallest valid APBS grid')
    while True:
        dimensions = np.maximum(33, np.ceil(fine_lengths/requested/32).astype(int)*32+1)
        estimate = int(np.prod(dimensions))*300
        if estimate <= budget:
            break
        requested *= 1.12
    return {'dimensions': dimensions.tolist(), 'fine_lengths_angstrom': fine_lengths.tolist(),
            'coarse_lengths_angstrom': np.maximum(extent*1.7, fine_lengths+24.).tolist(),
            'center_angstrom': ((coordinates.max(axis=0)+coordinates.min(axis=0))/2).tolist(),
            'spacing_angstrom': (fine_lengths/(dimensions-1)).tolist(),
            'requested_spacing_angstrom': spacing, 'estimated_peak_bytes': estimate,
            'available_memory_bytes_at_start': available_bytes, 'memory_budget_bytes': budget,
            'resolution_adapted_for_memory': requested > spacing,
            'selected_native_threads': resource_plan()['threads'], 'execution': 'sequential structures with native threads selected from machine affinity and quota; solver-stage parallelism may vary'}


def apbs_input(grid, pqr_name='protein.pqr', potential_stem='potential', conditions=None):
    c = conditions or CONDITIONS
    vector = lambda key: ' '.join(f'{value:.6f}' for value in grid[key])
    ions = '\n'.join(f'    ion charge {i["charge_e"]} conc {i["concentration_molar"]} radius {i["radius_angstrom"]}' for i in c['ions'])
    return f'''read
    mol pqr {pqr_name}
end
elec name protein-potential
    mg-auto
    dime {' '.join(str(n) for n in grid['dimensions'])}
    cglen {vector('coarse_lengths_angstrom')}
    fglen {vector('fine_lengths_angstrom')}
    cgcent {vector('center_angstrom')}
    fgcent {vector('center_angstrom')}
    mol 1
    lpbe
    bcfl sdh
{ions}
    pdie {c['solute_relative_permittivity']}
    sdie {c['solvent_relative_permittivity']}
    chgm spl2
    srfm smol
    srad {c['solvent_probe_radius_angstrom']}
    swin 0.3
    sdens 10.0
    temp {c['temperature_kelvin']}
    etol 1.0e-6
    calcenergy no
    calcforce no
    write pot dx {potential_stem}
end
quit
'''


def read_dx(path):
    """Read and validate a regular scalar OpenDX field (z index varies fastest)."""
    dimensions, origin, deltas, data, count = None, None, [], [], None
    reading = False
    for line in Path(path).read_text().splitlines():
        parts = line.split()
        if not parts or parts[0].startswith('#'):
            continue
        if 'gridpositions' in parts and 'counts' in parts:
            at = parts.index('counts')
            dimensions = tuple(int(v) for v in parts[at+1:at+4])
        elif parts[0] == 'origin':
            origin = [float(v) for v in parts[1:4]]
        elif parts[0] == 'delta':
            deltas.append([float(v) for v in parts[1:4]])
        elif 'items' in parts and 'data' in parts:
            count = int(parts[parts.index('items')+1])
            reading = True
        elif reading and len(data) < count:
            data.extend(float(v) for v in parts[:count-len(data)])
    if not dimensions or min(dimensions)<2 or origin is None or len(deltas) != 3 or count != math.prod(dimensions) or len(data) != count:
        raise ValueError('Incomplete regular scalar OpenDX field')
    array = np.asarray(data, dtype=np.float64).reshape(dimensions)
    if not np.isfinite(array).all() or not np.isfinite(origin).all() or not np.isfinite(deltas).all() or abs(np.linalg.det(np.array(deltas)))<1e-15:
        raise ValueError('Nonfinite OpenDX field')
    return {'dimensions': list(dimensions), 'origin_angstrom': origin,
            'deltas_angstrom': deltas, 'values': array,
            'statistics': {'min': float(array.min()), 'max': float(array.max()),
                           'mean': float(array.mean()), 'standard_deviation': float(array.std()),
                           'negative_grid_points': int((array < 0).sum()), 'positive_grid_points': int((array > 0).sum())}}


def sample_dx(field, xyz):
    """Trilinear interpolation in Angstrom coordinates; outside domain is rejected."""
    point = np.asarray(xyz, dtype=float)
    if point.shape != (3,) or not np.isfinite(point).all():
        raise ValueError('Sample coordinate must be three finite numbers')
    matrix = np.asarray(field['deltas_angstrom']).T
    index = np.linalg.solve(matrix, point-np.asarray(field['origin_angstrom']))
    dimensions = np.asarray(field['dimensions'])
    if np.any(index < -1e-7) or np.any(index > dimensions-1+1e-7):
        raise ValueError('Sample is outside potential grid')
    index = np.clip(index, 0, dimensions-1)
    low = np.minimum(np.floor(index).astype(int), dimensions-2)
    fraction = index-low
    value = 0.
    for x in (0, 1):
        for y in (0, 1):
            for z in (0, 1):
                offset = np.array([x, y, z])
                weight = np.prod(np.where(offset, fraction, 1-fraction))
                value += float(field['values'][tuple(low+offset)])*weight
    return float(value)


def _run(command, directory, log_name):
    env = os.environ.copy()
    env.update({'TMP': str(directory), 'TEMP': str(directory), 'TMPDIR': str(directory),
                **__import__('mitsukeru.resources',fromlist=['environment']).environment(__import__('mitsukeru.resources',fromlist=['resource_plan']).resource_plan())})
    with (directory/log_name).open('wb') as log:
        completed = subprocess.run([str(c) for c in command], cwd=directory, env=env, stdout=log, stderr=subprocess.STDOUT,
                                   creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    if completed.returncode:
        raise RuntimeError(f'{Path(command[0]).name} exited {completed.returncode}; inspect {log_name}')


def _validate_preparation(preparation, atoms, log):
    output_ids = {(a['author_chain_id'], a['author_residue_id']) for a in atoms}
    missing = [r for r in preparation['included_residues'] if (r['author_chain_id'], str(r['author_residue_number'])+r['insertion_code']) not in output_ids]
    if missing:
        raise ValueError(f'Charge preparation omitted {len(missing)} supported protein residues')
    total = sum(a['charge_e'] for a in atoms)
    if abs(total-round(total)) > .05:
        raise ValueError(f'Prepared protein charge is nonintegral ({total:.4f} e), indicating incomplete parameter assignment')
    errors = [line for line in log.splitlines() if 'unable to assign' in line.lower() or 'unable to find' in line.lower() and 'forcefield' in line.lower()]
    if errors:
        raise ValueError('PDB2PQR reported atoms without charge/radius assignments')
    return {'parameterized_atom_count': len(atoms), 'hydrogen_atom_count': sum(a['name'].startswith('H') for a in atoms),
            'net_charge_e': total, 'minimum_radius_angstrom': min(a['radius_angstrom'] for a in atoms),
            'maximum_radius_angstrom': max(a['radius_angstrom'] for a in atoms),
            'zero_radius_polar_hydrogen_count': sum(a['radius_angstrom'] == 0 for a in atoms),
            'all_included_residue_identities_present': True,
            'warnings': [line for line in log.splitlines() if 'WARNING' in line]}


def compute_structure(root, target, structure, tools=None):
    root = Path(root).resolve()
    source = (root/structure['path']).resolve()
    if not source.is_relative_to(root) or sha(source) != structure['sha256']:
        raise ValueError('Electrostatics source does not match catalog SHA-256')
    pqr_tool, apbs_tool = tools or discover_tools(root)
    tool_hashes = {'pdb2pqr_executable_sha256': sha(pqr_tool), 'apbs_executable_sha256': sha(apbs_tool)}
    cache_key = hashlib.sha256(_json({'source_sha256': structure['sha256'], 'recipe': RECIPE, 'tools': tool_hashes})).hexdigest()
    directory = root/'data/electrostatics'/cache_key
    directory.mkdir(parents=True, exist_ok=True)
    metadata_path = directory/'metadata.json'
    if metadata_path.is_file():
        existing = json.loads(metadata_path.read_bytes())
        if all((root/a['path']).is_file() and sha(root/a['path']) == a['sha256'] for a in existing['artifacts'].values()):
            return existing
    started = time.time()
    preparation = prepare_protein_input(source, directory/'source-protein.pdb')
    command = [pqr_tool, '--ff=AMBER', '--titration-state-method=propka', '--with-ph=7.4',
               '--keep-chain', '--drop-water', '--whitespace', '--pdb-output=protein.pdb',
               'source-protein.pdb', 'protein.pqr']
    _run(command, directory, 'preparation.log')
    atoms = read_pqr(directory/'protein.pqr')
    preparation.update(_validate_preparation(preparation, atoms, (directory/'preparation.log').read_text(errors='replace')))
    preparation.pop('source_xyz')
    # Let choose_grid use the process's host/cgroup-aware additional headroom.
    # Passing psutil host availability here would bypass a container limit.
    grid = choose_grid([a['xyz'] for a in atoms])
    (directory/'apbs.in').write_text(apbs_input(grid), encoding='ascii')
    _run([apbs_tool, 'apbs.in'], directory, 'apbs.log')
    field = read_dx(directory/'potential.dx')
    log = (directory/'apbs.log').read_text(errors='replace')
    if any(word in log.lower() for word in ['error while', 'not converged', 'exceeded max', 'failed to converge']):
        raise ValueError('APBS did not report a valid converged solution; inspect apbs.log')
    artifacts = {}
    for name, filename in [('potential', 'potential.dx'), ('charges', 'protein.pqr'), ('prepared_structure', 'protein.pdb'),
                           ('preparation_log', 'preparation.log'), ('solver_log', 'apbs.log'),
                           ('solver_input', 'apbs.in'), ('prepared_input', 'source-protein.pdb')]:
        path = directory/filename
        artifacts[name] = {'path': path.relative_to(root).as_posix(), 'sha256': sha(path), 'bytes': path.stat().st_size}
    for path in directory.glob('*.pka'):
        artifacts['protonation_report'] = {'path': path.relative_to(root).as_posix(), 'sha256': sha(path), 'bytes': path.stat().st_size}
    metadata = {'schema_version': '1.0', 'status': 'complete', 'target': target['symbol'],
                'structure_id': structure.get('id') or target['accession']+'-AF', 'cache_key': cache_key,
                'method': RECIPE, 'conditions': CONDITIONS, 'potential_units': 'kBT/e',
                'millivolts_per_unit': 1.380649e-23*CONDITIONS['temperature_kelvin']/1.602176634e-19*1000,
                'display_domain': [-5., 5.], 'display_colors': ['#b2182b', '#ffffff', '#2166ac'],
                'display_interpretation': 'Red negative, white zero, blue positive. Display clipped at -5/+5 kBT/e; field values are not clipped.',
                'source': {'path': structure['path'], 'sha256': structure['sha256'], 'url': structure['source_url']},
                'preparation': preparation, 'grid': grid,
                'field': {key: value for key, value in field.items() if key != 'values'},
                'artifacts': artifacts, 'tools': tool_hashes, 'sources': SOURCES,
                'elapsed_seconds': time.time()-started,
                'limitations': ['Linear PB and continuum solvent are approximations; pH-dependent charge assignments are modeled.',
                                'Only the observed standard protein construct is parameterized. Ligands, ions, waters and nonstandard residues are omitted.',
                                'Missing loops are not reconstructed. Charged construct termini can affect nearby potential.',
                                'Surface color samples this prepared-reference field in the original coordinate frame; it is not a variant remodel or affinity prediction.']}
    atomic_json(metadata_path, metadata)
    return metadata


def build_cache(root=ROOT, only=None):
    root = Path(root).resolve()
    catalog = json.loads((root/'data/targets/catalog.json').read_bytes())
    output = root/'data/electrostatics'
    output.mkdir(parents=True, exist_ok=True)
    index_path = output/'index.json'
    index = json.loads(index_path.read_bytes()) if index_path.is_file() else {'schema_version': '1.0', 'structures': []}
    entries = {(entry['target'], entry['structure_id']): entry for entry in index['structures']}
    tools = discover_tools(root)
    for target in catalog['targets']:
        for structure in target['structures']:
            sid = structure.get('id') or target['accession']+'-AF'
            if only and sid not in only:
                continue
            entry = {'target': target['symbol'], 'structure_id': sid, 'source_sha256': structure['sha256']}
            try:
                print(f'Computing electrostatics {target["symbol"]} {sid}', flush=True)
                metadata = compute_structure(root, target, structure, tools)
                path = output/metadata['cache_key']/'metadata.json'
                entry.update({'status': 'complete', 'path': path.relative_to(root).as_posix(), 'sha256': sha(path),
                              'potential_path': metadata['artifacts']['potential']['path'],
                              'potential_sha256': metadata['artifacts']['potential']['sha256'],
                              'grid_dimensions': metadata['field']['dimensions'], 'elapsed_seconds': metadata['elapsed_seconds']})
            except Exception as exc:
                entry.update({'status': 'failed', 'error': str(exc)})
                print(f'FAILED {sid}: {exc}', flush=True)
            entries[(target['symbol'], sid)] = entry
            index.update({'recipe': RECIPE, 'structures': list(entries.values()), 'updated_at_unix': time.time()})
            atomic_json(index_path, index)
    return index


class ElectrostaticsData:
    """Allowlisted source-bound metadata/grid access for the local HTTP service."""
    def __init__(self, root=ROOT):
        self.root = Path(root).resolve()

    def _entry(self, target, structure_id):
        index_path = self.root/'data/electrostatics/index.json'
        if not index_path.is_file():
            return None
        index = json.loads(index_path.read_bytes())
        return next((e for e in index['structures'] if e['target'] == target and e['structure_id'] == structure_id), None)

    def metadata(self, target, structure_id):
        entry = self._entry(target, structure_id)
        if not entry or entry['status'] != 'complete':
            return {'status': entry['status'] if entry else 'unavailable', 'target': target, 'structure_id': structure_id,
                    'error': entry.get('error') if entry else 'No completed electrostatic calculation for this structure',
                    'method': RECIPE, 'sources': SOURCES}
        path = self._checked_path(entry['path'])
        if sha(path) != entry['sha256']:
            raise ValueError('Electrostatic metadata integrity check failed')
        value = json.loads(path.read_bytes())
        catalog = json.loads((self.root/'data/targets/catalog.json').read_bytes())
        target_row = next((t for t in catalog['targets'] if t['symbol'] == target), None)
        structure = next((s for s in target_row['structures'] if (s.get('id') or target_row['accession']+'-AF') == structure_id), None) if target_row else None
        if not structure or structure['sha256'] != value['source']['sha256'] or entry['source_sha256']!=structure['sha256']:
            raise ValueError('Electrostatic source no longer matches target catalog')
        source=(self.root/structure['path']).resolve()
        if not source.is_relative_to(self.root) or not source.is_file() or sha(source)!=structure['sha256']:raise ValueError('Electrostatic source coordinates changed')
        if value.get('target')!=target or value.get('structure_id')!=structure_id or value.get('potential_units')!='kBT/e' or value['source']['path']!=structure['path']:raise ValueError('Electrostatic target identity or units mismatch')
        if value['artifacts']['potential']['path']!=entry['potential_path'] or value['artifacts']['potential']['sha256']!=entry['potential_sha256']:raise ValueError('Electrostatic volume metadata mismatch')
        return value

    def _checked_path(self, relative):
        path = (self.root/relative).resolve()
        if not path.is_relative_to(self.root/'data/electrostatics') or not path.is_file():
            raise ValueError('Invalid electrostatics artifact path')
        return path

    def potential_path(self, target, structure_id):
        value = self.metadata(target, structure_id)
        if value['status'] != 'complete':
            raise FileNotFoundError('Electrostatic potential is not available')
        artifact = value['artifacts']['potential']
        path = self._checked_path(artifact['path'])
        if sha(path) != artifact['sha256']:
            raise ValueError('Electrostatic grid integrity check failed')
        return path


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--only', nargs='*')
    args = parser.parse_args()
    index = build_cache(ROOT, args.only)
    print(json.dumps({'complete': sum(e['status'] == 'complete' for e in index['structures']),
                      'failed': sum(e['status'] == 'failed' for e in index['structures'])}))
