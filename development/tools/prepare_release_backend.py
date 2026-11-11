"""Stage inference-only manifests and apply portable backend integration."""
import hashlib,json,shutil
from pathlib import Path

PROJECT=Path(__file__).resolve().parents[2];BUILD=PROJECT/'build';APP=PROJECT/'release-work/app'
def sha(path):
    with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def load(path):return json.loads(Path(path).read_text(encoding='utf8'))
def save(relative,value):
    p=APP/relative;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(value,indent=2,allow_nan=False)+'\n',encoding='utf8');return p
def replace(relative,before,after):
    p=APP/relative;text=p.read_text(encoding='utf8')
    if after in text:return
    if before not in text:
        if after in text:return
        raise ValueError('Expected staged source text missing: '+relative+' '+before[:60])
    p.write_text(text.replace(before,after),encoding='utf8')
def compact(value):
    if isinstance(value,dict):return {k:compact(v) for k,v in value.items() if k not in ('predictions','test_predictions','test_observations','rows_raw','training_smiles','test_rows')}
    if isinstance(value,list):return [compact(v) for v in value]
    return value

def main():
    (APP/'mitsukeru/seed.py').write_text('''"""Register packaged immutable inference artifacts; never copy experiments."""
import json
from .foundation import Foundation,ROOT,sha

def seed(f):
 model=f.root/'models/Davis-HIT-kernel-model.npz';provenance=f.root/'data/provenance/hit-kernel.json'
 if not model.is_file() or not provenance.is_file():raise FileNotFoundError('Packaged baseline binding model or provenance is missing')
 record=json.loads(provenance.read_text(encoding='utf8'))
 if sha(model)!=record['model_sha256']:raise ValueError('Packaged baseline model integrity mismatch')
 metadata={'source':'Public Davis2011 matched biochemical panel; audited historical experiment','endpoint':'Kd <= 100 nM biochemical binding proxy','units':'raw kernel score; threshold0.15; not calibrated probability','scope':'Exploratory previously inspected evaluation. Uneven family support; not validated specificity, clinical efficacy or ADMET. KRAS/ESR1 absent.','metrics':record['metrics'],'targets':['EGFR','ERBB2','BRAF','ALK','MET','KIT','PIK3CA','AKT1'],'unsupported_targets':['KRAS','ESR1'],'dependencies':[{'path':provenance.relative_to(f.root).as_posix(),'sha256':sha(provenance)}]}
 return [f.register('model','Oncology binding HIT kernel / exploratory',model,metadata)]

if __name__=='__main__':
 f=Foundation(autostart=False)
 try:print(json.dumps({'registered':seed(f)},indent=2))
 finally:f.close()
''',encoding='utf8')
    validation={'affinity.json':'outputs/PHASE4-AFFINITY-BENCHMARK.json','binding.json':'outputs/affinity-censored-upgrade/benchmark.json',
        'admet.json':'outputs/PHASE5-ADMET-BENCHMARK.json','variants.json':'models/pten-upgrade/benchmark.json',
        'docking.json':'outputs/build2-validation-acceleration/docking/ablation-and-failure-analysis.json',
        'esr1-functional.json':'outputs/build2-validation-acceleration/affinity/lit-pcba-esr1-classifier-results.json'}
    for target,source in validation.items():save('data/validation/'+target,compact(load(BUILD/source)))
    for name,model,sources in (
        ('affinity','models/phase4/affinity.json',['data/phase4/cohort.json','data/phase4/protocol-locked.json','data/phase4/selection-locked.json','data/phase4/chembl-source-manifest.json']),
        ('binding','models/affinity-censored-upgrade/model.json',['data/affinity-censored-upgrade/cohort.json','data/affinity-censored-upgrade/protocol.json']),
        ('pten-upgrade','models/pten-upgrade/PTEN-activity.json',['models/pten-upgrade/protocol.json','models/pten-upgrade/selection-locked.json','models/pten-upgrade/training-lineage.json'])):
        save('data/provenance/'+name+'.json',{'schema':'mitsukeru.packaged-model-provenance.v1','model_path':model,'model_sha256':sha(BUILD/model),
            'historical_training_artifact_sha256':{s:sha(BUILD/s) for s in sources if (BUILD/s).is_file()},
            'scope':'Immutable historical training provenance; raw training/evaluation files are not required for inference and are not packaged.'})
    save('data/provenance/hit-kernel.json',{'schema':'mitsukeru.packaged-model-provenance.v1','model_sha256':sha(BUILD/'models/Davis-HIT-kernel-model.npz'),
        'metrics':{'pooled_BA':.8559029206088029,'macro_family_BA':.6762328625872096,'precision':170/388,'BA_CI95':[.8212775948414206,.8814098894555927]},
        'reference':'https://doi.org/10.1038/nbt.1990','scope':'Historical exploratory evaluation, not independent validation.'})
    provenance=save('data/provenance/esr1-functional.json',{'schema':'mitsukeru.esr1-functional-provenance.v1',
        'source_archive_sha256':'1f50ef6bf66b8e987f056a2d2528f1d5a9031ad542ddc97f8ee2fbfd651c8de3',
        'model_sha256':'e597d200ab0d10a65bf698edcc465b01bc7e1ba5d14bd83e16139313003bdbbe',
        'source':'LIT-PCBA AVE-unbiased public archive; PubChem AID743080','reference':'https://pubchem.ncbi.nlm.nih.gov/bioassay/743080',
        'endpoint':'ESR1 antagonist functional assay','scope':'Research ranking only. Original archive hash retained; training archive omitted from inference package.'})
    save('data/provenance/release-runtime.json',{'schema':'mitsukeru.portable-runtime.v1','python':'../runtime/python/python.exe','site_packages':'../runtime/python/Lib/site-packages','experiment_fallback_allowed':False})
    model=APP/'models/esr1-functional/antagonism.joblib';model.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(BUILD/'outputs/build2-validation-acceleration/affinity/lit-pcba-esr1-classifier.joblib',model)
    provenance_sha=sha(provenance)
    old_compute=BUILD/'outputs/build2-validation-acceleration/acceleration'
    benchmark=load(old_compute/'workbench-worker-context/benchmark.json')
    summary={'schema':'mitsukeru.packaged-compute-evidence.v1','worker_context':benchmark['worker_context'],
        'runs':[{k:r[k] for k in ('threads','model','native_seconds','end_to_end_seconds','comparison')} for r in benchmark['runs']],
        'original_evidence_sha256':sha(old_compute/'workbench-worker-context/benchmark.json')}
    evidence=save('data/validation/compute-policy/worker-benchmark.json',summary)
    qualification=load(old_compute/'workbench-host-qualification.json')
    qualification['original_qualification_sha256']=sha(old_compute/'workbench-host-qualification.json')
    qualification['evidence_sha256']={'data/validation/compute-policy/worker-benchmark.json':sha(evidence)}
    save('data/validation/compute-policy/worker-qualification.json',qualification)
    replace('scripts/workbench_acceleration.py',"PROOF_BASE='outputs/build2-validation-acceleration/acceleration'","PROOF_BASE='data/validation/compute-policy'")
    replace('scripts/workbench_acceleration.py',"QUALIFICATIONS=(PROOF_BASE+'/workbench-host-qualification.json', PROOF_BASE+'/host-qualification.json')","QUALIFICATIONS=(PROOF_BASE+'/worker-qualification.json',)")
    helper=APP/'scripts/workbench_acceleration.py';text=helper.read_text(encoding='utf8')
    if '\ndef profile_worker_context(' in text:helper.write_text(text.split('\ndef profile_worker_context(')[0]+'\n',encoding='utf8')
    policy=APP/'scripts/build2_acceleration_policy.py';text=policy.read_text(encoding='utf8')
    text=text.replace("BASE=ROOT/'outputs/build2-validation-acceleration/acceleration'","BASE=ROOT/'data/validation/compute-policy'").replace("QUALIFICATION=BASE/'host-qualification.json'","QUALIFICATION=BASE/'worker-qualification.json'")
    if '\ndef finalize_qualification(' in text:
        start=text.index('\ndef finalize_qualification(');end=text.index('\ndef acceleration_policy(',start);text=text[:start]+text[end:]
    if "\nif __name__=='__main__':" in text:text=text.split("\nif __name__=='__main__':")[0]+'\n'
    policy.write_text(text,encoding='utf8')
    replace('mitsukeru/esr1_functional_research.py',"/ 'outputs/build2-validation-acceleration/affinity/lit-pcba-esr1-classifier.joblib'","/ 'models/esr1-functional/antagonism.joblib'")
    replace('mitsukeru/esr1_functional_jobs.py',"MODEL='outputs/build2-validation-acceleration/affinity/lit-pcba-esr1-classifier.joblib'","MODEL='models/esr1-functional/antagonism.joblib'")
    replace('mitsukeru/esr1_functional_jobs.py',"SOURCE='outputs/build2-validation-acceleration/affinity/LIT-PCBA_AVE_unbiased.tar.gz'",f"SOURCE='data/provenance/esr1-functional.json'\nPROVENANCE_SHA256='{provenance_sha}'")
    replace('mitsukeru/esr1_functional_jobs.py','sha(source)!=SOURCE_SHA256','sha(source)!=PROVENANCE_SHA256')
    replace('mitsukeru/esr1_functional_jobs.py',"{'path':SOURCE,'sha256':SOURCE_SHA256}","{'path':SOURCE,'sha256':PROVENANCE_SHA256}")
    replace('mitsukeru/esr1_functional_jobs.py',"'source_sha256':SOURCE_SHA256}","'source_sha256':SOURCE_SHA256,'source_provenance_sha256':PROVENANCE_SHA256}")
    replace('mitsukeru/foundation.py','from .esr1_functional_jobs import FORMAT,MODEL,SOURCE','from .esr1_functional_jobs import FORMAT,MODEL,SOURCE,PROVENANCE_SHA256')
    replace('mitsukeru/foundation.py','deps.get(SOURCE)!=SOURCE_SHA256','deps.get(SOURCE)!=PROVENANCE_SHA256')
    # Workspace-relative inputs remain under app so archive and native path guards
    # can keep enforcing their existing project boundary.
    replace('mitsukeru/foundation.py',"self.root=pathlib.Path(root).resolve();self.state=pathlib.Path(state_root).resolve() if state_root is not None else self.root/'state'", "self.root=pathlib.Path(root).resolve();self.state=pathlib.Path(state_root).resolve() if state_root is not None else self.root/'state'\n  self.workspace_data_root=self.state.parent/'data' if state_root is not None else self.root/'data';self.workspace_data_root.mkdir(parents=True,exist_ok=True)")
    replace('mitsukeru/foundation.py',"env=os.environ.copy();env.update(environment(plan));", "from .runtime_paths import python_environment,python_executable\n  env=python_environment(self.root);env.update(environment(plan));")
    replace('mitsukeru/foundation.py',"[sys.executable,'-B','-m','mitsukeru.worker'", "[str(python_executable(self.root)),'-B','-m','mitsukeru.worker'")
    replace('mitsukeru/workflow.py',"self.root/'data/studies'","self.f.workspace_data_root/'studies'")
    replace('mitsukeru/esr1_functional_jobs.py',"workflow.root/'data/studies'","workflow.f.workspace_data_root/'studies'")
    replace('mitsukeru/docking_jobs.py',"root / \"data/studies\"","workflow.f.workspace_data_root / \"studies\"")
    replace('mitsukeru/docking_jobs.py',"return root.parent / \"execution-2026-11-04-extended/envs/terra-dock/Scripts/python.exe\"", "from .runtime_paths import python_executable\n    return python_executable(root)")
    replace('mitsukeru/docking_jobs.py',"root = run.parents[2]","root = Path(spec['application_root']).resolve()\n    if not run.resolve().is_relative_to(root): raise ValueError('Docking execution escaped application workspace')")
    replace('mitsukeru/docking_jobs.py',"env = os.environ | {", "from .runtime_paths import python_environment\n    env = python_environment(root) | {")
    replace('mitsukeru/docking_jobs.py',"\"PYTHONPATH\": str(Path(os.sys.executable).parent.parent / \"Lib/site-packages\")", "\"PYTHONPATH\": str(__import__('mitsukeru.runtime_paths',fromlist=['site_packages']).site_packages(root))")
    # Ship only aggregate validation summaries, not per-compound test records.
    replace('mitsukeru/server.py',"def create_server(f,port):","def create_server(f,port,internal_access_token=None):")
    replace('mitsukeru/server.py',"  def origin(self):\n", "  def origin(self):\n   if internal_access_token is not None:\n    import hmac\n    if not hmac.compare_digest(self.headers.get('X-Mitsukeru-Internal-Key',''),internal_access_token):raise PermissionError('Workspace gateway authentication required')\n")
    replace('mitsukeru/server.py',"outputs/PHASE5-ADMET-BENCHMARK.json","data/validation/admet.json")
    replace('mitsukeru/server.py',"models/pten-upgrade/benchmark.json","data/validation/variants.json")
    replace('mitsukeru/server.py',"outputs/PHASE4-PTEN-BENCHMARK.json","data/validation/variants.json")
    replace('mitsukeru/server.py',"outputs/affinity-censored-upgrade/benchmark.json","data/validation/binding.json")
    replace('mitsukeru/server.py',"outputs/PHASE4-AFFINITY-BENCHMARK.json","data/validation/affinity.json")
    for relative,block in (
        ('mitsukeru/foundation.py',"  self.workspace_data_root=self.state.parent/'data' if state_root is not None else self.root/'data';self.workspace_data_root.mkdir(parents=True,exist_ok=True)\n"),
        ('mitsukeru/server.py',"   if internal_access_token is not None:\n    import hmac\n    if not hmac.compare_digest(self.headers.get('X-Mitsukeru-Internal-Key',''),internal_access_token):raise PermissionError('Workspace gateway authentication required')\n")):
        path=APP/relative;text=path.read_text(encoding='utf8')
        text=text.replace(block+block,block);path.write_text(text,encoding='utf8')
    import ast
    jobs=ast.parse((APP/'mitsukeru/docking_jobs.py').read_text(encoding='utf8'))
    scripts=next(ast.literal_eval(n.value) for n in jobs.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='SCRIPTS' for t in n.targets))
    pending=list(scripts);closure=set()
    while pending:
        name=pending.pop()
        if name in closure:continue
        closure.add(name);path=APP/'scripts'/name
        for node in ast.walk(ast.parse(path.read_text(encoding='utf8'))):
            modules=[a.name for a in node.names] if isinstance(node,ast.Import) else [node.module] if isinstance(node,ast.ImportFrom) and node.level==0 and node.module else []
            for module in modules:
                candidate=module.split('.')[-1]+'.py'
                if (APP/'scripts'/candidate).is_file() and candidate not in closure:pending.append(candidate)
    required_models=['models/Davis-HIT-kernel-model.npz','models/phase4/affinity.json','models/phase4/affinity-arrays.npz',
        'models/affinity-censored-upgrade/model.json','models/affinity-censored-upgrade/arrays.npz','models/phase5-pkis2/candidate.json',
        'models/esr1-functional/antagonism.joblib']+['models/pten-upgrade/'+n for n in ['PTEN-activity.json','PTEN-activity.npz','feature-provenance.json','SaProt-features.npz']]
    required_models += ['models/phase5-admet/'+p.name for p in (BUILD/'models/phase5-admet').glob('*.json')]
    inventory={'schema':'mitsukeru.portable-backend-inventory.v1','application_root':'app','python_runtime':'runtime/python/python.exe',
        'required_script_closure':sorted('scripts/'+s for s in closure),'backend_modules':sorted('mitsukeru/'+p.name for p in (APP/'mitsukeru').glob('*.py')),
        'required_models':required_models,'small_generated_runtime_manifests':sorted(p.relative_to(APP).as_posix() for folder in ('data/validation','data/provenance') for p in (APP/folder).rglob('*.json')),
        'required_lookup_data':['data/phase5-docking-selectivity.json','data/phase5-pkis/measured.json','data/phase5-lincs/measured.json','data/docking/references.json','data/targets/catalog.json','data/targets/binding-coverage.json'],
        'source_index_graphs_to_copy_with_verified_children':['data/targets/catalog.json','data/geometry/index.json','data/terrain/index.json','data/pocket-depth-v2/index.json','data/electrostatics/index.json','data/structure-mapping/index.json'],
        'native_runtime':['deployment/docking/vina_1.2.7_win.exe','deployment/docking/gnina/gnina.cuda12.8.static','deployment/docking/gnina/runtime-manifest.json','deployment/docking/gnina/runtime/**'],
        'not_required':['raw training/test cohorts','source assay downloads','57MB LIT-PCBA training archive','experiment run directories','old outputs tree','SaProt full pretrained weights for serving cached features'],
        'workspace_layout':'app/runtime-userdata/workspaces/<id>/{state,data}; private app/state +app/data',
        'esr1_source_archive_sha256':'1f50ef6bf66b8e987f056a2d2528f1d5a9031ad542ddc97f8ee2fbfd651c8de3','esr1_provenance_sha256':provenance_sha,
        'compute_policy':'Only measured app-worker qualification packaged; it failed speed qualification and therefore retains machine-adaptive inference.'}
    p=PROJECT/'release-work/backend-runtime-inventory.json';p.write_text(json.dumps(inventory,indent=2)+'\n')
    print(json.dumps({'app':str(APP),'esr1_provenance_sha256':provenance_sha,'validation_summaries':list(validation)}))

if __name__=='__main__':main()
