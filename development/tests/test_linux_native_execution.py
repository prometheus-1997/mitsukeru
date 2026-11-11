"""Launch mechanics on Windows and Linux; no learned predictions are changed."""
import hashlib,json,os
from pathlib import Path
import subprocess,sys,tempfile,unittest
from unittest.mock import patch

WORK=Path(__file__).resolve().parents[1];APP=WORK/'app'
sys.path[:0]=[str(APP),str(APP/'scripts')]
import native_execution as native
from mitsukeru import runtime_paths


class NativePlatformTests(unittest.TestCase):
    def setUp(self):
        self.temporary=tempfile.TemporaryDirectory(dir=WORK/'temp');self.addCleanup(self.temporary.cleanup)
        self.root=Path(self.temporary.name)

    def command(self):
        return native.gnina_command(self.root/'gnina','/verified/lib',self.root/'receptor.pdb',self.root/'poses.sdf',self.root,
            self.root/'scored.sdf',4,'default',self.root)

    def test_windows_wsl_command_keeps_original_scientific_flags(self):
        with patch.object(native,'is_windows',return_value=True),patch.object(native,'gnina_path',side_effect=lambda p,r:'/mnt/e/'+Path(p).name):
            command=self.command()
        self.assertEqual(command[:3],['wsl.exe','-d','Ubuntu'])
        self.assertEqual(command[6:10],['/usr/bin/time','-v','-o','/mnt/e/resources.txt'])
        self.assertEqual(command[-12:],['--no_gpu','--cpu','4','--score_only','--receptor','/mnt/e/receptor.pdb',
            '--ligand','/mnt/e/poses.sdf','--out','/mnt/e/scored.sdf','--seed','20261106'])
        self.assertNotIn('--cnn',command)

    def test_linux_launch_has_no_wsl_or_windows_mount_translation(self):
        with patch.object(native,'is_windows',return_value=False):
            command=self.command();path=native.gnina_path(self.root/'poses.sdf',self.root)
        self.assertEqual(command[0],'/usr/bin/time')
        self.assertNotIn('wsl.exe',command)
        self.assertEqual(path,(self.root/'poses.sdf').resolve().as_posix())
        with self.assertRaises(ValueError):native.gnina_path(self.root.parent/'escape',self.root)

    def test_platform_vina_names_and_pins(self):
        for windows,name,expected in ((True,'vina_1.2.7_win.exe',native.VINA_WINDOWS_SHA256),
                                      (False,'vina_1.2.7_linux_x86_64',native.VINA_LINUX_SHA256)):
            with patch.object(native,'is_windows',return_value=windows):
                self.assertEqual(native.vina_name(),name);self.assertEqual(native.vina_sha256(),expected)
        binary=WORK/'deployment/daytona'/native.VINA_LINUX
        self.assertEqual(hashlib.sha256(binary.read_bytes()).hexdigest(),native.VINA_LINUX_SHA256)

    def test_linux_release_uses_active_python_without_development_fallback(self):
        marker=self.root/'data/provenance/release-runtime.json';marker.parent.mkdir(parents=True);marker.write_text('{}')
        with patch.dict(os.environ,{},clear=True),patch.object(runtime_paths,'is_windows',return_value=False):
            self.assertEqual(runtime_paths.python_executable(self.root),Path(sys.executable).resolve())
            self.assertTrue(runtime_paths.site_packages(self.root).is_absolute())
        with patch.dict(os.environ,{'MITSUKERU_RUNTIME_ROOT':str(self.root/'absent')}),patch.object(runtime_paths,'is_windows',return_value=False):
            with self.assertRaises(FileNotFoundError):runtime_paths.python_executable(self.root)

    @unittest.skipUnless(os.name=='nt','Full scientific module available in the Windows test runtime')
    def test_original_windows_library_manifest_paths_normalize(self):
        import gnina_rescore
        folder=self.root/'deployment/docking/gnina';library=folder/'runtime/cuda/lib/example.so'
        library.parent.mkdir(parents=True);library.write_bytes(b'library')
        (folder/'runtime-manifest.json').write_text(json.dumps({'packages':[{'extracted_files':[
            {'path':'runtime\\cuda\\lib\\example.so','sha256':'fixture'}]}]}))
        visited=[]
        with patch.object(gnina_rescore,'ROOT',self.root),patch.object(gnina_rescore,'verify',side_effect=lambda p,e:visited.append(Path(p))):
            _,libraries,_=gnina_rescore.runtime()
        self.assertIn(library,visited)
        self.assertIn('/runtime/cuda/lib',libraries)

    @unittest.skipUnless(os.name=='posix','Native Linux process test')
    def test_real_linux_vina_version(self):
        binary=WORK/'deployment/daytona'/native.VINA_LINUX
        binary.chmod(binary.stat().st_mode|0o100)
        self.assertIn('1.2.7',subprocess.check_output([str(binary),'--version'],text=True))

    @unittest.skipUnless(os.name=='posix','Native Linux process test')
    def test_timed_native_launcher_accepts_original_scientific_arguments(self):
        binary=self.root/'gnina';binary.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\n');binary.chmod(0o700)
        command=self.command()
        result=subprocess.run(command,check=True,capture_output=True,text=True,cwd=self.root)
        self.assertIn('--score_only',result.stdout)
        self.assertIn('Exit status: 0',(self.root/'resources.txt').read_text())

    @unittest.skipUnless(os.name=='posix','Native Linux process test')
    def test_nested_native_child_stays_in_cancellable_worker_group(self):
        import time
        from mitsukeru.process_group import ProcessGroup
        marker=self.root/'child.json'
        code="import sys;sys.path.insert(0,"+repr(str(APP))+ ");import os,json,time,subprocess;from pathlib import Path;from mitsukeru.process_group import ProcessGroup;g=ProcessGroup();p=subprocess.Popen(['/usr/bin/sleep','30'],**g.options());g.attach(p);Path("+repr(str(marker))+").write_text(json.dumps({'worker_pgid':os.getpgrp(),'child_pgid':os.getpgid(p.pid),'child_pid':p.pid}));time.sleep(30)"
        with patch.dict(os.environ,{},clear=False):
            os.environ.pop('MITSUKERU_WORKER_GROUP',None)
            group=ProcessGroup()
        process=subprocess.Popen([sys.executable,'-c',code],env=dict(os.environ,MITSUKERU_WORKER_GROUP='1'),**group.options())
        group.attach(process)
        try:
            until=time.monotonic()+10
            while not marker.exists() and time.monotonic()<until:time.sleep(.02)
            info=json.loads(marker.read_text())
            self.assertEqual(info['worker_pgid'],info['child_pgid'])
            group.terminate();process.wait(timeout=5)
            state=Path('/proc')/str(info['child_pid'])/'stat'
            self.assertTrue(not state.exists() or state.read_text().split()[2]=='Z','Native compute survived worker cancellation')
        finally:
            if process.poll() is None:group.terminate();process.wait()
            group.close()

if __name__=='__main__':unittest.main(verbosity=2)
