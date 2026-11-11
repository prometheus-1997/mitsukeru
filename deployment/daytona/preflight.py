"""Validate pinned Linux runtimes and model compatibility before accepting jobs."""
import hashlib,json,os,platform,subprocess,sys
from pathlib import Path

def main():
    if platform.machine().lower() not in ('x86_64','amd64'):raise RuntimeError('Packaged native runtime requires Linux x86_64')
    root=Path(sys.argv[1]).resolve();sys.path[:0]=[str(root),str(root/'scripts')]
    from native_execution import VINA_LINUX,VINA_LINUX_SHA256
    binary=root/'deployment/docking'/VINA_LINUX
    with binary.open('rb') as f:actual=hashlib.file_digest(f,'sha256').hexdigest()
    if actual!=VINA_LINUX_SHA256:raise ValueError('Linux Vina integrity mismatch')
    version=subprocess.check_output([str(binary),'--version'],text=True).strip()
    import gnina_rescore
    gnina_rescore.ROOT=root
    native,libraries,manifest_sha=gnina_rescore.runtime()
    environment=dict(os.environ,LD_LIBRARY_PATH=libraries)
    gnina_version=subprocess.check_output([str(native),'--version'],env=environment,text=True,stderr=subprocess.STDOUT).strip()
    from mitsukeru.esr1_functional_research import ESR1FunctionalResearchRanker
    check=ESR1FunctionalResearchRanker().predict('CC(=O)Oc1ccccc1C(=O)O')
    from mitsukeru.runtime_paths import python_executable
    print(json.dumps({'status':'ready','python':str(python_executable(root)),'vina':version,'gnina':gnina_version,
        'gnina_runtime_manifest_sha256':manifest_sha,'esr1_model_sha256':check['model_sha256'],
        'scope':'Launch and pinned-artifact checks; cross-platform scientific replay is a separate validation.'}),flush=True)

if __name__=='__main__':main()
