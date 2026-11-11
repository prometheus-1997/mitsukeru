import json,os,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
P=Path(__file__).resolve().parents[1];sys.path.insert(0,str(P/'app'))
from mitsukeru.hosting_activity import refresh_active_compute
class ActivityTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory(dir=P/'temp');self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
  self.record=self.root/'runtime-userdata/preview-access.json';self.record.parent.mkdir();self.record.write_text(json.dumps({'url':'https://4338-engine.example','token':'preview-test'}))
 def test_idle_has_no_external_interaction(self):
  self.assertEqual(refresh_active_compute(self.root,False,lambda *a,**k:self.fail('idle heartbeat')), 'idle')
 def test_local_jobs_do_not_contact_cloud(self):
  self.record.unlink();self.assertEqual(refresh_active_compute(self.root,True,lambda *a,**k:self.fail('local heartbeat')),'local')
 def test_active_preview_refreshes_without_account_credential(self):
  calls=[]
  class Response:
   status=200
   def __enter__(self):return self
   def __exit__(self,*_):pass
  def opener(request,**kwargs):calls.append(request);return Response()
  with patch.dict(os.environ,{'MITSUKERU_PUBLIC_HOST':'4338-engine.example','MITSUKERU_ENGINE_KEY':'x'*48}):self.assertEqual(refresh_active_compute(self.root,True,opener),'active')
  self.assertEqual(len(calls),1);self.assertNotIn('Authorization',calls[0].headers)
 def test_foreign_preview_fails_closed(self):
  with patch.dict(os.environ,{'MITSUKERU_PUBLIC_HOST':'wrong.example','MITSUKERU_ENGINE_KEY':'x'*48}):
   with self.assertRaises(ValueError):refresh_active_compute(self.root,True,lambda *a,**k:self.fail('foreign request'))
if __name__=='__main__':unittest.main()
