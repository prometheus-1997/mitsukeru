"""Pinned-model precision regression and strict adversarial receipt validation."""
import copy
import hashlib
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np
from threadpoolctl import threadpool_limits,threadpool_info

WORK=Path(__file__).resolve().parents[1];sys.path.insert(0,str(WORK/'app'))
from mitsukeru.affinity import AffinityModel,Circuit
from mitsukeru import chemistry

PACKAGE=Path(r'E:\Codex-Projects\MetaStability-x-Mitsukeru-v2\app')
COHORT=WORK.parent/'build/data/phase4/cohort.json'
GEFITINIB='COc1cc2ncnc(Nc3ccc(F)c(Cl)c3)c2cc1OCCCN1CCOCC1'


def same(a,b):
    if type(a) in (int,float) and type(b) in (int,float):return math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-10)
    if isinstance(a,dict) and isinstance(b,dict):return a.keys()==b.keys() and all(same(a[k],b[k]) for k in a)
    if isinstance(a,list) and isinstance(b,list):return len(a)==len(b) and all(same(x,y) for x,y in zip(a,b))
    return type(a)==type(b) and a==b


class AffinityPrecisionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model=AffinityModel(PACKAGE)
        cls.out=WORK/'tests/results/Linuxparity';cls.out.mkdir(parents=True,exist_ok=True)

    def test_all_fifty_original_supported_holdouts(self):
        digest=hashlib.sha256(COHORT.read_bytes()).hexdigest()
        self.assertEqual(digest,self.model.bundle['cohort_sha256'])
        rows=[r for r in json.loads(COHORT.read_text())['rows'] if r['split']=='test' and self.model.bundle['rows'].get(r['model_row'],{}).get('status')=='available']
        self.assertEqual(len(rows),50)
        records=[];precise=self.model.circuit.predict_float64
        for row in rows:
            self.model.circuit.predict_float64=self.model.circuit.predict
            with threadpool_limits(limits=4):before=self.model.predict(row['smiles'],row['target'],row['variant'])
            self.model.circuit.predict_float64=precise
            default=self.model.predict(row['smiles'],row['target'],row['variant'])
            with threadpool_limits(limits=1):one=self.model.predict(row['smiles'],row['target'],row['variant'])
            with threadpool_limits(limits=4):four=self.model.predict(row['smiles'],row['target'],row['variant'])
            self.assertTrue(same(default,one));self.assertTrue(same(default,four))
            for key in before:
                if key not in ('pKd','Kd_nM','pKd_interval','hit_probability'):self.assertEqual(before[key],default[key],key)
            records.append({'id':row['id'],'target':row['target'],'variant':row['variant'],'scaffold_group':row['scaffold_group'],
                'label_pKd':row['pKd'],'original_fp32':before,'corrected_fp64':default,
                'pKd_absolute_drift':abs(before['pKd']-default['pKd']),'tight_default_1_4_parity':True})
        self.model.circuit.predict_float64=precise
        def metrics(key):
            error=np.asarray([r[key]['pKd']-r['label_pKd'] for r in records]);return {'MAE_pKd':float(np.mean(np.abs(error))),'RMSE_pKd':float(np.sqrt(np.mean(error**2)))}
        result={'schema':'mitsukeru.affinity-precision-regression.v1','cohort_sha256':digest,
            'model_sha256':self.model.sha,'arrays_sha256':self.model.bundle['arrays_sha256'],'rows':records,
            'supported_heldout_rows':50,'maximum_pKd_absolute_drift':max(r['pKd_absolute_drift'] for r in records),
            'fp32_metrics':metrics('original_fp32'),'fp64_metrics':metrics('corrected_fp64'),
            'identities_domain_classification_similarity_training_membership_scaffold_support_exact':True,
            'thread_default_1_4_tight_parity':True,'validator_rel_abs_tolerance':1e-10,
            'threadpools':threadpool_info(),'correction':'Same pinned FP32 weights; only neural inference accumulation promoted to FP64. Training unchanged; no tolerance relaxation.'}
        (self.out/'fifty-holdout-precision-regression.json').write_text(json.dumps(result,indent=2)+'\n')

    def test_five_supported_wt_gefitinib_outputs_and_panel(self):
        model=self.model;values={}
        for threads in (None,1,4):
            with threadpool_limits(limits=threads):
                values[str(threads)]={'predictions':{t:model.predict(GEFITINIB,t) for t in model.bundle['target_names'] if model.bundle['rows'].get(t,{}).get('status')=='available'},
                    'specificity':chemistry.specificity_panel(model,GEFITINIB,'EGFR')}
        self.assertEqual(len(values['1']['predictions']),5)
        self.assertTrue(same(values['None'],values['1']));self.assertTrue(same(values['None'],values['4']))
        (self.out/'gefitinib-five-wt-precision-regression.json').write_text(json.dumps(values,indent=2)+'\n')

    def test_material_tampering_and_identity_changes_remain_rejected(self):
        from rdkit import Chem
        canonical=Chem.MolToSmiles(Chem.MolFromSmiles(GEFITINIB))
        snapshot={'study_id':'precision','revision':1,'context':{'target':'EGFR','variant':'WT'},'candidates':[{'id':'one','name':'Gefitinib','smiles':canonical}]}
        (WORK/'temp').mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=WORK/'temp') as temp:
            path=Path(temp)/'snapshot.json';path.write_text(json.dumps(snapshot))
            baseline=chemistry.analyze(path,PACKAGE/'models/Davis-HIT-kernel-model.npz',self.model)
            chemistry.validate_result(baseline,path,PACKAGE/'models/Davis-HIT-kernel-model.npz',self.model)
            mutations=[('specificity_pKd',lambda c:c['specificity']['panel'][1].__setitem__('pKd',c['specificity']['panel'][1]['pKd']+.001)),
                ('specificity_interval',lambda c:c['specificity']['panel'][1]['pKd_interval'].__setitem__(0,c['specificity']['panel'][1]['pKd_interval'][0]+.001)),
                ('affinity_pKd',lambda c:c['affinity'].__setitem__('pKd',c['affinity']['pKd']+.001)),
                ('affinity_Kd',lambda c:c['affinity'].__setitem__('Kd_nM',c['affinity']['Kd_nM']+.001)),
                ('source_hash',lambda c:c['affinity'].__setitem__('model_sha256','0'*64)),
                ('domain',lambda c:c['affinity'].__setitem__('status','estimated' if c['affinity']['status']!='estimated' else 'out_of_domain')),
                ('training_membership',lambda c:c['affinity'].__setitem__('training_compound',not c['affinity']['training_compound'])),
                ('panel_gene',lambda c:c['specificity']['panel'][1].__setitem__('target','EGFR')),
                ('selectivity_claim',lambda c:c['specificity'].__setitem__('selectivity_claim',True)),
                ('threshold',lambda c:c['binding'].__setitem__('threshold',c['binding']['threshold']+.001)),
                ('classification',lambda c:c['binding'].__setitem__('above_threshold',not c['binding']['above_threshold'])),
                ('nonfinite',lambda c:c['specificity']['panel'][1].__setitem__('pKd',float('nan')))]
            records=[]
            for name,mutate in mutations:
                tampered=copy.deepcopy(baseline);mutate(tampered['candidates'][0])
                with self.assertRaises(ValueError):chemistry.validate_result(tampered,path,PACKAGE/'models/Davis-HIT-kernel-model.npz',self.model)
                records.append({'tamper':name,'rejected':True})
            (self.out/'strict-tamper-regression.json').write_text(json.dumps({'baseline_validates':True,'validator_tolerance_unchanged':1e-10,'tampering_tests':records},indent=2)+'\n')

    def test_weights_and_training_arithmetic_unchanged(self):
        self.assertTrue(all(a.dtype==np.float32 for a in self.model.circuit.arrays.values()))
        self.model.verify()
        circuit=Circuit();circuit.arrays={'w0':np.eye(2,dtype=np.float32),'b0':np.zeros(2,np.float32),
            'w1':np.eye(2,dtype=np.float32),'b1':np.zeros(2,np.float32),'w2':np.ones((2,1),np.float32),'b2':np.zeros(1,np.float32)}
        circuit.mean=0.;circuit.scale=1.;x=np.ones((1,2),np.float32)
        self.assertEqual(circuit.predict(x).dtype,np.float32)
        self.assertEqual(circuit.predict_float64(x).dtype,np.float64)


if __name__=='__main__':unittest.main()
