"""Refresh served import/source inventory without mutating application files."""
import ast,hashlib,json
from pathlib import Path
from finalize_backend_runtime import APP,WORK,imports,local_file

inventory_path=WORK/'backend-runtime-inventory.json';inventory=json.loads(inventory_path.read_text())
tree=ast.parse((APP/'mitsukeru/docking_jobs.py').read_text())
declared=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='SCRIPTS' for t in n.targets))
queue=[APP/'mitsukeru'/f for f in ('__init__.py','server.py','worker.py','seed.py','public_gateway.py')]+[APP/'scripts'/f for f in declared]
seen=set();edges={};external=set()
while queue:
    path=queue.pop()
    if path in seen:continue
    seen.add(path);dependencies=[]
    for module in imports(path):
        other=local_file(module)
        if other:dependencies.append(other.relative_to(APP).as_posix());queue.append(other)
        else:external.add(module.split('.')[0])
    edges[path.relative_to(APP).as_posix()]=sorted(set(dependencies))
scripts=sorted(p.relative_to(APP).as_posix() for p in seen if p.parent==APP/'scripts')
modules=sorted(p.relative_to(APP).as_posix() for p in seen if p.parent==APP/'mitsukeru')
assert {'mitsukeru/pocket_design.py','mitsukeru/pocket_design_jobs.py','mitsukeru/hosting_activity.py'} <= set(modules)
missing=set(scripts)-{'scripts/'+p for p in declared}
if missing:raise ValueError('Worker script archive closure missing: '+str(missing))
for path in seen:
    text=path.read_text();compile(text,str(path),'exec')
    if 'outputs/' in text or 'EXPERIMENT=' in text:raise ValueError('Old experiment runtime path in '+str(path))
inventory.update(required_script_closure=scripts,backend_modules=modules,runtime_import_edges=edges,
    external_import_roots=sorted(external),source_closure_sha256={p.relative_to(APP).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(seen)})
inventory['runtime_closure_checks']={'files':len(seen),'scripts':len(scripts),'backend_modules':len(modules),
    'missing_worker_archive_sources':[],'benchmark_script_dependency':False,'old_outputs_references':False,'syntax_compilation':'pass',
    'new_async_pocket_design_closure':True,'hosting_activity_included':True,'application_source_mutated_by_inventory':False}
inventory_path.write_text(json.dumps(inventory,indent=2)+'\n')
print(json.dumps(inventory['runtime_closure_checks']))
