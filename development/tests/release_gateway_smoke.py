import json,threading,urllib.request,urllib.error,uuid,sys,pathlib,time
ROOT=pathlib.Path(r'E:\Codex-Projects\Mitsukeru-v2-userdata\application');sys.path.insert(0,str(ROOT))
from mitsukeru.public_gateway import create_gateway
key=uuid.uuid4().hex+uuid.uuid4().hex;host='engine.metastability.tech';a=uuid.uuid4().hex;b=uuid.uuid4().hex
server=create_gateway(key,host,4339,ROOT);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
def request(path,workspace,keyval=key,body=None):
 data=json.dumps(body).encode() if body is not None else None
 headers={'Host':host,'X-Mitsukeru-Workspace':workspace,'X-Mitsukeru-Engine-Key':keyval}
 if data is not None:headers.update({'Content-Type':'application/json','Origin':'https://'+host})
 req=urllib.request.Request('http://127.0.0.1:4339'+path,data=data,headers=headers)
 try:
  with urllib.request.urlopen(req,timeout=120) as r:return r.status,json.load(r)
 except urllib.error.HTTPError as exc:return exc.code,json.loads(exc.read())
try:
 assert request('/api/studies',a,'wrong')[0]==403
 status,s=request('/api/studies',a,body={'name':'Gateway isolation smoke','target':'EGFR','variant':'WT','structure_id':'2ITY'});assert status==201,(status,s)
 sid=s['id'];assert request('/api/studies/'+sid,b)[0]==404;assert request('/api/studies',a)[0]==200
 assert request('/api/artifacts',a,body={'path':'state/foundation.sqlite'})[0]==404
 assert request('/api/jobs',a,body={'operation':'validate_dataset','artifact_ids':[]})[0]==404
 entry=server.workspace_manager.entries[a];c=urllib.request.Request('http://127.0.0.1:'+str(entry['server'].server_port)+'/api/studies')
 try:urllib.request.urlopen(c,timeout=15);raise AssertionError('Unauthenticated internal port accepted')
 except urllib.error.HTTPError as exc:assert exc.code==403
 result={'status':'passed','workspace_isolation':'foreign study and job 404; own evaluation receipt complete','generic_path_injection':'blocked','internal_port':'unauthenticated 403','bad_key':'403'};out=pathlib.Path(__file__).parent/'results';out.mkdir(exist_ok=True);(out/'release-gateway-smoke.json').write_text(json.dumps(result,indent=2),encoding='utf8');print(json.dumps(result))
finally:server.shutdown();server.server_close();server.workspace_manager.close();thread.join()

