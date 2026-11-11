"""Archived, cancellable study-pocket geometry design jobs."""
import json
import math
from pathlib import Path
import shutil
import uuid

import numpy as np
from rdkit import Chem

from .foundation import atomic, sha
from .fragment_design import enumerate_candidates
from . import pocket_design as design

FORMAT='mitsukeru.pocket-design-input.v1'
SCOPE='Experimental geometry-conditioned fragment enumeration and rigid placement; no learned generator, affinity, HIT or synthesis claim.'


def dependencies(source, selection):
    target, structure, number=(selection[k] for k in ('target','structure_id','pocket_id'))
    data,pocket=source.pocket(target,structure,number)
    source.geometry(target,structure);source.spheres(target,structure,number)
    _,record=source.source(target,structure)
    paths={'data/targets/catalog.json',source.index_path.relative_to(source.root).as_posix(),
           'data/terrain/index.json',record['path'],data['result_path'],pocket['alpha_spheres_pqr_path']}
    ge=next(e for e in source.index['structures'] if e['target']==target and e['structure_id']==structure)
    paths.add(ge['path'])
    if source.mapping_index is not None:
        paths.add(source.mapping_index_path.relative_to(source.root).as_posix())
        me=next((e for e in source.mapping_index['entries'] if e['target']==target and e['structure_id']==structure),None)
        if me:
            paths.update((me['path'],me['sifts_path']))
    if source.depth_index_path:
        paths.add(source.depth_index_path.relative_to(source.root).as_posix())
        index=json.loads(source.depth_index_path.read_text())
        de=next((e for e in index['runs'] if e['symbol']==target and e['structure_id']==data['structure_id']),None)
        if de:paths.add(de['result_path'])
    return [{'path':p,'sha256':sha(source._path(p))} for p in sorted(paths)]


def submit(workflow,study_id,body):
    if not isinstance(body,dict) or set(body)!={'revision','scaffold','fragments'} or type(body['revision']) is not int:
        raise ValueError('Provide current revision, scaffold and fragments')
    # Fast 2D enumeration validates the established 1..200 input contract; no
    # conformer search runs in this HTTP request.
    chemical=enumerate_candidates({k:body[k] for k in ('scaffold','fragments')})
    with workflow.f.lock:
        workflow.check();study=workflow.study(study_id)
        if study['revision']!=body['revision']:raise ValueError('Study changed; refresh before design')
        context=study['context'];pocket=context.get('pocket')
        if not pocket or workflow.structure_data is None:raise ValueError('Save a computed pocket in this study before 3D design')
        if context['catalog_sha256']!=workflow.catalog_hash or context['catalog_id']!=workflow.catalog_id:
            raise ValueError('Study catalog changed; save context before design')
        selection={'target':context['target'],'structure_id':context['structure_id'],'pocket_id':pocket['id']}
        deps=dependencies(workflow.structure_data,selection)
        snapshot={'schema':FORMAT,'study_id':study_id,'revision':study['revision'],
            'target':context['target'],'variant':context['variant'],'receptor_state':context.get('receptor_state'),
            'selection':selection,'catalog_sha256':workflow.catalog_hash,
            'catalog_protocol_id':workflow.catalog_id,'body':{k:body[k] for k in ('scaffold','fragments')},
            'canonical_products':[c['smiles'] for c in chemical['candidates']],
            'parameters':design.PARAMETERS,'dependencies':deps}
        path=workflow.f.workspace_data_root/'studies'/study_id/(uuid.uuid4().hex+'.json')
        path.parent.mkdir(parents=True,exist_ok=True);atomic(path,snapshot)
        artifact=workflow.f.register('dataset','Pocket geometry design / '+study['name'],path,
            {'format':FORMAT,'source':'Saved study, immutable target catalog protocol and verified deposited pocket artifacts',
             'endpoint':'Chemical enumeration and declared 3D geometry screen','units':'Angstrom coordinates; dimensionless steric and containment gates',
             'scope':SCOPE,'dependencies':deps,'catalog_protocol_id':workflow.catalog_id})
        job=workflow.f.submit({'operation':'pocket_design','artifact_ids':[artifact],'parameters':{}})
        workflow._event(study_id,'pocket_design_submitted',{'job_id':job['id'],'snapshot_id':artifact,
            'candidate_count':len(chemical['candidates']),'selection':selection})
        workflow.f.db.commit();return job


def load_input(path):
    value=json.loads(Path(path).read_text(encoding='utf8'))
    if value.get('schema')!=FORMAT or value.get('parameters')!=design.PARAMETERS or not isinstance(value.get('dependencies'),list):
        raise ValueError('Unsupported pocket design snapshot or scientific parameters')
    if not isinstance(value.get('canonical_products'),list) or not value['canonical_products']:
        raise ValueError('Pocket design snapshot has no chemical products')
    return value


def archived_source(spec,snapshot):
    from .structure_data import StructureData
    directory=Path(spec['execution_directory'])/'pocket-design-input-view';directory.mkdir(parents=True,exist_ok=True)
    for entry in snapshot['dependencies']:
        relative=entry['path'];destination=(directory/relative).resolve()
        if not destination.is_relative_to(directory.resolve()) or not relative.startswith('data/'):
            raise ValueError('Pocket input dependency escaped verified data view')
        source=Path(spec['archived_dependencies'][relative])
        if sha(source)!=entry['sha256']:raise ValueError('Archived pocket dependency digest mismatch')
        destination.parent.mkdir(parents=True,exist_ok=True)
        if not destination.exists():shutil.copyfile(source,destination)
        if sha(destination)!=entry['sha256']:raise ValueError('Pocket dependency view digest mismatch')
    catalog=directory/'data/targets/catalog.json'
    if sha(catalog)!=snapshot['catalog_sha256']:raise ValueError('Pocket catalog protocol mismatch')
    return StructureData(directory,json.loads(catalog.read_text()))


def execute(spec):
    from .resources import checkpoint
    snapshot=load_input(spec['artifact_path']);source=archived_source(spec,snapshot)
    result=enumerate_candidates(snapshot['body'])
    if [c['smiles'] for c in result['candidates']]!=snapshot['canonical_products']:
        raise ValueError('Enumerated products changed from submitted snapshot')
    progress_path=Path(spec['execution_directory'])/'progress.json'
    def progress(detail):
        checkpoint();atomic(progress_path,{'operation':'pocket_design','study_id':snapshot['study_id'],**detail})
    result=design.condition_candidates(result,source,snapshot['selection'],progress)
    result.update(study_id=snapshot['study_id'],revision=snapshot['revision'],target=snapshot['target'],
        variant=snapshot['variant'],receptor_state=snapshot.get('receptor_state'),
        endpoint='Pocket geometry-conditioned fragment design',units='Angstrom coordinates; geometry gates',scope=SCOPE)
    result['pocket_design']['catalog_protocol_id']=snapshot['catalog_protocol_id']
    result['pocket_design']['input_dependency_sha256']={d['path']:d['sha256'] for d in snapshot['dependencies']}
    return result


def validate(value,spec):
    snapshot=load_input(spec['artifact_path']);source=archived_source(spec,snapshot)
    if not isinstance(value,dict) or value.get('study_id')!=snapshot['study_id'] or value.get('revision')!=snapshot['revision']:
        raise ValueError('Pocket result study identity mismatch')
    if value.get('variant')!=snapshot['variant'] or value.get('target')!=snapshot['target']:
        raise ValueError('Pocket result target or receptor-state mismatch')
    candidates=value.get('candidates',[])
    if [c.get('smiles') for c in candidates]!=snapshot['canonical_products']:
        raise ValueError('Pocket result chemical products mismatch')
    context=design.load_pocket(source,snapshot['selection'])
    if value.get('pocket_design',{}).get('provenance')!=context['provenance']:
        raise ValueError('Pocket result provenance mismatch')
    counts={s:0 for s in ('accepted','rejected','unsupported')}
    for candidate in candidates:
        pose=candidate.get('pocket_pose',{});status=pose.get('status')
        if status not in counts:raise ValueError('Invalid pocket result status')
        counts[status]+=1
        if 'atom_coordinates_angstrom' not in pose:
            if status=='accepted':raise ValueError('Accepted design has no coordinates')
            continue
        mol=Chem.MolFromSmiles(candidate['smiles']);rows=pose['atom_coordinates_angstrom']
        xyz=np.asarray([r['xyz'] for r in rows],dtype=float)
        if xyz.shape!=(mol.GetNumAtoms(),3) or not np.isfinite(xyz).all() or [r['atom_index'] for r in rows]!=list(range(len(rows))) or [r['element'] for r in rows]!=[a.GetSymbol() for a in mol.GetAtoms()]:
            raise ValueError('Pocket result atom identity or finite coordinates mismatch')
        sdf=Chem.MolFromMolBlock(pose.get('sdf','').split('$$$$')[0],removeHs=True)
        if sdf is None or Chem.MolToSmiles(sdf,isomericSmiles=True)!=candidate['smiles']:
            raise ValueError('Pocket result SDF identity/stereochemistry mismatch')
        if not np.allclose(sdf.GetConformer().GetPositions(),xyz,atol=.00011,rtol=0):
            raise ValueError('Pocket SDF coordinates differ from JSON pose')
        measured=design._measure(xyz[None],design._radii([a.GetSymbol() for a in mol.GetAtoms()]),context)[0][1]
        reported=pose.get('screening',{})
        if measured['passed']!=(status=='accepted') or reported.get('passed')!=measured['passed']:
            raise ValueError('Pocket result acceptance gate mismatch')
        for key in ('minimum_vdw_distance_ratio','contained_heavy_atom_fraction'):
            if not math.isclose(reported.get(key,float('nan')),measured[key],abs_tol=1e-10):
                raise ValueError('Pocket result geometric measurement mismatch')
        if pose.get('pose_sha256')!=design._digest({'smiles':candidate['smiles'],'xyz':xyz.tolist()}):
            raise ValueError('Pocket pose fingerprint mismatch')
        if status=='accepted' and not any(c.get('valid') and all(c.get('checks',{}).values()) and c.get('optimization_converged') for c in pose.get('conformers',[])):
            raise ValueError('Accepted pose lacks converged valid conformer evidence')
    if value['pocket_design'].get('counts')!=counts:raise ValueError('Pocket result counts mismatch')
