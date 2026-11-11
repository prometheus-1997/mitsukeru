import importlib.util,pathlib,unittest
from rdkit import Chem
from rdkit.Chem import AllChem
p=pathlib.Path(__file__).with_name('benchmark.py');spec=importlib.util.spec_from_file_location('bench',p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class ParityTests(unittest.TestCase):
 def setUp(self):
  self.a=Chem.AddHs(Chem.MolFromSmiles('CCO'));self.assertEqual(AllChem.EmbedMolecule(self.a,randomSeed=7),0)
 def test_same(self):self.assertTrue(m.same_pose(self.a,Chem.Mol(self.a),0.00011))
 def test_translation_rejected(self):
  b=Chem.Mol(self.a);c=b.GetConformer();p=c.GetAtomPosition(0);c.SetAtomPosition(0,(p.x+1,p.y,p.z));self.assertFalse(m.same_pose(self.a,b,0.00011))
 def test_wrong_identity_rejected(self):
  b=Chem.AddHs(Chem.MolFromSmiles('CCC'));AllChem.EmbedMolecule(b,randomSeed=7);self.assertFalse(m.same_pose(self.a,b,0.00011))
 def test_rank_disagreement_detected(self):
  d=m.compare([(0.9,-1),(0.8,-2)],[(0.7,-1),(0.8,-2)]);self.assertFalse(d['full_rank_equal']);self.assertEqual(d['pairwise_order_disagreements'],1)
 def test_bad_scores_rejected(self):
  with self.assertRaises(ValueError):m.compare([(float('nan'),1)],[(1,1)])
if __name__=='__main__':unittest.main()
