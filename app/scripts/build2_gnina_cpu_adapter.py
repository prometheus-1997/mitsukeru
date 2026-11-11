"""Explicit opt-in default-ensemble CPU1 adapter for a separately locked runner.

Install by assigning ensemble_docking.rescore = rescore in the new runner only.
The default ensemble and all scientific pose checks remain pinned. The runner
must record acceleration_policy() in its own prediction protocol before runs.
"""
import json
from pathlib import Path
from rdkit import Chem
from build2_gnina_acceleration import ROOT, atomic_json, digest, score
from build2_acceleration_policy import acceleration_policy
from gnina_rescore import rescore as autodetected_default_rescore


def rescore(receptor,poses,output,model='default'):
    if model!='default':
        raise ValueError('This qualified adapter only supports the default ensemble')
    policy=acceleration_policy()
    if not policy['qualified']:
        return autodetected_default_rescore(receptor,poses,output,model='default')
    output=Path(output).resolve()
    if (output/'result.json').exists():
        raise ValueError('Existing adapter results are preserved')
    result=score(receptor,poses,output/'native-cache',model='default',threads=policy['threads'])
    source=list(Chem.SDMolSupplier(str(poses),removeHs=False))
    scored=list(Chem.SDMolSupplier(result['scored_sdf'],removeHs=False))
    ranked=sorted(result['rows'],key=lambda r:(-r['cnn_pose_score'],r['native_affinity_score'],r['input_rank']))
    with Chem.SDWriter(str(output/'ranked.sdf')) as writer:
        for rank,row in enumerate(ranked,1):
            mol=Chem.Mol(source[row['input_rank']-1]);raw=scored[row['input_rank']-1]
            for key in ('CNNscore','CNNaffinity','CNNaffinity_variance','minimizedAffinity'):
                if raw.HasProp(key):mol.SetProp(key,raw.GetProp(key))
            mol.SetIntProp('mitsukeru_input_rank',row['input_rank'])
            mol.SetIntProp('mitsukeru_cnn_rank',rank)
            writer.write(mol)
    report={'schema':'mitsukeru.gnina-default-cpu1-rescore.v1','model':'default',
            'seconds':result['end_to_end_seconds'],'input_pose_count':len(source),
            'ranked':ranked,'ranked_sha256':digest(output/'ranked.sdf'),
            'scored_sha256':digest(result['scored_sdf']),'native_result':result,
            'acceleration_policy':policy,'coordinate_max_tolerance_angstrom':0.00011,
            'scope':'Official default GNINA ensemble, fixed coordinates, CPU1. CNN score is not calibrated Kd.'}
    atomic_json(output/'result.json',report)
    return report
