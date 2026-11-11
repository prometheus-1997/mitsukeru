import json,datetime
from pathlib import Path
from urllib.parse import urlsplit
from daytona import Daytona,DaytonaConfig
P=Path('E:/Codex-Projects/Mitsureku v2/release-work');private=P/'private';key=json.loads((private/'daytona/service-key.json').read_text())['value'];client=Daytona(DaytonaConfig(api_key=key,target='us',otel_enabled=False));s=client.get('mitsukeru-v2-engine')
print('Starting existing IntelQuest AI engine...',flush=True);s.start(timeout=300)
print('Sandbox started; configuring the private preview',flush=True);preview=s.get_preview_link(4338);host=urlsplit(preview.url).hostname
r=s.process.exec('mkdir -p /opt/mitsukeru/app/runtime-userdata',timeout=30)
if r.exit_code:raise RuntimeError('Sandbox filesystem setup failed')
s.fs.upload_file(json.dumps({'url':preview.url,'token':preview.token}).encode(),'/opt/mitsukeru/app/runtime-userdata/preview-access.json')
s.fs.upload_file(host.encode(),'/opt/mitsukeru/app/runtime-userdata/server-host.txt')
record={'sandbox_id':s.id,'organization_id':'8c29934b-38b3-412a-b351-951aed9c9831','region':'us','preview_url':preview.url,'preview_token':preview.token,'configured_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
(private/'daytona/engine-connection.json').write_text(json.dumps(record,indent=2));print(json.dumps({'id':s.id,'preview_url':preview.url,'state':str(s.state)}),flush=True)
