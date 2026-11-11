"""Opt-in matched GNINA CPU replay; frozen build1 scorer is never edited.

Exact cache covers identical bytes and scoring protocol only. Thread-count
changes and the distilled fast model require a separate numerical comparison.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'scripts'))
from gnina_rescore import BINARY_SHA, digest, linux, runtime, same_pose
from native_execution import gnina_command
from mitsukeru.resources import resource_plan
from mitsukeru.process_group import ProcessGroup
from rdkit import Chem


def atomic_json(path, value):
    temporary = path.with_suffix('.pending')
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False))
    temporary.replace(path)


def identity(receptor, poses, model, threads, runtime_sha):
    return {'schema': 'mitsukeru.gnina-exact-replay.v1',
            'binary_sha256': BINARY_SHA, 'runtime_manifest_sha256': runtime_sha,
            'receptor_sha256': digest(receptor), 'poses_sha256': digest(poses),
            'model': model, 'threads': threads, 'seed': 20261106,
            'score_only': True, 'no_gpu': True}


def cache_key(protocol):
    return hashlib.sha256(json.dumps(protocol, sort_keys=True).encode()).hexdigest()


def validate_scores(poses, scored):
    source = list(Chem.SDMolSupplier(str(poses), removeHs=False))
    result = list(Chem.SDMolSupplier(str(scored), removeHs=False))
    if not source or len(source) != len(result):
        raise ValueError('Pose count changed')
    rows = []
    for index, (a, b) in enumerate(zip(source, result), 1):
        if not same_pose(a, b):
            raise ValueError('Input graph, chirality or fixed coordinates changed')
        score = b.GetDoubleProp('CNNscore')
        energy = b.GetDoubleProp('minimizedAffinity')
        if not math.isfinite(score) or not 0 <= score <= 1 or not math.isfinite(energy):
            raise ValueError('Invalid GNINA output score')
        rows.append({'input_rank': index, 'cnn_pose_score': score,
                     'native_affinity_score': energy})
    return rows


def compare(reference_rows, candidate_rows):
    if [x['input_rank'] for x in reference_rows] != [x['input_rank'] for x in candidate_rows]:
        raise ValueError('Unmatched comparison rows')
    rank = lambda rows: [r['input_rank'] for r in sorted(rows, key=lambda r: (-r['cnn_pose_score'], r['native_affinity_score'], r['input_rank']))]
    a, b = rank(reference_rows), rank(candidate_rows)
    delta = [abs(x['cnn_pose_score']-y['cnn_pose_score']) for x, y in zip(reference_rows, candidate_rows)]
    energy_delta = [abs(x['native_affinity_score']-y['native_affinity_score']) for x,y in zip(reference_rows,candidate_rows)]
    return {'pose_count': len(delta), 'max_cnn_score_absolute_error': max(delta),
            'mean_cnn_score_absolute_error': sum(delta)/len(delta),
            'max_native_energy_absolute_error':max(energy_delta),
            'top1_agrees': a[0] == b[0], 'top5_set_agrees': set(a[:5]) == set(b[:5]),
            'full_order_agrees': a == b, 'reference_top1_input_rank': a[0],
            'candidate_top1_input_rank': b[0]}


def score(receptor, poses, cache, model='default', threads=None):
    start = perf_counter()
    receptor, poses, cache = map(lambda p: Path(p).resolve(), (receptor, poses, cache))
    for path in (receptor, poses, cache):
        linux(path)
    if model not in ('default', 'fast'):
        raise ValueError('Unknown CNN model')
    threads = resource_plan()['threads'] if threads is None else threads
    if type(threads) is not int or threads < 1:
        raise ValueError('Invalid CPU thread count')
    binary, libraries, runtime_sha = runtime()
    protocol = identity(receptor, poses, model, threads, runtime_sha)
    folder = cache / cache_key(protocol)
    folder.mkdir(parents=True, exist_ok=True)
    output = folder / 'scored.sdf'
    manifest = folder / 'complete.json'
    hit = manifest.is_file()
    native_seconds = 0.0
    if hit:
        record = json.loads(manifest.read_text())
        if record['protocol'] != protocol or digest(output) != record['scored_sha256']:
            raise ValueError('Corrupt or incompatible exact replay cache')
    else:
        if output.exists():
            raise ValueError('Incomplete native output preserved; use another cache directory')
        claim = folder / '.running'
        try:
            descriptor = os.open(claim, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError as error:
            raise ValueError('Exact replay is already running or was interrupted; use another cache directory') from error
        os.close(descriptor)
        command = gnina_command(binary,libraries,receptor,poses,folder,output,threads,model,ROOT)
        atomic_json(folder/'protocol.json', {'protocol': protocol, 'command': command})
        group = ProcessGroup()
        native_start = perf_counter()
        try:
            with (folder/'stdout.log').open('wb') as stdout, (folder/'stderr.log').open('wb') as stderr:
                process = subprocess.Popen(command, stdout=stdout, stderr=stderr, cwd=folder, **group.options())
                try:
                    group.attach(process)
                except BaseException:
                    process.kill()
                    process.wait()
                    raise
                try:
                    returncode = process.wait()
                except BaseException:
                    group.terminate()
                    process.wait()
                    raise
                if returncode:
                    raise subprocess.CalledProcessError(returncode, command)
        finally:
            group.close()
            claim.unlink()
        native_seconds = perf_counter()-native_start
    rows = validate_scores(poses, output)
    if identity(receptor, poses, model, threads, runtime_sha) != protocol:
        raise ValueError('Input changed during replay')
    if not hit:
        atomic_json(manifest, {'protocol': protocol, 'scored_sha256': digest(output),
                              'native_seconds': native_seconds, 'rows': rows})
    return {'cache_hit': hit, 'end_to_end_seconds': perf_counter()-start,
            'native_seconds': native_seconds, 'threads': threads, 'model': model,
            'cache_key': folder.name, 'scored_sdf': str(output), 'rows': rows}




