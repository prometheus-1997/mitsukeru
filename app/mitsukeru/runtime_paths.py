"""Portable runtime locations selected relative to the application package."""
from pathlib import Path
import os
import sys
import sysconfig

def is_windows():return os.name=='nt'

def release_mode(root):
    root=Path(root).resolve()
    return (root/'data/provenance/release-runtime.json').is_file() or (root.parent/'release-manifest.json').is_file()

def runtime_root(root):
    configured=os.environ.get('MITSUKERU_RUNTIME_ROOT')
    if configured:
        path=Path(configured)
        if not path.is_absolute():raise ValueError('MITSUKERU_RUNTIME_ROOT must be absolute')
        return path.resolve()
    return Path(root).resolve().parent/'runtime'

def python_executable(root):
    root=Path(root).resolve();portable=runtime_root(root)/('python/python.exe' if is_windows() else 'python/bin/python')
    if portable.is_file():return portable
    if not is_windows() and not os.environ.get('MITSUKERU_RUNTIME_ROOT'):return Path(sys.executable).resolve()
    if not os.environ.get('MITSUKERU_RUNTIME_ROOT') and not release_mode(root):
        development=root.parent/'execution-2026-11-04-extended/envs/terra-dock/Scripts/python.exe'
        if development.is_file():return development
    raise FileNotFoundError('Packaged runtime/python/python.exe is unavailable')

def site_packages(root):
    root=Path(root).resolve()
    relative='python/Lib/site-packages' if is_windows() else 'python/lib/python'+str(sys.version_info.major)+'.'+str(sys.version_info.minor)+'/site-packages'
    portable=runtime_root(root)/relative
    if portable.is_dir():return portable
    if not is_windows() and not os.environ.get('MITSUKERU_RUNTIME_ROOT'):
        return Path(sysconfig.get_path('purelib')).resolve()
    if not os.environ.get('MITSUKERU_RUNTIME_ROOT') and not release_mode(root):
        development=root.parent/'execution-2026-11-04/envs/science/Lib/site-packages'
        if development.is_dir():return development
    raise FileNotFoundError('Packaged Python site-packages are unavailable')

def python_environment(root,base=None):
    env=dict(os.environ if base is None else base)
    env.update(PYTHONPATH=str(site_packages(root)),PYTHONDONTWRITEBYTECODE='1',PYTHONNOUSERSITE='1')
    return env
