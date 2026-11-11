from pathlib import Path
import json
import numpy as np
from Bio.PDB import PDBParser
from Bio.SeqUtils import seq1
from rdkit import Chem
from rdkit.Chem import rdMolAlign
research=Path(__file__).resolve().parents[2]/"research/docking-methods-2026-11-09"
# GeoDock: receptor-aligned C-alpha displacement and native C-alpha contact recall.
parser=PDBParser(QUIET=True)
ref=parser.get_structure("source",research/"GeoDock/4ZQK.pdb")[0]
def evaluate_geodock(name):
    pred=parser.get_structure("prediction",research/"GeoDock/execution"/name)[0]

    def residues(chain):
        return [r for r in chain if r.id[0]==" " and all(atom in r for atom in ("N","CA","C"))]

    def coords(rows):
        return np.array([r["CA"].coord for r in rows],dtype=float)

    references=[residues(ref[c]) for c in "AB"]
    predictions=[residues(pred[c]) for c in "AB"]
    for reference,prediction in zip(references,predictions):
        assert "".join(seq1(r.resname) for r in reference)=="".join(seq1(r.resname) for r in prediction)
    ra,rb=map(coords,references)
    pa,pb=map(coords,predictions)
    u,_,vt=np.linalg.svd((pa-pa.mean(0)).T@(ra-ra.mean(0)))
    orientation=np.eye(3)
    orientation[-1,-1]=np.linalg.det(u@vt)
    rotation=u@orientation@vt
    ta=(pa-pa.mean(0))@rotation+ra.mean(0)
    tb=(pb-pa.mean(0))@rotation+ra.mean(0)
    native_dist=np.linalg.norm(ra[:,None,:]-rb[None,:,:],axis=2)
    pred_dist=np.linalg.norm(pa[:,None,:]-pb[None,:,:],axis=2)
    native=native_dist<=8
    return {"scope":"Bound-input PD-L1/PD-1 4ZQK reproduction. Training overlap unexcluded. C-alpha-only independent metrics.",
            "source_prediction":name,
            "partner_residue_counts":[len(ra),len(rb)],
            "partner_A_CA_fit_rmsd":float(np.sqrt(np.mean(np.sum((ta-ra)**2,axis=1)))),
            "partner_B_CA_rmsd_after_A_fit":float(np.sqrt(np.mean(np.sum((tb-rb)**2,axis=1)))),
            "native_interpartner_CA_contacts_8A":int(native.sum()),
            "native_CA_contact_recall_8A":float(np.mean(pred_dist[native]<=8)),
            "predicted_interpartner_CA_contacts_8A":int((pred_dist<=8).sum())}

for variant,output in [("mitsukeru-PD1-PDL1.pdb","independent-evaluation.json"),
                       ("mitsukeru-PD1-PDL1-OpenMM.pdb","openmm-independent-evaluation.json")]:
    out=evaluate_geodock(variant)
    (research/"GeoDock/execution"/output).write_text(json.dumps(out,indent=2))
    print("GEODOCK",json.dumps(out),flush=True)
# Protenix: map-preserving ligand reconstruction; receptor-frame symmetry-aware RMSD.
root=research/"Protenix-Dock/execution"
data=json.loads((root/"5s8i_ligand_prepared-prepared-ligand-0_out.json").read_text())
params=Chem.SmilesParserParams();params.removeHs=False
mol=Chem.MolFromSmiles(data["mapped_smiles"],params)
atom_map=[a.GetAtomMapNum()for a in mol.GetAtoms()]
assert sorted(atom_map)==list(range(1,mol.GetNumAtoms()+1))
native=Chem.SDMolSupplier(str(root/"5s8i_ligand_prepared.sdf"),removeHs=True)[0]
for atom in mol.GetAtoms():atom.SetAtomMapNum(0)
assert Chem.MolToSmiles(Chem.RemoveHs(mol))==Chem.MolToSmiles(native)
rows=[]
with Chem.SDWriter(str(root/"reconstructed-poses.sdf"))as writer:
 for rank,row in enumerate(data["poses"],1):
  pose=Chem.Mol(mol);conf=Chem.Conformer(pose.GetNumAtoms())
  for i,mapping in enumerate(atom_map):conf.SetAtomPosition(i,row["ligand"]["xyz"][mapping-1])
  pose.AddConformer(conf);pose=Chem.RemoveHs(pose)
  writer.write(pose)
  rows.append({"returned_rank":rank,"rmsd_angstrom":rdMolAlign.CalcRMS(pose,native),"energy":row["energy"],"pscore":row["pscore"]})
out={"scope":"Supplied 5S8I known-pocket redocking; 16 walkers, no independent oncology or affinity qualification; raw receptor-frame heavy-atom RMSD without ligand superposition","poses":rows,"first_rmsd_angstrom":rows[0]["rmsd_angstrom"],"best_rmsd_angstrom":min(x["rmsd_angstrom"]for x in rows),"native_best_pose_index":data["best_pose"]["index"],"affinity_disabled":True}
(root/"independent-evaluation.json").write_text(json.dumps(out,indent=2))
print("PROTENIX",json.dumps({k:v for k,v in out.items()if k!="poses"}),flush=True)
