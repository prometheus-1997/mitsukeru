import json
from pathlib import Path
from rdkit import Chem
r=Path('E:/Codex-Projects/MetaStability-x-Mitsukeru-v2/app');mol=Chem.SDMolSupplier(str(r/'data/docking/2ITY/template-gefitinib.sdf'),removeHs=True)[0];Path('E:/Codex-Projects/Mitsureku v2/release-work/tests/gefitinib-input.json').write_text(json.dumps({'smiles':Chem.MolToSmiles(mol)}))
