"""Platform-specific launch mechanics; scientific flags and seeds stay shared."""
import os
from pathlib import Path

VINA_WINDOWS='vina_1.2.7_win.exe'
VINA_LINUX='vina_1.2.7_linux_x86_64'
VINA_WINDOWS_SHA256='e0c4b2715e0c1a74f6e92d0f3be0328ac97542eafbc111e6b1efad897a73cce5'
VINA_LINUX_SHA256='f31f774f723bba7bbe6e9d1c47577020eea9a8da16424284c043d22593570644'


def is_windows():return os.name=='nt'


def gnina_path(path,root):
    path=Path(path).resolve();root=Path(root).resolve()
    if not path.is_relative_to(root):raise ValueError('GNINA path must remain inside this project')
    if is_windows():
        if not path.drive:raise ValueError('Windows GNINA paths require a drive')
        return '/mnt/'+path.drive[0].lower()+path.as_posix()[2:]
    return path.as_posix()


def gnina_command(binary,libraries,receptor,poses,folder,scored,threads,model,root):
    if type(threads) is not int or threads<1:raise ValueError('Invalid native thread count')
    if model not in ('default','fast'):raise ValueError('Unknown GNINA model')
    path=lambda p:gnina_path(p,root)
    prefix=['wsl.exe','-d','Ubuntu','--cd',path(folder),'--exec'] if is_windows() else []
    command=prefix+['/usr/bin/time','-v','-o',path(Path(folder)/'resources.txt'),'env',
        'LD_LIBRARY_PATH='+libraries,'TMPDIR='+path(folder),'XDG_CACHE_HOME='+path(folder),
        'TORCH_HOME='+path(folder),'OMP_NUM_THREADS='+str(threads),'MKL_NUM_THREADS='+str(threads),
        path(binary),'--no_gpu','--cpu',str(threads),'--score_only','--receptor',path(receptor),
        '--ligand',path(poses),'--out',path(scored),'--seed','20261106']
    if model=='fast':command+=['--cnn','fast']
    return command


def vina_name():return VINA_WINDOWS if is_windows() else VINA_LINUX
def vina_sha256():return VINA_WINDOWS_SHA256 if is_windows() else VINA_LINUX_SHA256
