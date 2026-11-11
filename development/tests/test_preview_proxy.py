import http.client,json,sys,tempfile,threading,unittest
from pathlib import Path
P=Path(__file__).resolve().parents[1];sys.path.insert(0,str(P/'app'));from mitsukeru.public_gateway import create_gateway
class ProxyTests(unittest.TestCase):
 def test_private_proxy_identity_is_exact(self):
  with tempfile.TemporaryDirectory(dir=P/'temp') as d:
   s=create_gateway('k'*48,'preview.example',0,Path(d),trusted_preview_proxy=True);t=threading.Thread(target=s.serve_forever,daemon=True);t.start()
   try:
    for host,forwarded,proto,origin,want in [('localhost:'+str(s.server_port),'preview.example','https',None,200),('localhost:'+str(s.server_port),'other.example','https',None,403),('localhost:'+str(s.server_port),'preview.example','http',None,403),('bad.example','preview.example','https',None,403),('localhost:'+str(s.server_port),'preview.example','https','https://other.example',403)]:
     h={'Host':host,'X-Forwarded-Host':forwarded,'X-Forwarded-Proto':proto,'X-Mitsukeru-Engine-Key':'k'*48,'X-Mitsukeru-Workspace':'a'*32}
     if origin:h['Origin']=origin
     c=http.client.HTTPConnection('127.0.0.1',s.server_port);c.request('GET','/api/health',headers=h);r=c.getresponse();r.read();self.assertEqual(r.status,want);c.close()
   finally:s.shutdown();s.server_close();s.workspace_manager.close();t.join()
if __name__=='__main__':unittest.main()
