"""Authenticated loopback gateway with isolated anonymous research workspaces.

A trusted edge validates the signed workspace cookie and supplies a workspace ID.
This service never accepts workspace IDs or authorization from browser headers directly.
"""
import argparse
import contextlib
import hmac
import http.client
import os
from pathlib import Path
import re
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from .foundation import Foundation, ROOT, ACTIVE
from .seed import seed
from .server import create_server

WORKSPACE = re.compile(r'^[0-9a-f]{32}$')
HOST = re.compile(r'^[a-z0-9](?:[a-z0-9.-]{0,251}[a-z0-9])?$')
MAX_REQUEST_BYTES = 1_000_000
GET_ROUTES = (
    r'/api/health', r'/api/docking/references', r'/api/targets', r'/api/studies',
    r'/api/studies/[a-f0-9]{32}(?:/export)?',
    r'/api/targets/[A-Z0-9]+/structures/[A-Za-z0-9_-]+(?:/(?:geometry|pockets)(?:/\d+/spheres)?|/electrostatics(?:/potential\.dx)?)?',
    r'/api/models/affinity', r'/api/benchmarks/(?:admet|variants|binding|affinity)',
    r'/api/jobs/[a-f0-9]{32}(?:/(?:events|receipt|contact-geometry))?',
)
POST_ROUTES = (
    r'/api/targets/[A-Z0-9]+/structures/[A-Za-z0-9_-]+/measure',
    r'/api/variants/evaluate', r'/api/candidates/evidence', r'/api/design/fragments',
    r'/api/studies', r'/api/studies/[a-f0-9]{32}/(?:context|candidates|evaluate|decisions|esr1-functional|dock|design)',
    r'/api/jobs/[a-f0-9]{32}/cancel',
)
IDLE_SECONDS = 300

class WorkspaceManager:
    def __init__(self, root=ROOT):
        self.root=Path(root).resolve()
        self.workspaces=self.root/'runtime-userdata'/'workspaces'
        self.workspaces.mkdir(parents=True,exist_ok=True)
        self.lock=threading.RLock()
        self.execution_lock=threading.Lock()
        self.entries={}
        self.stop=threading.Event()
        self.cleaner=threading.Thread(target=self._sweep_loop,daemon=True,name='workspace-cleaner')
        self.cleaner.start()

    def _active(self, entry):
        f=entry['foundation']
        with f.lock:
            return bool(f.db.execute("SELECT 1 FROM jobs WHERE status IN ('queued','preparing','running','validating','cancelling') LIMIT 1").fetchone())

    def _capacity(self):
        # Bound idle service processes according to current host memory rather than a fixed user quota.
        import psutil
        return max(1,min(64,int(psutil.virtual_memory().available//(256*1024*1024))))

    def _remove(self, workspace):
        item=self.entries.pop(workspace)
        item['server'].shutdown();item['server'].server_close();item['thread'].join(timeout=10)
        item['foundation'].close()

    def _trim(self,force=False):
        now=time.monotonic()
        candidates=sorted((e['last_used'],key) for key,e in self.entries.items()
                          if e['users']==0 and not self._active(e))
        for last,key in candidates:
            if not force and now-last<IDLE_SECONDS:continue
            self._remove(key)
            if force and len(self.entries)<self._capacity():break

    def _sweep_loop(self):
        while not self.stop.wait(60):
            with self.lock:
                self._trim()
                active=any(self._active(item) for item in self.entries.values())
            try:
                from .hosting_activity import refresh_active_compute
                refresh_active_compute(self.root,active)
            except (OSError,ValueError,KeyError):
                # A transient preview outage never changes or fabricates job results.
                pass

    @contextlib.contextmanager
    def acquire(self, workspace):
        if not WORKSPACE.fullmatch(workspace):raise ValueError('Invalid workspace identity')
        with self.lock:
            item=self.entries.get(workspace)
            if item is None:
                if len(self.entries)>=self._capacity():self._trim(force=True)
                if len(self.entries)>=self._capacity():raise RuntimeError('Research workspace service is busy; try again shortly')
                folder=(self.workspaces/workspace).resolve()
                if folder.parent!=self.workspaces.resolve():raise ValueError('Invalid workspace path')
                folder.mkdir(parents=True,exist_ok=True)
                f=Foundation(self.root,autostart=True,state_root=folder/'state',execution_lock=self.execution_lock)
                server=None
                try:
                    if not f.artifacts():seed(f)
                    token=secrets.token_hex(32)
                    server=create_server(f,0,internal_access_token=token)
                    thread=threading.Thread(target=server.serve_forever,daemon=True,name='workspace-server')
                    thread.start()
                    item={'foundation':f,'server':server,'thread':thread,'token':token,'users':0,'last_used':time.monotonic()}
                    self.entries[workspace]=item
                except Exception:
                    if server:server.server_close()
                    f.close()
                    raise
            item['users']+=1;item['last_used']=time.monotonic()
        try:yield item
        finally:
            with self.lock:item['users']-=1;item['last_used']=time.monotonic()

    def close(self):
        self.stop.set();self.cleaner.join(timeout=5)
        with self.lock:
            for key in list(self.entries):self._remove(key)

class GatewayServer(ThreadingHTTPServer):
    daemon_threads=True
    allow_reuse_address=True

def create_gateway(engine_key,public_host,port=4338,root=ROOT,trusted_preview_proxy=False,bind_address='127.0.0.1'):
    if not isinstance(engine_key,str) or len(engine_key.encode('utf-8'))<32:raise ValueError('Engine key must contain at least 32 bytes')
    if not isinstance(public_host,str) or not HOST.fullmatch(public_host) or '..' in public_host:raise ValueError('A lowercase public hostname is required')
    manager=WorkspaceManager(root)
    class Handler(BaseHTTPRequestHandler):
        protocol_version='HTTP/1.1'
        def log_message(self,*args):pass
        def error_response(self,status,message):
            self.close_connection=True
            import json
            raw=json.dumps({'error':message}).encode('utf-8')
            try:
                self.send_response(status);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(raw)));self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(raw)
            except ConnectionError:self.close_connection=True
        def handle_request(self):
            keys=self.headers.get_all('X-Mitsukeru-Engine-Key',[]);ids=self.headers.get_all('X-Mitsukeru-Workspace',[])
            if len(keys)!=1 or not hmac.compare_digest(keys[0].encode('utf-8'),engine_key.encode('utf-8')):return self.error_response(403,'Access denied')
            if len(ids)!=1 or not WORKSPACE.fullmatch(ids[0]):return self.error_response(403,'Access denied')
            hosts=self.headers.get_all('Host',[]);origins=self.headers.get_all('Origin',[])
            valid_host=len(hosts)==1 and hosts[0].lower()==public_host
            if trusted_preview_proxy:
                forwarded=self.headers.get_all('X-Forwarded-Host',[]);protocols=self.headers.get_all('X-Forwarded-Proto',[])
                valid_host=(len(hosts)==1 and hosts[0].lower()=='localhost:'+str(self.server.server_port) and forwarded==[public_host] and protocols==['https'])
            if not valid_host or len(origins)>1 or (origins and origins[0]!='https://'+public_host):return self.error_response(403,'Origin denied')
            if self.command not in ('GET','POST'):return self.error_response(405,'Method not allowed')
            path=urlsplit(self.path).path
            routes=GET_ROUTES if self.command=='GET' else POST_ROUTES
            if not any(re.fullmatch(pattern,path) for pattern in routes):return self.error_response(404,'Not found')

            if self.headers.get_all('Transfer-Encoding',[]):return self.error_response(400,'Unsupported request encoding')
            lengths=self.headers.get_all('Content-Length',[])
            if len(lengths)>1:return self.error_response(400,'Invalid request length')
            try:length=int(lengths[0]) if lengths else 0
            except ValueError:return self.error_response(400,'Invalid request length')
            if length<0 or length>MAX_REQUEST_BYTES or (self.command=='GET' and length):return self.error_response(413,'Request body is too large')
            if self.command=='POST' and not origins:return self.error_response(403,'Origin required')
            if path=='/api/health':
                raw=b'{"service":"mitsukeru-research","status":"available"}'
                self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(raw)));self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(raw);return
            body=self.rfile.read(length) if length else None
            try:
                with manager.acquire(ids[0]) as item:
                    port=item['server'].server_port
                    conn=http.client.HTTPConnection('127.0.0.1',port,timeout=120)
                    headers={'Host':'127.0.0.1:'+str(port),'X-Mitsukeru-Internal-Key':item['token']}
                    if origins:headers['Origin']='http://127.0.0.1:'+str(port)
                    if body is not None:headers['Content-Length']=str(len(body))
                    if self.headers.get('Content-Type'):headers['Content-Type']=self.headers['Content-Type']
                    conn.request(self.command,self.path,body,headers)
                    response=conn.getresponse();raw=response.read()
                    self.send_response(response.status)
                    for name in ('Content-Type','Cache-Control','Content-Security-Policy','X-Content-Type-Options'):
                        value=response.getheader(name)
                        if value:self.send_header(name,value)
                    self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw);conn.close()
            except (ConnectionError,BrokenPipeError):self.close_connection=True
            except (ValueError,RuntimeError,OSError):self.error_response(503,'Research workspace is temporarily unavailable')
        def do_GET(self):self.handle_request()
        def do_POST(self):self.handle_request()
    try:
        server=GatewayServer((bind_address,port),Handler)
    except Exception:
        manager.close();raise
    server.workspace_manager=manager
    return server

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--port',type=int,default=4338);args=parser.parse_args()
    server=create_gateway(os.environ.get('MITSUKERU_ENGINE_KEY',''),os.environ.get('MITSUKERU_PUBLIC_HOST',''),args.port,
        trusted_preview_proxy=os.environ.get('MITSUKERU_TRUST_DAYTONA_PROXY')=='1',bind_address=os.environ.get('MITSUKERU_BIND_ADDRESS','127.0.0.1'))
    try:server.serve_forever()
    finally:server.server_close();server.workspace_manager.close()
if __name__=='__main__':main()


