"""Frozen-protocol retrospective pocket placement and real HTTP contract replay."""
import argparse
import hashlib
import http.client
import json
from pathlib import Path
import sys
import threading
import time
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from rdkit import Chem, rdBase
from rdkit.Chem import AllChem

WORK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(WORK/'app'))
from mitsukeru.fragment_design import enumerate_candidates
from mitsukeru.structure_data import StructureData
from mitsukeru import pocket_design as design


def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def write(path, data): Path(path).write_text(json.dumps(data, indent=2, allow_nan=False)+'\n', encoding='utf-8')


def independent_audit(candidate, source, selection):
    pose = candidate['pocket_pose']
    if 'sdf' not in pose: return {'audited': False}
    mol = Chem.MolFromMolBlock(pose['sdf'].split('$$$$')[0], removeHs=True)
    identity = Chem.MolToSmiles(mol, isomericSmiles=True) == candidate['smiles']
    xyz = np.asarray([a['xyz'] for a in pose['atom_coordinates_angstrom']])
    geom = source.geometry(selection['target'], selection['structure_id'])
    polymer = {r['id'] for r in geom['residues'] if r['polymer']}
    table = Chem.GetPeriodicTable()
    obstacles = [a for a in geom['atoms'] if a['element'].upper() not in {'H','D'} and
                 (a['residue_id'] in polymer or a['residue_name'] in {'HEM','HEC','FES','SF4','FE2','FE','ZN','MG','MN','CA','NA','K','CL','CU','CO','NI'})]
    minimum = float('inf'); clash_count = 0
    # Independent all-receptor-atom loop, deliberately not the implementation's
    # localized/batched distance helper. Do not use MolBlock rounded xyz for gates.
    for atom, point in zip(mol.GetAtoms(), xyz):
        ligand_radius = table.GetRvdw(atom.GetAtomicNum())
        for obstacle in obstacles:
            distance = sum((float(a)-float(b))**2 for a,b in zip(point, obstacle['xyz']))**0.5
            ratio = distance/(ligand_radius+table.GetRvdw(table.GetAtomicNumber(obstacle['element'].strip().capitalize())))
            minimum = min(minimum, ratio)
            clash_count += ratio < design.PARAMETERS['minimum_vdw_distance_ratio']
    context = design.load_pocket(source, selection)
    contained = 0
    for atom, point in zip(mol.GetAtoms(), xyz):
        radius = table.GetRvdw(atom.GetAtomicNum())
        contained += any(sum((float(a)-float(b))**2 for a,b in zip(point, sphere[:3]))**0.5+radius <= sphere[3]+0.5 for sphere in context['spheres'])
    fraction = contained/len(xyz)
    gate = clash_count == 0 and fraction >= design.PARAMETERS['minimum_contained_atom_fraction']
    return {'audited': True, 'finite': bool(np.isfinite(xyz).all()), 'identity_and_stereo_sdf_roundtrip': identity,
            'all_receptor_minimum_vdw_ratio': minimum, 'all_receptor_clash_pairs': int(clash_count),
            'contained_heavy_atom_fraction': fraction, 'independent_gate_pass': gate,
            'gate_agrees': gate == pose['screening']['passed']}


def http_replay(source, package, protocol):
    from mitsukeru.server import create_server
    with patch('mitsukeru.workflow.Workflow', return_value=SimpleNamespace(structure_data=source)), patch('mitsukeru.variant_jobs.register_variant_model', return_value=None):
        server = create_server(SimpleNamespace(root=package), 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
    requests = []
    try:
        bodies = [({'scaffold': protocol['scaffold'], 'fragments': protocol['fragments'][:1]}, 200)]
        for selection in protocol['pockets'][::2]:
            bodies.append(({'scaffold': protocol['scaffold'], 'fragments': protocol['fragments'][:1], 'pocket': selection}, 200))
        for selection in ({'target':'EGFR','structure_id':'7RPZ','pocket_id':1},
                          {'target':'EGFR','structure_id':'2ITY','pocket_id':999999},
                          {'target':'EGFR','structure_id':'../../outside','pocket_id':1}):
            bodies.append(({'scaffold':protocol['scaffold'],'fragments':protocol['fragments'][:1],'pocket':selection},422))
        for body, expected in bodies:
            connection = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=120)
            started = time.perf_counter(); connection.request('POST','/api/design/fragments',body=json.dumps(body),headers={'Content-Type':'application/json'})
            response = connection.getresponse(); result = json.loads(response.read()); connection.close()
            record = {'request':body,'expected_status':expected,'status':response.status,'seconds':time.perf_counter()-started,
                      'counts':result.get('pocket_design',{}).get('counts'),'error':result.get('error')}
            if response.status != expected: raise AssertionError(record)
            requests.append(record)
    finally:
        server.shutdown();server.server_close();thread.join(timeout=5)
    return requests


def main():
    parser = argparse.ArgumentParser(); parser.add_argument('--package',type=Path,required=True); args = parser.parse_args()
    output = Path(__file__).resolve().parent; protocol_path = output/'protocol.json'; protocol=json.loads(protocol_path.read_text())
    catalog=json.loads((args.package/'data/targets/catalog.json').read_text()); source=StructureData(args.package,catalog)
    body={k:protocol[k] for k in ('scaffold','fragments')}; baseline=enumerate_candidates(body)
    write(output/'baseline.json', baseline)
    results=[]
    for selection in protocol['pockets']:
        key=f"{selection['target']}-{selection['structure_id']}-p{selection['pocket_id']}"
        initial=[]; original=design._measure
        def recording(poses,radii,context):
            measured=original(poses,radii,context); initial.append(measured[0][1]); return measured
        started=time.perf_counter()
        with patch.object(design,'_measure',side_effect=recording):
            proposed=enumerate_candidates(body|{'pocket':selection},source)
        elapsed=time.perf_counter()-started
        assert [c['smiles'] for c in baseline['candidates']]==[c['smiles'] for c in proposed['candidates']]
        # Each candidate has four conformers for this fixed test chemistry.
        # Number of calls is measured, not assumed when deriving the diagnostic.
        cursor=0; center_only=[]
        for c in proposed['candidates']:
            valid_count=sum(x['valid'] for x in c['pocket_pose'].get('conformers',[]))
            center_only.append(initial[cursor] if valid_count else None);cursor+=valid_count
        assert cursor==len(initial)
        audits=[independent_audit(c,source,selection) for c in proposed['candidates']]
        assert all(a.get('gate_agrees',True) and a.get('identity_and_stereo_sdf_roundtrip',True) for a in audits)
        write(output/(key+'.json'),proposed)
        for number,c in enumerate(proposed['candidates'],1):
            if 'sdf' in c['pocket_pose']:(output/f'{key}-{number:02d}.sdf').write_text(c['pocket_pose']['sdf'])
        record={'selection':selection,'seconds':elapsed,'counts':proposed['pocket_design']['counts'],
            'same_2d_products':True,'candidate_count':len(proposed['candidates']),
            'center_only_diagnostic_passes':sum(x is not None and x['passed'] for x in center_only),
            'residue_profile_count':len(proposed['pocket_design']['pocket_residue_profile']),
            'canonical_mapped_pocket_residues':sum(r['canonical_position'] is not None for r in proposed['pocket_design']['pocket_residue_profile']),
            'initial_placement_diagnostics':center_only,'independent_audits':audits,
            'artifact':key+'.json','artifact_sha256':sha(output/(key+'.json')),
            'provenance':proposed['pocket_design']['provenance']}
        results.append(record);write(output/'partial-results.json',results)
        print(json.dumps({k:record[k] for k in ('selection','seconds','counts','center_only_diagnostic_passes','residue_profile_count')}),flush=True)
    # Independent repeated public API call supplies real HTTP contract coverage.
    api=http_replay(source,args.package,protocol)
    repeated=enumerate_candidates(body|{'pocket':protocol['pockets'][0]},source)
    previous=json.loads((output/'EGFR-2ITY-p1.json').read_text())
    deterministic=all(a['pocket_pose'].get('pose_sha256')==b['pocket_pose'].get('pose_sha256') for a,b in zip(previous['candidates'],repeated['candidates']))
    assert deterministic
    summary={'schema':'mitsukeru.pocket-design-comparison.v1','protocol_sha256':sha(protocol_path),
        'rdkit':rdBase.rdkitVersion,'parameters':design.PARAMETERS,'parameters_sha256':design._digest(design.PARAMETERS),
        'baseline_candidates':len(baseline['candidates']),'baseline_3d_poses':0,
        'baseline_note':protocol['baseline'],'results':results,'deterministic_repeat':deterministic,
        'api_requests':api,'source_hashes':{str(p.relative_to(WORK)):sha(p) for p in [WORK/'app/mitsukeru/fragment_design.py',WORK/'app/mitsukeru/pocket_design.py',WORK/'app/mitsukeru/server.py',Path(__file__)]},
        'posebusters_installed':False,'limitations':design.LIMITATIONS,'interpretation':protocol['interpretation']}
    write(output/'comparison.json',summary)
    print(json.dumps({'completed':True,'deterministic':deterministic,'API_requests':len(api)}),flush=True)


if __name__=='__main__':main()
