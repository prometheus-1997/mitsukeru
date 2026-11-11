"""Bind archived acceleration proof to the trusted workbench runtime.

No scientific implementation is rewritten. Worker environment is compared as
observed, including administrator thread settings; incompatible hosts use the
original adaptive default ensemble.
"""
import hashlib
import json
import contextlib
from pathlib import Path

PROOF_BASE='data/validation/compute-policy'
QUALIFICATIONS=(PROOF_BASE+'/worker-qualification.json',)


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def safe_relative(value):
    path=Path(value)
    if path.is_absolute() or '..' in path.parts or path.drive or path.root:
        raise ValueError('Acceleration proof path escapes project')
    return path


def submission_proof(root):
    root=Path(root).resolve()
    relative=next((p for p in QUALIFICATIONS if (root/p).is_file()),None)
    if relative is None:
        return {'schema':'mitsukeru.workbench-acceleration-proof.v1','qualification':None,'files':{}}
    qualification=root/relative
    record=json.loads(qualification.read_text())
    files={relative:digest(qualification)}
    for name,expected in record['evidence_sha256'].items():
        path=(root/safe_relative(name)).resolve()
        if not path.is_relative_to(root) or digest(path)!=expected:
            raise ValueError('Acceleration evidence integrity mismatch')
        files[name]=expected
    return {'schema':'mitsukeru.workbench-acceleration-proof.v1','qualification':relative,'files':files}


def verify_archived(proof, archived):
    if proof.get('schema')!='mitsukeru.workbench-acceleration-proof.v1':
        raise ValueError('Unknown acceleration proof schema')
    qualification=proof.get('qualification')
    if qualification is None:
        if proof.get('files'):
            raise ValueError('Unexpected acceleration proof files')
        return None
    if qualification not in QUALIFICATIONS or qualification not in proof['files']:
        raise ValueError('Untrusted acceleration qualification')
    for relative,expected in proof['files'].items():
        safe_relative(relative)
        if relative not in archived or digest(archived[relative])!=expected:
            raise ValueError('Archived acceleration proof missing or changed')
    record=json.loads(Path(archived[qualification]).read_text())
    expected={qualification:proof['files'][qualification],**record['evidence_sha256']}
    if proof['files']!=expected:
        raise ValueError('Archived acceleration evidence set changed')
    return record


def install(runtime_root, descriptor=None):
    import gnina_rescore
    import ensemble_docking
    import build2_gnina_acceleration as scoring
    import build2_gnina_cpu_adapter as adapter
    import build2_acceleration_policy as selection
    from mitsukeru.resources import resource_plan
    runtime_root=Path(runtime_root).resolve()
    if not runtime_root.is_dir():
        raise ValueError('Trusted deployment root is unavailable')
    # Snapshot source remains imported; external deployment is selected only by
    # the launcher-owned argument, never by study body or qualification content.
    gnina_rescore.ROOT=runtime_root
    scoring.ROOT=runtime_root
    adapter.ROOT=runtime_root
    selection.ROOT=runtime_root
    selection.BASE=runtime_root/PROOF_BASE
    proof={'schema':'mitsukeru.workbench-acceleration-proof.v1','qualification':None,'files':{}}
    record=None
    if descriptor is not None:
        data=json.loads(Path(descriptor).read_text())
        proof=data['proof']
        record=verify_archived(proof,data['archived_files'])
        if proof['qualification']:
            selection.QUALIFICATION=Path(data['archived_files'][proof['qualification']])
    current=selection.host_context()
    reason=None
    if record is None:reason='No archived host timing qualification'
    elif record['host_context']!=current:reason='Worker host, CPU affinity, thread environment or runtime differs from measured qualification'
    elif not record.get('qualified'):reason='Archived host acceleration did not qualify'
    elif (not record.get('parity_pass') or record.get('reverse_order_auto_over_cpu1_time_ratio',0)<=1.05
          or record.get('max_checked_cnn_absolute_error',1)>1e-6):
        reason='Archived numerical or timing gate did not qualify'
    threads=record['chosen_threads'] if reason is None else resource_plan()['threads']
    if type(threads) is not int or threads<1 or threads>resource_plan()['threads']:
        raise ValueError('Invalid archived acceleration thread selection')
    policy={'schema':'mitsukeru.workbench-acceleration-policy.v1','qualified':reason is None,
        'model':'default','threads':threads,'fallback_reason':reason,'host_context':current,
        'proof':proof,'trusted_runtime_root':str(runtime_root),
        'source_sha256':{p.name:digest(p) for p in (Path(__file__),Path(scoring.__file__),Path(adapter.__file__),Path(selection.__file__))}}
    adapter.acceleration_policy=lambda:policy
    def rescore(receptor,poses,output,model='default'):
        # Preserve the exact decision recorded before sampling. Changed context
        # mid-job invalidates replay instead of silently changing the protocol.
        if selection.host_context()!=current:
            raise ValueError('Worker acceleration context changed during execution')
        result=adapter.rescore(receptor,poses,output,model=model)
        result['workbench_acceleration']=policy
        return result
    ensemble_docking.rescore=rescore
    return policy


@contextlib.contextmanager
def runtime_acceleration(runtime_root,descriptor=None):
    import gnina_rescore,ensemble_docking
    import build2_gnina_acceleration as scoring
    import build2_gnina_cpu_adapter as adapter
    import build2_acceleration_policy as selection
    bindings=((gnina_rescore,('ROOT',)),(scoring,('ROOT',)),(adapter,('ROOT','acceleration_policy')),
              (selection,('ROOT','BASE','QUALIFICATION')),(ensemble_docking,('rescore',)))
    previous=[(module,name,getattr(module,name)) for module,names in bindings for name in names]
    try:
        yield install(runtime_root,descriptor)
    finally:
        for module,name,value in reversed(previous):setattr(module,name,value)


