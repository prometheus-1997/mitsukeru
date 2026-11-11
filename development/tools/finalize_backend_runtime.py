"""Remove release-only experiment entry points and audit runtime source closure."""
import ast,json,hashlib
from pathlib import Path

WORK=Path(__file__).resolve().parents[1];APP=WORK/'app'

def remove_definitions(relative,names):
    path=APP/relative;text=path.read_text(encoding='utf8');lines=text.splitlines(keepends=True)
    ranges=[]
    for node in ast.parse(text).body:
        if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)) and node.name in names:
            ranges.append((min([node.lineno]+[d.lineno for d in node.decorator_list])-1,node.end_lineno))
        if isinstance(node,ast.If) and '__name__' in ast.unparse(node.test):ranges.append((node.lineno-1,node.end_lineno))
    for start,end in sorted(ranges,reverse=True):del lines[start:end]
    path.write_text(''.join(lines),encoding='utf8')

def imports(path):
    current=path.relative_to(APP).with_suffix('').parts
    for node in ast.walk(ast.parse(path.read_text(encoding='utf8'))):
        if isinstance(node,ast.Import):
            for alias in node.names:yield alias.name
        elif isinstance(node,ast.ImportFrom):
            if node.level:
                prefix=current[:-node.level]
                if node.module:yield '.'.join((*prefix,*node.module.split('.')))
                else:
                    for alias in node.names:yield '.'.join((*prefix,alias.name))
            elif node.module:yield node.module

def local_file(module):
    relative=Path(*module.split('.'))
    options=[APP/relative.with_suffix('.py'),APP/relative/'__init__.py']
    if '.' not in module:options.append(APP/'scripts'/(module+'.py'))
    return next((p for p in options if p.is_file()),None)

def main():
    for relative in ('data/validation/docking.json',):
        path=APP/relative;value=json.loads(path.read_text(encoding='utf8'));value.pop('cases',None)
        path.write_text(json.dumps(value,indent=2)+'\n',encoding='utf8')
    remove_definitions('mitsukeru/affinity.py',{'train','regression_metrics','conformal_quantile'})
    # Historical PTEN fallback is not served in this release; active SaProt-feature
    # inference is preserved byte-for-byte in variants_upgrade.py.
    path=APP/'mitsukeru/server.py';text=path.read_text(encoding='utf8')
    text=text.replace("     if variant_model_id:from .variants_upgrade import VariantModel\n     else:from .variants import VariantModel", "     if not variant_model_id:raise ValueError('The packaged PTEN model is unavailable')\n     from .variants_upgrade import VariantModel")
    path.write_text(text,encoding='utf8')
    remove_definitions('scripts/template_contact_ranking.py',{'development','controls'})
    remove_definitions('scripts/build2_gnina_acceleration.py',{'main'})
    inventory_path=WORK/'backend-runtime-inventory.json';inventory=json.loads(inventory_path.read_text())
    jobs=ast.parse((APP/'mitsukeru/docking_jobs.py').read_text(encoding='utf8'))
    declared=next(ast.literal_eval(n.value) for n in jobs.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='SCRIPTS' for t in n.targets))
    queue=[APP/'mitsukeru'/f for f in ('__init__.py','server.py','worker.py','seed.py','public_gateway.py')]+[APP/'scripts'/f for f in declared]
    seen=set();edges={};external=set()
    while queue:
        path=queue.pop()
        if path in seen:continue
        seen.add(path);dependencies=[]
        for module in imports(path):
            other=local_file(module)
            if other:
                dependencies.append(other.relative_to(APP).as_posix());queue.append(other)
            else:external.add(module.split('.')[0])
        edges[path.relative_to(APP).as_posix()]=sorted(set(dependencies))
    scripts=sorted(p.relative_to(APP).as_posix() for p in seen if p.parent==APP/'scripts')
    modules=sorted(p.relative_to(APP).as_posix() for p in seen if p.parent==APP/'mitsukeru')
    assert 'scripts/receptor_frame.py' in scripts and 'scripts/benchmark_docking_poses.py' not in scripts
    assert not any(Path(p).name.startswith(('benchmark_','train_','evaluate_','freeze_','summarize_')) for p in scripts)
    missing_archive=set(scripts)-{'scripts/'+p for p in declared}
    if missing_archive:raise ValueError('Worker source archive closure missing: '+str(missing_archive))
    forbidden={}
    for path in seen:
        hits=[(n,line.strip()) for n,line in enumerate(path.read_text(encoding='utf8').splitlines(),1) if 'outputs/' in line or 'EXPERIMENT=' in line]
        if hits:forbidden[path.relative_to(APP).as_posix()]=hits
    if forbidden:raise ValueError('Experiment runtime references remain: '+str(forbidden))
    for path in seen:compile(path.read_text(encoding='utf8'),str(path),'exec')
    inventory['required_script_closure']=scripts;inventory['backend_modules']=modules
    inventory['runtime_import_edges']=edges;inventory['external_import_roots']=sorted(external)
    inventory['source_closure_sha256']={p.relative_to(APP).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(seen)}
    inventory['runtime_closure_checks']={'files':len(seen),'scripts':len(scripts),'backend_modules':len(modules),'missing_worker_archive_sources':[],
        'benchmark_script_dependency':False,'old_outputs_references':False,'syntax_compilation':'pass',
        'development_fallback':'Only runtime_paths.py and optional electrostatics tools; disabled by release-runtime marker.'}
    linux='deployment/docking/vina_1.2.7_linux_x86_64'
    if (APP/linux).is_file():
        if linux not in inventory['native_runtime']:inventory['native_runtime'].append(linux)
        inventory['linux_native_runtime']={'vina_path':linux,'vina_sha256':hashlib.sha256((APP/linux).read_bytes()).hexdigest(),
            'gnina':'same pinned Linux binary; direct process launch on Linux, WSL launch on Windows',
            'python':'runtime/python/bin/python when configured, otherwise active Linux interpreter; no experiment fallback',
            'deployment_definition':'deployment/daytona/Dockerfile','requirements':'deployment/daytona/requirements-linux.lock',
            'scientific_scope':'Model hashes, scoring functions, seeds and search settings preserved; cross-platform numerical replay remains required.'}
    inventory_path.write_text(json.dumps(inventory,indent=2)+'\n',encoding='utf8')
    print(json.dumps(inventory['runtime_closure_checks']))

if __name__=='__main__':main()
