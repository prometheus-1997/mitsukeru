import http.client,json,os,pathlib,sys,tempfile,threading,time,unittest,uuid
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from unittest.mock import patch
APP=pathlib.Path(__file__).resolve().parents[1]/'app';sys.path.insert(0,str(APP))
from mitsukeru import public_gateway as gw
from mitsukeru.foundation import Foundation
KEY='k'*64;HOST='engine.example.test';A='a'*32;B='b'*32
class FakeServer(ThreadingHTTPServer):daemon_threads=True
def fake_server(f,port,internal_access_token=None):
 with f.lock:f.db.execute('CREATE TABLE IF NOT EXISTS test_studies(id TEXT PRIMARY KEY)');f.db.commit()
 class Handler(BaseHTTPRequestHandler):
  def log_message(self,*args):pass
  def respond(self,status,v):
   raw=json.dumps(v).encode();self.send_response(status);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
  def do_GET(self):
   if self.headers.get('X-Mitsukeru-Internal-Key')!=internal_access_token:return self.respond(403,{})
   if self.path=='/api/studies':
    with f.lock:ids=[r[0] for r in f.db.execute('SELECT id FROM test_studies')]
    return self.respond(200,{'studies':ids})
   if self.path.startswith('/api/studies/'):
    ident=self.path.split('/')[3]
    with f.lock:found=f.db.execute('SELECT 1 FROM test_studies WHERE id=?',(ident,)).fetchone()
    return self.respond(200 if found else 404,{'id':ident} if found else {})
   if self.path.startswith('/api/jobs/'):
    try:r=f.job(self.path.split('/')[3]);return self.respond(200,r)
    except KeyError:return self.respond(404,{})
   return self.respond(404,{})
  def do_POST(self):
   if self.headers.get('X-Mitsukeru-Internal-Key')!=internal_access_token:return self.respond(403,{})
   if self.path=='/api/studies':
    ident=uuid.uuid4().hex
    with f.lock:f.db.execute('INSERT INTO test_studies VALUES(?)',(ident,));f.db.commit()
    return self.respond(201,{'id':ident})
   return self.respond(404,{})
 return FakeServer(('127.0.0.1',port),Handler)
class GatewayTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(dir=os.environ['TEMP']);self.root=pathlib.Path(self.tmp.name);self.root.joinpath('temp').mkdir();self.p1=patch.object(gw,'seed',lambda f:None);self.p2=patch.object(gw,'create_server',fake_server);self.p1.start();self.p2.start();self.server=gw.create_gateway(KEY,HOST,0,self.root);self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
 def tearDown(self):
  self.server.shutdown();self.server.server_close();self.server.workspace_manager.close();self.thread.join();self.p2.stop();self.p1.stop();self.tmp.cleanup()
 def test_explicit_public_bind_preserves_loopback_default(self):
  self.assertEqual(self.server.server_address[0],'127.0.0.1')
  server=gw.create_gateway(KEY,HOST,0,self.root/'public-bind',bind_address='0.0.0.0')
  try:self.assertEqual(server.server_address[0],'0.0.0.0')
  finally:server.server_close();server.workspace_manager.close()
 def request(self,method,path,workspace=A,key=KEY,origin=True,body=None,headers=None):
  c=http.client.HTTPConnection('127.0.0.1',self.server.server_port,timeout=20);h={'Host':HOST,'X-Mitsukeru-Workspace':workspace,'X-Mitsukeru-Engine-Key':key};h.update(headers or {})
  if origin:h['Origin']='https://'+HOST
  if body is not None:h['Content-Type']='application/json';body=json.dumps(body)
  c.request(method,path,body,h);r=c.getresponse();data=r.read();c.close();return r.status,json.loads(data)
 def test_cross_workspace_and_route_guards(self):
  self.assertEqual(self.request('GET','/api/studies',key='wrong')[0],403)
  self.assertEqual(self.request('GET','/api/studies',workspace='../private')[0],403)
  self.assertEqual(self.request('POST','/api/studies',origin=False,body={})[0],403)
  self.assertEqual(self.request('POST','/api/artifacts',body={'path':'runtime-userdata/workspaces/'+B+'/state/foundation.sqlite'})[0],404)
  self.assertEqual(self.request('POST','/api/jobs',body={'operation':'validate_dataset','artifact_ids':[]})[0],404)
  self.assertEqual(self.request('GET','/api/artifacts')[0],404)
  status,created=self.request('POST','/api/studies',body={});self.assertEqual(status,201);sid=created['id']
  self.assertEqual(self.request('GET','/api/studies',workspace=A)[1]['studies'],[sid]);self.assertEqual(self.request('GET','/api/studies',workspace=B)[1]['studies'],[])
  self.assertEqual(self.request('GET','/api/studies/'+sid,workspace=B)[0],404)
  fa=self.server.workspace_manager.entries[A]['foundation'];jid=uuid.uuid4().hex
  with fa.lock:fa.db.execute("INSERT INTO jobs(id,request,status,stage,submitted) VALUES(?,?,?,?,?)",(jid,'{}','cancelled','test',time.time()));fa.db.commit()
  self.assertEqual(self.request('GET','/api/jobs/'+jid,workspace=A)[0],200);self.assertEqual(self.request('GET','/api/jobs/'+jid,workspace=B)[0],404)
  private=self.root/'state'/'foundation.sqlite';self.assertFalse(private.exists())
  self.assertEqual(self.request('GET','/api/health')[1],{'service':'mitsukeru-research','status':'available'})
  item=self.server.workspace_manager.entries[A];c=http.client.HTTPConnection('127.0.0.1',item['server'].server_port);c.request('GET','/api/studies');r=c.getresponse();r.read();self.assertEqual(r.status,403);c.close()
 def test_global_scheduler_and_queued_cancellation(self):
  lock=threading.Lock();one=Foundation(self.root,False,self.root/'one'/'state',lock);two=Foundation(self.root,False,self.root/'two'/'state',lock);active=0;peak=0;guard=threading.Lock();entered=threading.Event();release=threading.Event()
  try:
   for f,j in [(one,'1'*32),(two,'2'*32)]:
    with f.lock:f.db.execute("INSERT INTO jobs(id,request,status,stage,submitted) VALUES(?,?,?,?,?)",(j,'{}','queued','test',time.time()));f.db.commit()
   def work(f,j):
    nonlocal active,peak
    with guard:active+=1;peak=max(peak,active);entered.set()
    release.wait(5)
    with guard:active-=1
    f._set(j,'complete','test',completed=time.time())
   one._execute_worker=lambda j:work(one,j);two._execute_worker=lambda j:work(two,j)
   t1=threading.Thread(target=one._execute,args=('1'*32,));t2=threading.Thread(target=two._execute,args=('2'*32,));t1.start();self.assertTrue(entered.wait(3));t2.start();time.sleep(.3);self.assertEqual(two.cancel('2'*32)['status'],'cancelled');release.set();t1.join(5);t2.join(5);self.assertEqual(peak,1);self.assertEqual(two.job('2'*32)['status'],'cancelled')
  finally:release.set();one.close();two.close()
class RealInternalServerTests(unittest.TestCase):
 def test_real_internal_token_guard(self):
  from mitsukeru.server import create_server
  with tempfile.TemporaryDirectory(dir=os.environ['TEMP']) as directory:
   root=pathlib.Path(directory);f=Foundation(root,False);server=create_server(f,0,internal_access_token='secret-value');thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
   try:
    for token,expected in [('',403),('wrong',403),('secret-value',200)]:
     c=http.client.HTTPConnection('127.0.0.1',server.server_port);c.request('GET','/api/jobs',headers={'Host':'127.0.0.1:'+str(server.server_port),'X-Mitsukeru-Internal-Key':token});r=c.getresponse();r.read();self.assertEqual(r.status,expected);c.close()
   finally:server.shutdown();server.server_close();thread.join();f.close()
if __name__=='__main__':unittest.main()

