"""Experimental 4-A heavy-atom residue-contact template ranking.

Inspired by interaction-fingerprint pose selection (Marcou/Rognan 2007,
doi:10.1021/ci600342e); this is NOT its typed fingerprint or SPLIF.
No query reference coordinates or evaluation labels are accepted by rank().
"""
import hashlib,json,statistics,sys
from pathlib import Path
import numpy as np
from rdkit import Chem

CUTOFF=4.0
def tanimoto(a,b):
    """Intersection/union; empty footprints provide zero positive evidence."""
    return len(a&b)/len(a|b) if a|b else 0.0

def protein_atoms(path):
    coords=[];residues=[]
    for line in Path(path).read_text().splitlines():
        if not line.startswith(('ATOM  ','HETATM')):continue
        element=line[76:78].strip() or line[12:16].strip().lstrip('0123456789')[0]
        if element.upper() in {'H','D'} or line[17:20].strip() in {'HOH','WAT','DOD'}:continue
        coords.append([float(line[30:38]),float(line[38:46]),float(line[46:54])])
        residues.append(':'.join([line[21],line[22:26].strip(),line[26].strip(),line[17:20].strip()]))
    if not coords:raise ValueError('No protein heavy atoms')
    return np.asarray(coords),residues

def contacts(mol,protein,cutoff=CUTOFF):
    xyz=mol.GetConformer().GetPositions()[[a.GetIdx() for a in mol.GetAtoms() if a.GetAtomicNum()>1]]
    if not len(xyz):raise ValueError('No ligand heavy atoms')
    coords,residues=protein
    mask=np.any(np.sum((coords[:,None,:]-xyz[None,:,:])**2,axis=2)<=cutoff**2,axis=1)
    return {r for r,hit in zip(residues,mask) if hit}

def rank(result_path, receptors):
    """receptors maps result receptor IDs to protein_pdb/template_sdf only."""
    result_path=Path(result_path);result=json.loads(result_path.read_text())
    molecules={m.GetProp('ensemble_pose_id'):m for m in Chem.SDMolSupplier(str(result_path.parent/'all-poses.sdf'),removeHs=False)}
    context={};hashes={}
    for rid,item in receptors.items():
        protein=protein_atoms(item['protein_pdb'])
        template=Chem.SDMolSupplier(str(item['template_sdf']),removeHs=False)[0]
        if template is None:raise ValueError('Unreadable independent template')
        context[rid]=(protein,contacts(template,protein))
        for key in ('protein_pdb','template_sdf'):
            p=Path(item[key]);hashes[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest()
    features=[]
    for row in result['ranked']:
        protein,target=context[row['receptor_id']];query=contacts(molecules[row['pose_id']],protein)
        features.append({'pose_id':row['pose_id'],'receptor_id':row['receptor_id'],
            'steric_pass':row['steric']['passes'],'cnn_pose_score':row['cnn_pose_score'],
            'contact_tanimoto':tanimoto(query,target),'pose_residues':sorted(query),
            'template_residues':sorted(target),'intersection_count':len(query&target),
            'union_count':len(query|target)})
    features.sort(key=lambda r:(not r['steric_pass'],-r['contact_tanimoto'],-r['cnn_pose_score'],r['pose_id']))
    return {'schema':'mitsukeru.template-residue-contact.v1','cutoff_angstrom':CUTOFF,
        'metric':'|pose residue contacts intersect template residue contacts| / |union|',
        'order':['steric_pass descending','contact_tanimoto descending','cnn_pose_score descending','pose_id ascending'],
        'input_sha256':hashes,'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'chosen_pose_id':features[0]['pose_id'],'ranked':features}



