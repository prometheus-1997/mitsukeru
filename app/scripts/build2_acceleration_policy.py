"""Bind measured CPU inference selection to this host; otherwise autodetect."""
import json
import os
from pathlib import Path
import platform
from build2_gnina_acceleration import ROOT, BINARY_SHA, atomic_json, digest
from mitsukeru.resources import resource_plan

BASE=ROOT/'data/validation/compute-policy'
QUALIFICATION=BASE/'worker-qualification.json'


def host_context():
    plan=resource_plan()
    return {'machine':platform.node(),'system':platform.system(),'version':platform.version(),
        'architecture':platform.machine(),'processor':os.environ.get('PROCESSOR_IDENTIFIER',platform.processor()),
        'usable_cpu_threads':plan['threads'],'affinity_cpus':plan['machine']['affinity_cpus'],
        'thread_environment':{key:os.environ.get(key) for key in ('MITSUKERU_DOCK_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS')},
        'gnina_binary_sha256':BINARY_SHA,
        'runtime_manifest_sha256':digest(ROOT/'deployment/docking/gnina/runtime-manifest.json')}


def acceleration_policy(require_qualified=False):
    current=host_context()
    reason=None
    if not QUALIFICATION.is_file():reason='Host timing qualification is incomplete'
    else:
        record=json.loads(QUALIFICATION.read_text())
        if record['host_context']!=current:reason='Current host, CPU affinity, environment or runtime differs from measured qualification'
        elif not record['qualified']:reason='CPU1 did not preserve ranking or improve reverse-order measured runtime'
        elif any(digest(ROOT/path)!=sha for path,sha in record['evidence_sha256'].items()):reason='Qualification evidence changed'
    if reason and require_qualified:
        raise ValueError(reason)
    return {'schema':'mitsukeru.host-adaptive-gnina-policy.v1','qualified':reason is None,
        'model':'default','threads':record['chosen_threads'] if reason is None else resource_plan()['threads'],
        'selection':'host-measured qualified inference thread count' if reason is None else 'machine resource autodetection',
        'fallback_reason':reason,'host_context':current,
        'qualification_sha256':digest(QUALIFICATION) if QUALIFICATION.is_file() else None,
        'source_sha256':{str(p.relative_to(ROOT)):digest(p) for p in (Path(__file__),ROOT/'scripts/build2_gnina_cpu_adapter.py',ROOT/'scripts/build2_gnina_acceleration.py')}}


