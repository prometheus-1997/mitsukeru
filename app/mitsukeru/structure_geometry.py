"""Coordinate-derived structure context; never a force or binding calculation.

PDB author identifiers are preserved. Experimental entity-to-UniProt alignments
do not establish coordinate-residue mappings and are deliberately not expanded.
"""
from __future__ import annotations

import hashlib
import json
import math
import numbers
import os
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

AA = dict(zip(
    'ALA ARG ASN ASP CYS GLN GLU GLY HIS ILE LEU LYS MET PHE PRO SER THR TRP TYR VAL'.split(),
    'ARNDCQEGHILKMFPSTWYV'))
AA['MSE'] = 'M'
# Kyte & Doolittle (1982), J Mol Biol 157:105-132, doi:10.1016/0022-2836(82)90515-0.
HYDROPATHY = dict(zip('IVLFCMAGTSWYPHEQDNKR',
                     [4.5, 4.2, 3.8, 2.8, 2.5, 1.9, 1.8, -.4, -.7, -.8,
                      -.9, -1.3, -1.6, -3.2, -3.5, -3.5, -3.5, -3.5, -3.9, -4.5]))
RECIPE = {
    'version': '3.1', 'model': 'first coordinate model only',
    'alternate_conformation': 'shared blank atoms; highest mean occupancy residue conformer; ties A then lexical',
    'contact': 'all unordered distinct polymer CA pairs at distance <= 8 angstrom, including sequence neighbors',
    'contact_cutoff_angstrom': 8.0,
    'mapping': 'verified AlphaFold direct numbering or explicit independently verified residue mappings only',
    'hydropathy': 'Kyte-Doolittle 1982 residue scale, dimensionless; not electrostatics',
}


def _xyz(value):
    if isinstance(value, (str, bytes, dict)):
        raise ValueError('Coordinates must contain exactly three finite numbers')
    try:
        values = list(value)
    except TypeError as exc:
        raise ValueError('Coordinates must contain exactly three finite numbers') from exc
    if len(values) != 3 or any(isinstance(v, bool) or not isinstance(v, numbers.Real) for v in values):
        raise ValueError('Coordinates must contain exactly three finite numbers')
    result = tuple(float(v) for v in values)
    if not all(math.isfinite(v) for v in result):
        raise ValueError('Coordinates must be finite')
    return result


def distance_angstrom(a, b):
    """Euclidean distance between two finite Cartesian Angstrom coordinates."""
    result = math.dist(_xyz(a), _xyz(b))
    if not math.isfinite(result):
        raise ValueError('Distance exceeds finite numeric range')
    return result


def angle_degrees(a, vertex, c):
    """Angle a-vertex-c; coincident points have no defined angle."""
    a, b, c = _xyz(a), _xyz(vertex), _xyz(c)
    u, v = tuple(x-y for x, y in zip(a, b)), tuple(x-y for x, y in zip(c, b))
    if not all(math.isfinite(x) for x in (*u, *v)):
        raise ValueError('Angle vector exceeds finite numeric range')
    su, sv = max(map(abs, u)), max(map(abs, v))
    if not su or not sv:
        raise ValueError('Angle is undefined for coincident points')
    # Scale before normalizing so even very large finite vectors remain safe.
    u, v = tuple(x/su for x in u), tuple(x/sv for x in v)
    nu, nv = math.hypot(*u), math.hypot(*v)
    cosine = sum((x/nu)*(y/nv) for x, y in zip(u, v))
    return math.degrees(math.acos(max(-1., min(1., cosine))))


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')


def _residue_id(chain, number, icode, resname, polymer):
    return f'{"polymer" if polymer else "hetero"}:{chain or "_"}:{number}:{icode or "_"}:{resname}'


def _parse(text):
    groups = defaultdict(list)
    missing, model_number, in_model, explicit_model = [], 1, True, False
    for line_number, line in enumerate(text.splitlines(), 1):
        record = line[:6].strip()
        if record == 'MODEL':
            if explicit_model:
                break
            explicit_model, in_model = True, True
            try:
                model_number = int(line[10:14])
            except ValueError:
                model_number = 1
        if record == 'ENDMDL' and in_model:
            break
        if line.startswith('REMARK 465') and len(line) >= 27:
            try:
                number = int(line[21:26])
                name = line[15:18].strip()
                if name in AA:
                    missing.append({'author_chain_id': line[19:20].strip(),
                                    'author_residue_number': number,
                                    'insertion_code': line[26:27].strip(),
                                    'residue_name': name, 'source': 'PDB REMARK 465'})
            except ValueError:
                pass
        if record not in ('ATOM', 'HETATM') or not in_model:
            continue
        try:
            atom_name, altloc, resname = line[12:16].strip(), line[16:17].strip(), line[17:20].strip()
            chain, number, icode = line[21:22].strip(), int(line[22:26]), line[26:27].strip()
            xyz = _xyz([float(line[30:38]), float(line[38:46]), float(line[46:54])])
            occupancy = float(line[54:60].strip() or '0')
            b_factor = float(line[60:66].strip() or '0')
            serial = int(line[6:11])
            if not math.isfinite(occupancy) or not math.isfinite(b_factor):
                raise ValueError('Nonfinite occupancy/B factor')
        except (ValueError, TypeError) as exc:
            raise ValueError(f'Invalid PDB atom at line {line_number}: {exc}') from exc
        polymer = record == 'ATOM' or resname in AA
        key = (chain, number, icode, resname, polymer)
        groups[key].append({'name': atom_name, 'altloc': altloc, 'serial': serial,
                            'xyz': list(xyz), 'occupancy': occupancy, 'b_factor': b_factor,
                            'record': record, 'element': line[76:78].strip() or atom_name.lstrip('0123456789')[:1]})
    selected = []
    discarded = 0
    for key, candidates in groups.items():
        conformers = defaultdict(list)
        for atom in candidates:
            if atom['altloc']:
                conformers[atom['altloc']].append(atom['occupancy'])
        chosen = min(conformers, key=lambda alt: (-sum(conformers[alt])/len(conformers[alt]), alt != 'A', alt)) if conformers else ''
        by_name = defaultdict(list)
        for atom in candidates:
            if not atom['altloc'] or atom['altloc'] == chosen:
                by_name[atom['name']].append(atom)
        kept = [min(atoms, key=lambda atom: (bool(atom['altloc']), -atom['occupancy'], atom['serial']))
                for atoms in by_name.values()]
        discarded += len(candidates) - len(kept)
        selected.append((key, kept, chosen))
    return selected, missing, model_number, discarded


def _mapping(residue, structure, target):
    sequence = target.get('sequence', '')
    mapping = structure.get('verified_mapping', {})
    aa, number = residue['one_letter'], residue['author_residue_number']
    # Metadata verification AND actual coordinate identity are both required.
    if (structure.get('kind') == 'alphafold_predicted' and mapping.get('sequence_identical') is True
            and mapping.get('uniprot_accession') == target.get('accession')
            and not residue['insertion_code'] and 1 <= number <= len(sequence)
            and aa and sequence[number-1] == aa):
        return number, 'verified_alphafold_direct'
    for item in structure.get('verified_residue_mappings', []):
        if (item.get('author_chain_id') == residue['author_chain_id']
                and item.get('author_residue_number') == number
                and item.get('insertion_code', '') == residue['insertion_code']
                and item.get('verified') is True and item.get('source_url')
                and item.get('uniprot_accession') == target.get('accession')):
            position = item.get('canonical_position')
            if (isinstance(position, int) and not isinstance(position, bool) and 1 <= position <= len(sequence)
                    and aa and sequence[position-1] == aa):
                return position, 'verified_explicit_residue'
    return None, 'unresolved_coordinate_to_canonical'


def analyze_pdb(path, structure_metadata, target_metadata):
    """Return reproducible atom/residue context and a geometric CA contact graph."""
    path = Path(path)
    raw = path.read_bytes()
    digest = _digest(raw)
    if structure_metadata.get('sha256') and structure_metadata['sha256'] != digest:
        raise ValueError('Structure SHA-256 does not match catalog')
    groups, missing, model_number, discarded = _parse(raw.decode('ascii', errors='replace'))
    atoms, residues, heteroligands, chains = [], [], [], defaultdict(list)
    is_prediction = structure_metadata.get('kind') == 'alphafold_predicted'
    for (chain, number, icode, name, polymer), selected, conformer in groups:
        rid = _residue_id(chain, number, icode, name, polymer)
        residue = {'id': rid, 'index': len(residues), 'author_chain_id': chain,
                   'author_residue_number': number, 'insertion_code': icode,
                   'residue_name': name, 'one_letter': AA.get(name), 'polymer': polymer,
                   'selected_altloc': conformer, 'atom_ids': [], 'ca_atom_id': None,
                   'ca_xyz': None, 'hydropathy': HYDROPATHY.get(AA.get(name)), 'plddt': None}
        for atom in selected:
            aid = f'{rid}:{atom["name"]}'
            atom = {**atom, 'id': aid, 'residue_id': rid, 'author_chain_id': chain,
                    'author_residue_number': number, 'insertion_code': icode, 'residue_name': name}
            atoms.append(atom)
            residue['atom_ids'].append(aid)
            if polymer and atom['name'] == 'CA':
                residue['ca_xyz'], residue['ca_atom_id'] = atom['xyz'], aid
                if is_prediction and 0 <= atom['b_factor'] <= 100:
                    residue['plddt'] = atom['b_factor']
        residue['canonical_position'], residue['mapping_status'] = _mapping(residue, structure_metadata, target_metadata) if polymer else (None, 'not_polymer')
        residues.append(residue)
        chains[chain].append(rid)
        if not polymer:
            heteroligands.append({'residue_id': rid, 'residue_name': name, 'author_chain_id': chain,
                                 'author_residue_number': number, 'insertion_code': icode,
                                 'atom_count': len(selected), 'kind': 'water' if name in ('HOH', 'WAT', 'DOD') else 'heteroligand'})
    ca_residues = [r for r in residues if r['polymer'] and r['ca_xyz'] is not None]
    if not ca_residues:
        raise ValueError('PDB contains no polymer CA coordinates')
    # A spatial index avoids quadratic pair enumeration on full-length receptors.
    from scipy.spatial import cKDTree
    pairs = sorted(cKDTree([r['ca_xyz'] for r in ca_residues]).query_pairs(RECIPE['contact_cutoff_angstrom']))
    edges = []
    for i, j in pairs:
        a, b = ca_residues[i], ca_residues[j]
        edges.append({'source': a['id'], 'target': b['id'], 'type': 'ca_proximity',
                      'distance_angstrom': distance_angstrom(a['ca_xyz'], b['ca_xyz']),
                      'inter_chain': a['author_chain_id'] != b['author_chain_id']})
    mapping_count = sum(r['canonical_position'] is not None for r in ca_residues)
    return {'schema_version': '1.0', 'target': target_metadata.get('symbol'),
            'accession': target_metadata.get('accession'), 'structure_kind': structure_metadata.get('kind'),
            'structure_id': structure_metadata.get('id') or f'{target_metadata.get("accession")}-AF', 'model_number': model_number,
            'coordinate_units': 'angstrom', 'recipe': RECIPE,
            'provenance': {'source_path': structure_metadata.get('path', path.name),
                           'source_url': structure_metadata.get('source_url'), 'source_sha256': digest,
                           'recipe_sha256': _digest(_canonical(RECIPE)),
                           'mapping_scope': 'coordinate identities only; experimental entity alignments are not residue mappings'},
            'counts': {'atoms': len(atoms), 'residues': len(residues), 'polymer_ca_residues': len(ca_residues),
                       'contacts': len(edges), 'canonical_mapped_ca_residues': mapping_count,
                       'discarded_alternate_atoms': discarded},
            'atoms': atoms, 'residues': residues,
            'chains': [{'author_chain_id': chain, 'residue_ids': ids} for chain, ids in chains.items()],
            'missing_residues': missing, 'missing_residue_scope': 'PDB REMARK 465 only; not inferred coordinate completeness',
            'heteroligands': heteroligands,
            'graph': {'type': 'residue_ca_proximity', 'cutoff_angstrom': 8.0,
                      'nodes': [r['id'] for r in ca_residues], 'edges': edges,
                      'interpretation': 'Coordinate proximity, not chemical bonds, electrostatics, physical forces or binding energy.'},
            'properties': {'hydropathy': {'scale': 'Kyte-Doolittle (1982)', 'units': 'dimensionless',
                                         'doi': '10.1016/0022-2836(82)90515-0',
                                         'interpretation': 'Residue hydropathy; not electrostatic potential.'},
                           'plddt': {'available': is_prediction, 'units': '0-100',
                                     'interpretation': 'Predicted local confidence; experimental B factors are not pLDDT.'}}}


def _write_json(path, value):
    temporary = path.with_suffix('.tmp')
    temporary.write_bytes(_canonical(value))
    os.replace(temporary, path)


def build_geometry_cache(root):
    """Build content-addressed geometry for every catalog structure and an index."""
    root = Path(root).resolve()
    catalog_path = root / 'data/targets/catalog.json'
    catalog_raw = catalog_path.read_bytes()
    catalog = json.loads(catalog_raw)
    output = root / 'data/geometry'
    output.mkdir(parents=True, exist_ok=True)
    entries = []
    for target in catalog['targets']:
        for structure in target['structures']:
            source = (root / structure['path']).resolve()
            if not source.is_relative_to(root):
                raise ValueError('Catalog structure must be inside build')
            actual_sha = _digest(source.read_bytes())
            if actual_sha != structure['sha256']:
                raise ValueError('Structure SHA-256 does not match catalog')
            key = _digest(_canonical({'source_sha256': actual_sha, 'recipe': RECIPE,
                                      'structure_metadata': structure,
                                      'target_accession': target['accession'], 'sequence': target['sequence']}))
            destination = output / f'{key}.json'
            if destination.exists():
                geometry = json.loads(destination.read_bytes())
            else:
                geometry = analyze_pdb(source, structure, target)
                _write_json(destination, geometry)
            entries.append({'target': target['symbol'], 'kind': structure['kind'],
                            'structure_id': structure.get('id') or f'{target["accession"]}-AF',
                            'structure_path': structure['path'], 'source_sha256': actual_sha,
                            'cache_key': key, 'path': destination.relative_to(root).as_posix(),
                            'sha256': _digest(destination.read_bytes()), 'counts': geometry['counts']})
    index = {'schema_version': '1.0', 'generated_at': datetime.now(timezone.utc).isoformat(),
             'catalog_sha256': _digest(catalog_raw), 'recipe': RECIPE, 'structures': entries}
    _write_json(output / 'index.json', index)
    return index


if __name__ == '__main__':
    index = build_geometry_cache(Path(__file__).resolve().parents[1])
    print(json.dumps({'structures': len(index['structures']), 'path': 'data/geometry/index.json'}))
