"""Verified official GNINA CPU pose rescoring. Never substitutes CNN affinity for assay Kd."""
import argparse
import hashlib
import json
import math
import os
import re
from pathlib import Path
import subprocess
import sys
from time import perf_counter

import numpy as np
from rdkit import Chem

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from mitsukeru.resources import resource_plan
from native_execution import gnina_path,gnina_command

BINARY_SHA='3340c1f49cd3c7c84d8699182a1c6af13c7fa2a22448d1204640446106f72172'
VERIFIED={}
def digest(path):
    with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def verify(path,expected):
    path=Path(path);stat=path.stat();key=(str(path.resolve()),stat.st_size,stat.st_mtime_ns,expected)
    if key not in VERIFIED:
        if digest(path)!=expected:raise ValueError('GNINA artifact integrity mismatch: '+path.name)
        VERIFIED[key]=True
    return expected

def linux(path):
    return gnina_path(path,ROOT)

def runtime():
    folder=ROOT/'deployment/docking/gnina';binary=folder/'gnina.cuda12.8.static'
    verify(binary,BINARY_SHA)
    manifest=folder/'runtime-manifest.json'
    records=json.loads(manifest.read_text())
    libraries=set()
    for package in records['packages']:
        for row in package['extracted_files']:
            path=(folder/row['path'].replace('\\','/')).resolve()
            if not path.is_relative_to(folder):raise ValueError('Runtime path escapes project')
            verify(path,row['sha256'])
            if '/lib/' in path.as_posix():libraries.add(linux(path.parent))
    return binary,':'.join(sorted(libraries)),digest(manifest)

def heavy(mol):
    if mol is None or mol.GetNumConformers()!=1:raise ValueError('Invalid pose molecule')
    m=Chem.RemoveHs(mol);xyz=m.GetConformer().GetPositions()
    if not len(xyz) or not np.isfinite(xyz).all():raise ValueError('Nonfinite or empty pose')
    return m,xyz

def same_pose(original, scored, tolerance=0.00011):
    a,xyz=heavy(original);b,other=heavy(scored)
    if Chem.MolToSmiles(a)!=Chem.MolToSmiles(b) or xyz.shape!=other.shape:
        return False
    # OpenBabel may reorder SDF atoms. Require a chirality-preserving graph
    # bijection that preserves every heavy atom coordinate; no alignment.
    return any(np.allclose(xyz,other[list(match)],atol=tolerance,rtol=0)
               for match in b.GetSubstructMatches(a,uniquify=False,useChirality=True,maxMatches=100000))


def rescore(receptor,poses,output,model='fast'):
    receptor,poses,output=map(lambda p:Path(p).resolve(),(receptor,poses,output))
    for p in (receptor,poses,output):linux(p)
    if model not in {'fast','default'}:raise ValueError('Choose fast or default GNINA model')
    binary,libs,runtime_sha=runtime()
    inputs={str(p.relative_to(ROOT)):digest(p) for p in (receptor,poses)}
    source=list(Chem.SDMolSupplier(str(poses),removeHs=False))
    if not source:raise ValueError('No input poses')
    originals=[heavy(m) for m in source]
    resume=output.exists()
    output.mkdir(parents=True,exist_ok=True)
    result=output/'scored.sdf'
    threads=resource_plan()['threads']
    command=gnina_command(binary,libs,receptor,poses,output,result,threads,model,ROOT)
    protocol={'schema':'mitsukeru.gnina-rescore.v1','binary_sha256':BINARY_SHA,'runtime_manifest_sha256':runtime_sha,
        'model':model,'command':command,'input_sha256':inputs,'scope':'Official pretrained CNN pose score, uncalibrated. CNNaffinity is not assay-calibrated Kd. Coordinates fixed; no search or affinity-model retraining.'}
    if resume:
        if not (output/'protocol.json').is_file() or json.loads((output/'protocol.json').read_text())!=protocol:
            raise ValueError('Existing GNINA output belongs to another protocol')
        resources=(output/'resources.txt').read_text()
        if not re.search(r'Exit status:\s*0\s*$',resources) or not result.is_file():
            raise ValueError('Existing native scoring did not finish successfully; preserve and use a new output path')
        elapsed=re.search(r'Elapsed \(wall clock\) time.*?: ([0-9:.]+)',resources)
        if elapsed is None:raise ValueError('Native timing is missing')
        seconds=0.
        for part in elapsed[1].split(':'):seconds=seconds*60+float(part)
    else:
        (output/'protocol.json').write_text(json.dumps(protocol,indent=2))
        start=perf_counter()
        with (output/'stdout.log').open('wb') as stdout,(output/'stderr.log').open('wb') as stderr:
            subprocess.run(command,stdout=stdout,stderr=stderr,cwd=output,check=True)
        seconds=perf_counter()-start
    for p in (receptor,poses):
        if digest(p)!=inputs[str(p.relative_to(ROOT))]:raise ValueError('Scoring input changed during execution')
    scored=list(Chem.SDMolSupplier(str(result),removeHs=False))
    if len(scored)!=len(source):raise ValueError('GNINA dropped or added poses')
    rows=[]
    for i,(old,new) in enumerate(zip(originals,scored,strict=True),1):
        mol,xyz=heavy(new);original,coords=old
        if not same_pose(source[i-1],new):
            raise ValueError('Score-only changed ligand identity, atom ordering or coordinates')
        score=new.GetDoubleProp('CNNscore')
        if not math.isfinite(score) or not 0<=score<=1:raise ValueError('Invalid CNN pose score')
        energy=new.GetDoubleProp('minimizedAffinity')
        if not math.isfinite(energy):raise ValueError('Nonfinite native score')
        rows.append({'input_rank':i,'cnn_pose_score':score,'native_affinity_score':energy})
    ranked=sorted(rows,key=lambda row:(-row['cnn_pose_score'],row['native_affinity_score'],row['input_rank']))
    with Chem.SDWriter(str(output/'ranked.sdf')) as writer:
        for rank,row in enumerate(ranked,1):
            mol=Chem.Mol(source[row['input_rank']-1]);raw=scored[row['input_rank']-1]
            for key in ['CNNscore','CNNaffinity','CNNaffinity_variance','minimizedAffinity']:
                if raw.HasProp(key):mol.SetProp(key,raw.GetProp(key))
            mol.SetIntProp('mitsukeru_input_rank',row['input_rank']);mol.SetIntProp('mitsukeru_cnn_rank',rank);writer.write(mol)
    report=protocol|{'seconds':seconds,'input_pose_count':len(source),'scored_sha256':digest(result),
        'ranked_sha256':digest(output/'ranked.sdf'),'ranked':ranked,'coordinate_max_tolerance_angstrom':0.00011,
        'postprocessor_sha256':digest(Path(__file__)),'resumed_native_output':resume}
    (output/'result.json').write_text(json.dumps(report,indent=2,allow_nan=False))
    print(json.dumps({'output':str(output.relative_to(ROOT)),'model':model,'n':len(source),'seconds':seconds,'first':ranked[0]}),flush=True)
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('receptor',type=Path);p.add_argument('poses',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--model',choices=['fast','default'],default='fast')
    a=p.parse_args();rescore(a.receptor,a.poses,a.output,a.model)
