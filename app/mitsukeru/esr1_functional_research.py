"""Experimental single-assay ESR1 antagonist ranking; not a production decision model."""
import hashlib
import math
from pathlib import Path

MODEL_SHA256 = 'e597d200ab0d10a65bf698edcc465b01bc7e1ba5d14bd83e16139313003bdbbe'
SOURCE_SHA256 = '1f50ef6bf66b8e987f056a2d2528f1d5a9031ad542ddc97f8ee2fbfd651c8de3'
ENDPOINT = 'PubChem AID 743080 ESR1 antagonist functional assay'
DEFAULT_MODEL = Path(__file__).resolve().parents[1] / 'models/esr1-functional/antagonism.joblib'

class ESR1FunctionalResearchRanker:
    """Fixed screening score and research calibration; applicability domain unvalidated."""
    def __init__(self, model_path=None):
        from joblib import load
        path = Path(model_path) if model_path is not None else DEFAULT_MODEL
        if not path.is_file():
            raise FileNotFoundError(f'Research ranker artifact not found: {path}')
        if hashlib.sha256(path.read_bytes()).hexdigest() != MODEL_SHA256:
            raise ValueError('Research ranker artifact digest mismatch')
        bundle = load(path)
        if bundle.get('feature') != 'Morgan radius2 1024' or 'classifier' not in bundle:
            raise ValueError('Invalid research ranker artifact contract')
        self.classifier = bundle['classifier']
        self.calibration = bundle.get('calibration')

    def predict(self, smiles):
        import numpy as np
        from rdkit import Chem
        from rdkit.Chem import rdFingerprintGenerator
        if not isinstance(smiles, str) or not smiles.strip() or len(smiles)>10000:
            raise ValueError('Provide a nonempty valid SMILES string')
        mol = Chem.MolFromSmiles(smiles)
        if mol is None:
            raise ValueError('Invalid SMILES string')
        parts = Chem.GetMolFrags(mol, asMols=True, sanitizeFrags=True)
        if not parts:
            raise ValueError('Molecule has no fragments')
        mol = max(parts, key=lambda m: (m.GetNumHeavyAtoms(), Chem.MolToSmiles(m)))
        if not 5 <= mol.GetNumHeavyAtoms() <= 150 or any(a.GetAtomicNum()==0 or a.HasQuery() for a in mol.GetAtoms()):
            raise ValueError('Molecule is outside the 5–150 heavy atom complete-molecule scope')
        generator=rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=1024)
        x=np.asarray(generator.GetFingerprint(mol),dtype=np.float32).reshape(1,-1)
        score=float(self.classifier.decision_function(x)[0])
        probability=float(self.calibration.predict_proba([[score]])[0,1]) if self.calibration is not None else None
        if not math.isfinite(score) or (probability is not None and not math.isfinite(probability)):
            raise ValueError('Non-finite model output')
        return {'status':'experimental','endpoint':ENDPOINT,'canonical_parent_smiles':Chem.MolToSmiles(mol,isomericSmiles=True),
                'ranking_score':score,'research_calibrated_probability':probability,
                'applicability_domain':'not validated; no in-domain determination',
                'decision':'not provided','model_sha256':MODEL_SHA256,'source_archive_sha256':SOURCE_SHA256,
                'limitations':'Single curated assay; calibration and 0.5 decision threshold are not qualified for new chemistry or assay shifts. This is not Kd, a clinical prediction, or a production decision.'}

def main():
    import argparse
    import json
    parser=argparse.ArgumentParser(description='Experimental ESR1 functional antagonist research score')
    parser.add_argument('smiles',help='Molecule as SMILES')
    parser.add_argument('--model',help='Path to the frozen model artifact')
    args=parser.parse_args()
    try:
        print(json.dumps(ESR1FunctionalResearchRanker(args.model).predict(args.smiles),indent=2,allow_nan=False))
    except (ValueError, FileNotFoundError) as error:
        parser.exit(2,f'Error: {error}\n')

if __name__=='__main__':
    main()
