"""Pin primary CCD ligand structures and verify stereochemical identifiers."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen
import json
from rdkit import Chem
from rdkit.Chem import inchi

data = [
 ("EGFR","Gefitinib","2ITY","IRE"), ("EGFR","Erlotinib","1M17","AQ4"),
 ("EGFR","Lapatinib","1XKK","FMM"), ("EGFR","TAK-285","3POZ","03P"),
 ("ERBB2","SYR127063","3PP0","03Q"), ("KIT","Imatinib","1T46","STI"),
 ("ALK","Crizotinib","2XP2","VGH"), ("ESR1","4-Hydroxytamoxifen","3ERT","OHT"),
 ("BRAF","Sorafenib","1UWH","BAX"), ("AKT1","4EJN ligand","4EJN","0R4"),
 ("PIK3CA","Alpelisib","4JPS","1LT"), ("KRAS","MRTX1133","7RPZ","6IC"),
 ("MET","8AU3 ligand","8AU3","3E8"), ("MET","Savolitinib","6SDE","V0L"),
]
dest = Path('tests/results/reference-ligand-sources')
dest.mkdir(parents=True,exist_ok=True)

def get(row):
    target,name,pdb,code=row
    url="https://data.rcsb.org/rest/v1/core/chemcomp/"+code
    raw=urlopen(url,timeout=30).read()
    item=json.loads(raw)
    descriptor=item["rcsb_chem_comp_descriptor"]
    mol=Chem.MolFromSmiles(descriptor.get("SMILES_stereo") or descriptor["SMILES"])
    assert mol is not None and len(Chem.GetMolFrags(mol))==1 and mol.GetNumHeavyAtoms()>=15
    smiles=Chem.MolToSmiles(mol)
    assert inchi.MolToInchiKey(mol)==descriptor["InChIKey"], (name,code)
    (dest/(code+".json")).write_bytes(raw)
    return {"target":target,"name":name,"pdb":pdb,"ccd":code,"smiles":smiles,"inchikey":descriptor["InChIKey"],
            "source":"https://www.rcsb.org/structure/"+pdb,"descriptor_sha256":sha256(raw).hexdigest()}

with ThreadPoolExecutor(max_workers=5) as pool:
    records=list(pool.map(get,data))
assert len({x['inchikey'] for x in records})==len(records)
Path("app/web/reference-ligands.js").write_text("export const referenceLigands = "+json.dumps(records,indent=2)+";\n",encoding="utf8")
(dest/'1M17.pdb').write_bytes(urlopen("https://files.rcsb.org/download/1M17.pdb",timeout=30).read())
(dest/'AQ4_ideal.sdf').write_bytes(urlopen("https://files.rcsb.org/ligands/download/AQ4_ideal.sdf",timeout=30).read())
print("Verified",len(records),"CCD records across",len({r['target'] for r in records}),"targets")
