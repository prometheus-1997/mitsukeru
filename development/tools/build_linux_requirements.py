"""Pin Linux wheels using validated local versions and primary PyPI hashes."""
import importlib.metadata as metadata,json,urllib.request
from pathlib import Path
from packaging.requirements import Requirement
from packaging.markers import default_environment
from packaging.utils import canonicalize_name

OUT=Path(__file__).resolve().parents[2]/'deployment/container'
def main():
    local=json.loads((OUT/'runtime-metadata.json').read_text())
    selected={canonicalize_name(n):r['version'] for n,r in local.items()}
    environment=default_environment();environment.update(sys_platform='linux',os_name='posix',platform_system='Linux',
        platform_machine='x86_64',python_version='3.11',python_full_version='3.11.14',extra='')
    queue=list(selected);records={}
    while queue:
        name=queue.pop()
        if name in records:continue
        version=selected[name]
        url='https://pypi.org/pypi/'+name+'/'+version+'/json'
        data=json.load(urllib.request.urlopen(url,timeout=30))
        files=[f for f in data['urls'] if f['filename'].endswith('.whl') and (f['filename'].endswith('none-any.whl') or
            ('manylinux' in f['filename'] and 'x86_64' in f['filename'] and ('cp311' in f['filename'] or 'abi3' in f['filename'])))]
        if not files:raise ValueError('No matching Linux wheel: '+name+'=='+version)
        dependencies=[]
        for raw in data['info'].get('requires_dist') or []:
            requirement=Requirement(raw)
            if requirement.marker and not requirement.marker.evaluate(environment):continue
            other=canonicalize_name(requirement.name)
            if other not in selected:selected[other]=metadata.version(requirement.name)
            if selected[other] not in requirement.specifier:raise ValueError('Existing version violates Linux constraint: '+raw)
            dependencies.append(raw);queue.append(other)
        records[name]={'version':version,'metadata_url':url,'requires':dependencies,
            'wheels':[{'filename':f['filename'],'sha256':f['digests']['sha256']} for f in files]}
    lines=['# Existing validated inference versions; primary PyPI Linux x86_64 / Python3.11 wheel hashes.',
        '# Generated dependency closure excludes optional extras. Build with --require-hashes --only-binary=:all:.']
    for name,record in sorted(records.items()):
        lines.append(name+'=='+record['version']+' \\')
        for i,wheel in enumerate(record['wheels']):
            lines.append('    --hash=sha256:'+wheel['sha256']+(' \\' if i<len(record['wheels'])-1 else ''))
    # A requirements continuation is one literal backslash.
    text='\n'.join(lines).replace('\\\\','\\')+'\n'
    (OUT/'requirements-linux.lock').write_text(text)
    (OUT/'linux-requirements-audit.json').write_text(json.dumps({'target':environment,'packages':records},indent=2)+'\n')
    print(json.dumps({'packages':len(records),'all_constraints_match_existing_versions':True,'hashes':'primary PyPI wheel digests'}))

if __name__=='__main__':main()
