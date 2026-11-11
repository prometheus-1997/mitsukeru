"""Contracts and independent geometry controls for bounded pocket screening."""
import copy
import json
from pathlib import Path
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from rdkit import Chem
from rdkit.Chem import AllChem

WORK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORK/'app'))
from mitsukeru.fragment_design import enumerate_candidates
from mitsukeru import pocket_design as design


def synthetic():
    residue = {'id': 'polymer:A:10:A:GLY', 'residue_name': 'GLY', 'author_chain_id': 'A',
               'author_residue_number': 10, 'insertion_code': 'A', 'selected_altloc': 'B',
               'canonical_position': None, 'mapping_status': 'unmapped_sifts_residue'}
    return {'xyz': np.asarray([[20., 0., 0.]]), 'radii': np.asarray([1.7]),
            'atoms': [{'residue_id': residue['id'], 'element': 'C'}],
            'profile': [residue], 'spheres': np.asarray([[0., 0., 0., 8.]]), 'provenance': {}}


class PocketDesignTests(unittest.TestCase):
    def test_legacy_schema_unchanged(self):
        result = enumerate_candidates({'scaffold': 'c1ccccc1[*:1]', 'fragments': ['[*:1]C', '[*:1]C']})
        self.assertEqual(set(result), {'scaffold', 'candidates', 'scope'})
        self.assertEqual(len(result['candidates']), 1)
        self.assertNotIn('pocket_pose', result['candidates'][0])

    def test_requires_trusted_provider_and_strict_identity(self):
        body = {'scaffold': 'C[*:1]', 'fragments': ['[*:1]C'],
                'pocket': {'target': 'EGFR', 'structure_id': '2ITY', 'pocket_id': 1}}
        with self.assertRaisesRegex(ValueError, 'Verified structure'):
            enumerate_candidates(body)
        for bad in ({}, {'target': 'EGFR', 'structure_id': '../x', 'pocket_id': True},
                    {'target': 'EGFR', 'structure_id': '2ITY', 'pocket_id': 0},
                    body['pocket'] | {'coordinates': [[0,0,0]]}):
            with self.assertRaises(ValueError): design.load_pocket(None, bad)

    def test_vdw_clash_and_containment_controls(self):
        context = synthetic(); ligand_radius = np.asarray([1.7])
        outcomes = design._measure(np.asarray([[[0.,0.,0.]], [[20.,0.,0.]], [[100.,0.,0.]]]), ligand_radius, context)
        self.assertTrue(outcomes[0][1]['passed'])
        self.assertFalse(outcomes[1][1]['passed'])
        self.assertEqual(outcomes[1][1]['severe_clash_atom_pairs'], 1)
        self.assertFalse(outcomes[2][1]['passed'])
        self.assertEqual(outcomes[2][1]['contained_heavy_atom_fraction'], 0)

    def test_rotations_preserve_distances_and_stereochemistry(self):
        rotations = design._rotations()
        self.assertEqual(len(rotations), 24)
        for matrix in rotations:
            self.assertAlmostEqual(np.linalg.det(matrix), 1.)
            np.testing.assert_allclose(matrix@matrix.T, np.eye(3))

    def test_deposited_uppercase_multicharacter_element(self):
        expected=Chem.GetPeriodicTable().GetRvdw(12)
        self.assertEqual(design._radii(['MG'])[0],expected)
        self.assertEqual(design._radii(['CL'])[0],Chem.GetPeriodicTable().GetRvdw(17))

    def test_pose_sdf_same_identity_finite_and_residue_nulls(self):
        candidate = {'smiles': 'C[C@H](O)c1ccccc1'}
        result = design.screen_candidate(candidate, synthetic())
        self.assertEqual(result['status'], 'accepted')
        molecule = Chem.MolFromMolBlock(result['sdf'].split('$$$$')[0], removeHs=True)
        self.assertEqual(Chem.MolToSmiles(molecule, isomericSmiles=True), candidate['smiles'])
        self.assertTrue(np.isfinite([a['xyz'] for a in result['atom_coordinates_angstrom']]).all())
        contact = result['residue_contacts'][0]
        self.assertIsNone(contact['canonical_position'])
        self.assertEqual(contact['insertion_code'], 'A')
        self.assertEqual(contact['selected_altloc'], 'B')

    def test_no_forced_acceptance_and_unsupported_chemistry(self):
        blocked = synthetic(); blocked['xyz'] = np.asarray([[0.,0.,0.]])
        blocked['radii'] = np.asarray([20.])
        result = design.screen_candidate({'smiles': 'c1ccccc1C'}, blocked)
        self.assertEqual(result['status'], 'rejected')
        self.assertGreater(result['screening']['severe_clash_atom_pairs'], 0)
        for smiles in ('[Na+]', '[Fe]', '[CH3]'):
            self.assertEqual(design.screen_candidate({'smiles': smiles}, synthetic())['status'], 'unsupported')

    def test_deterministic_coordinates(self):
        one = design.screen_candidate({'smiles': 'c1ccccc1CC'}, synthetic())
        two = design.screen_candidate({'smiles': 'c1ccccc1CC'}, synthetic())
        self.assertEqual(one['pose_sha256'], two['pose_sha256'])

    def test_nonfinite_geometry_rejected(self):
        molecule = Chem.AddHs(Chem.MolFromSmiles('CCO')); AllChem.EmbedMolecule(molecule, randomSeed=1)
        molecule.GetConformer().SetAtomPosition(0, [float('nan'), 0, 0])
        self.assertFalse(design.geometry_checks(molecule, 0)['finite_coordinates'])

    def test_large_organic_has_no_heavy_atom_cap(self):
        with patch.object(AllChem,'EmbedMultipleConfs',return_value=[]):
            result=design.screen_candidate({'smiles':'C'*61},synthetic())
        self.assertEqual(result['status'],'rejected')
        self.assertEqual(result['reason'],'No conformer embedded')

    def test_embedding_failure_rejects_only_that_candidate(self):
        with patch.object(AllChem,'EmbedMultipleConfs',side_effect=RuntimeError('embedding failed')):
            result=design.screen_candidate({'smiles':'CCO'},synthetic())
        self.assertEqual(result['status'],'rejected')
        self.assertIn('embedding failed',result['reason'].lower())

    def test_more_than_24_products_have_no_new_cap(self):
        candidates=[{'smiles':'C'*n} for n in range(1,31)]
        with patch.object(design,'load_pocket',return_value=synthetic()), patch.object(design,'screen_candidate',return_value={'status':'rejected'}) as screen:
            result=design.condition_candidates({'candidates':candidates},None,{})
        self.assertEqual(screen.call_count,30)
        self.assertEqual(result['pocket_design']['counts']['rejected'],30)

    def test_invalid_sphere_geometry(self):
        selection = {'target':'EGFR','structure_id':'2ITY','pocket_id':1}
        def line(x):
            return 'ATOM      1    O STP     1    '+f'{x:8.3f}{0.:8.3f}{0.:8.3f}'+'    0.00     3.44\n'
        for spheres in ('', line(float('nan'))):
            provider=SimpleNamespace(pocket=lambda *a: ({},{}), geometry=lambda *a:{}, spheres=lambda *a:spheres)
            with self.assertRaises(ValueError):design.load_pocket(provider,selection)


if __name__ == '__main__': unittest.main()
