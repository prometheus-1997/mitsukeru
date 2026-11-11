import os,pathlib,sys,tempfile,unittest
from unittest.mock import patch
APP=pathlib.Path(__file__).resolve().parents[1]/'app';sys.path.insert(0,str(APP))
from mitsukeru.runtime_paths import python_executable,site_packages
class RuntimeOverrideTests(unittest.TestCase):
 def test_override_and_no_fallback(self):
  with tempfile.TemporaryDirectory(dir=os.environ['TEMP']) as d:
   base=pathlib.Path(d);app=base/'app';app.mkdir();runtime=base/'runtime-custom';(runtime/'python/Lib/site-packages').mkdir(parents=True);(runtime/'python/python.exe').write_bytes(b'test')
   with patch.dict(os.environ,{'MITSUKERU_RUNTIME_ROOT':str(runtime)}):
    self.assertEqual(python_executable(app),runtime/'python/python.exe');self.assertEqual(site_packages(app),runtime/'python/Lib/site-packages')
    (runtime/'python/python.exe').unlink()
    with self.assertRaises(FileNotFoundError):python_executable(app)
   with patch.dict(os.environ,{'MITSUKERU_RUNTIME_ROOT':'relative'}):
    with self.assertRaises(ValueError):site_packages(app)
if __name__=='__main__':unittest.main()
