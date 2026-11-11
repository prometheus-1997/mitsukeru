"""Portable inference contracts, with no historical experiment assets mounted."""
import ast,hashlib,http.client,importlib,json,os
from pathlib import Path
import sys,tempfile,threading,unittest
from unittest.mock import patch

WORK=Path(__file__).resolve().parents[1];APP=WORK/'app'
sys.path[:0]=[str(APP),str(APP/'scripts')]


class PortableBackendTests(unittest.TestCase):
    def setUp(self):
        (WORK/'temp').mkdir(exist_ok=True)
        self.temp=tempfile.TemporaryDirectory(dir=WORK/'temp');self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)/'app';self.root.mkdir()

    def test_release_runtime_never_falls_back_to_historical_sibling(self):
        from mitsukeru.runtime_paths import python_executable,site_packages
        marker=self.root/'data/provenance/release-runtime.json';marker.parent.mkdir(parents=True);marker.write_text('{}')
        historic=self.root.parent/'execution-2026-11-04-extended/envs/terra-dock/Scripts/python.exe'
        historic.parent.mkdir(parents=True);historic.write_bytes(b'not portable')
        with patch.dict(os.environ,{},clear=True):
            with self.assertRaises(FileNotFoundError):python_executable(self.root)
            with self.assertRaises(FileNotFoundError):site_packages(self.root)
            portable=self.root.parent/'runtime/python/python.exe';portable.parent.mkdir(parents=True);portable.write_bytes(b'runtime')
            packages=portable.parent/'Lib/site-packages';packages.mkdir(parents=True)
            self.assertEqual(python_executable(self.root),portable)
            self.assertEqual(site_packages(self.root),packages)

    def test_esr1_inference_uses_pinned_model_and_tiny_provenance(self):
        from mitsukeru.esr1_functional_jobs import execute,MODEL,SOURCE,PROVENANCE_SHA256
        from mitsukeru.esr1_functional_research import SOURCE_SHA256,ESR1FunctionalResearchRanker
        snapshot=self.root/'snapshot.json';snapshot.write_text(json.dumps({'schema':'mitsukeru.esr1-functional-input.v1',
            'study_id':'research','revision':1,'target':'ESR1','variant':'WT','candidates':[{'id':'one','name':'Aspirin','smiles':'CC(=O)Oc1ccccc1C(=O)O'}]}))
        spec={'artifact_path':str(snapshot),'archived_dependencies':{MODEL:str(APP/MODEL),SOURCE:str(APP/SOURCE)}}
        result=execute(spec)
        self.assertEqual(result['source_sha256'],SOURCE_SHA256)
        self.assertEqual(result['source_provenance_sha256'],PROVENANCE_SHA256)
        self.assertEqual(len(result['candidates']),1)
        self.assertLess((APP/SOURCE).stat().st_size,4096)
        tampered=self.root/'model.joblib';tampered.write_bytes(b'not trusted pickle')
        with patch('joblib.load') as unpickle:
            with self.assertRaisesRegex(ValueError,'digest mismatch'):ESR1FunctionalResearchRanker(tampered)
            unpickle.assert_not_called()

    def test_packaged_compute_proof_has_no_old_output_dependency(self):
        import workbench_acceleration as helper
        proof=helper.submission_proof(APP)
        self.assertTrue(proof['files'])
        self.assertTrue(all(p.startswith('data/validation/compute-policy/') for p in proof['files']))
        record=helper.verify_archived(proof,{p:str(APP/p) for p in proof['files']})
        self.assertFalse(record['qualified'])
        self.assertFalse(record['reverse_order_auto_over_cpu1_time_ratio']>1.05)

    def test_seed_registers_packaged_baseline_without_training_files(self):
        import shutil
        from mitsukeru.foundation import Foundation
        from mitsukeru.seed import seed
        model=self.root/'models/Davis-HIT-kernel-model.npz';model.parent.mkdir()
        shutil.copyfile(WORK.parent/'build/models/Davis-HIT-kernel-model.npz',model)
        provenance=self.root/'data/provenance/hit-kernel.json';provenance.parent.mkdir(parents=True)
        shutil.copyfile(APP/'data/provenance/hit-kernel.json',provenance)
        f=Foundation(self.root,autostart=False)
        try:
            registered=seed(f);self.assertEqual(len(registered),1)
            artifact=f.artifact(registered[0],verify=True)
            self.assertTrue(artifact['name'].startswith('Oncology binding'))
            self.assertEqual(artifact['metadata']['dependencies'][0]['path'],'data/provenance/hit-kernel.json')
            self.assertFalse((self.root/'data/PTEN-train500.csv').exists())
            self.assertFalse((self.root/'outputs').exists())
        finally:f.close()

    def test_workspace_state_and_snapshot_roots_stay_separate(self):
        from mitsukeru.foundation import Foundation
        for workspace in ('one','two'):
            state=self.root/'runtime-userdata/workspaces'/workspace/'state'
            f=Foundation(self.root,autostart=False,state_root=state)
            try:
                self.assertEqual(f.workspace_data_root,state.parent/'data')
                self.assertTrue(f.workspace_data_root.is_relative_to(self.root))
            finally:f.close()
        self.assertNotEqual(self.root/'runtime-userdata/workspaces/one/data',self.root/'runtime-userdata/workspaces/two/data')

    def test_internal_backend_requires_gateway_key(self):
        from mitsukeru.foundation import Foundation
        from mitsukeru.server import create_server
        f=Foundation(self.root,autostart=False);server=create_server(f,0,internal_access_token='isolated-secret')
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            conn=http.client.HTTPConnection('127.0.0.1',server.server_port)
            conn.request('GET','/api/jobs');response=conn.getresponse();self.assertEqual(response.status,403);response.read();conn.close()
            conn=http.client.HTTPConnection('127.0.0.1',server.server_port)
            conn.request('GET','/api/jobs',headers={'X-Mitsukeru-Internal-Key':'isolated-secret'})
            response=conn.getresponse();self.assertEqual(response.status,200);response.read();conn.close()
        finally:server.shutdown();server.server_close();thread.join();f.close()

    def test_extracted_coordinate_reader_is_algorithmically_identical(self):
        # Original source is used only as a parity fixture, never imported.
        original=WORK.parent/'build/scripts/benchmark_docking_poses.py'
        old={n.name:ast.dump(n,include_attributes=False) for n in ast.parse(original.read_text()).body if isinstance(n,ast.FunctionDef)}
        new={n.name:ast.dump(n,include_attributes=False) for n in ast.parse((APP/'scripts/receptor_frame.py').read_text()).body if isinstance(n,ast.FunctionDef)}
        for name in ('molecules','receptor_atoms'):self.assertEqual(old[name],new[name])

    def test_complete_curated_import_closure_loads_without_old_data(self):
        inventory=json.loads((WORK/'backend-runtime-inventory.json').read_text())
        for relative in inventory['backend_modules']:
            importlib.import_module(relative[:-3].replace('/','.').replace('.__init__',''))
        for relative in inventory['required_script_closure']:
            importlib.import_module(Path(relative).stem)
        self.assertNotIn('scripts/benchmark_docking_poses.py',inventory['required_script_closure'])
        for relative in inventory['backend_modules']+inventory['required_script_closure']:
            self.assertNotIn('outputs/',(APP/relative).read_text(encoding='utf8'))


if __name__=='__main__':unittest.main(verbosity=2)
