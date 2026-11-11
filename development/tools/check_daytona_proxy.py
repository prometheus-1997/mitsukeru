import json,requests
from pathlib import Path
from daytona import Daytona,DaytonaConfig
P=Path('E:/Codex-Projects/Mitsureku v2/release-work');key=json.loads((P/'private/daytona/service-key.json').read_text())['value'];client=Daytona(DaytonaConfig(api_key=key,target='us',otel_enabled=False));s=client.get('mitsukeru-v2-engine')
script=b'''from http.server import BaseHTTPRequestHandler,HTTPServer
import json
class H(BaseHTTPRequestHandler):
 def do_GET(self):
  x=json.dumps({k:self.headers.get(k) for k in ['Host','Origin','X-Forwarded-Host','X-Forwarded-Proto']}).encode();self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(x)));self.end_headers();self.wfile.write(x)
 def log_message(self,*args):pass
HTTPServer(('0.0.0.0',4337),H).serve_forever()
'''
s.fs.upload_file(script,'/opt/mitsukeru/app/temp/proxy-check.py');r=s.process.exec('nohup /opt/mitsukeru/runtime/python/bin/python -B /opt/mitsukeru/app/temp/proxy-check.py >/opt/mitsukeru/app/temp/proxy-check.txt 2>&1 &',timeout=10)
p=s.get_preview_link(4337);r=requests.get(p.url,headers={'X-Daytona-Preview-Token':p.token},timeout=30);print({'status':r.status_code,'proxy_header_diagnostic':r.json()})
