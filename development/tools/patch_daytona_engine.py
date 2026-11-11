import json,requests
from pathlib import Path
from daytona import Daytona,DaytonaConfig,FileUpload
P=Path('E:/Codex-Projects/Mitsureku v2/release-work');F=Path('E:/Codex-Projects/MetaStability-x-Mitsukeru-v2');private=P/'private';key=json.loads((private/'daytona/service-key.json').read_text())['value'];client=Daytona(DaytonaConfig(api_key=key,target='us',otel_enabled=False));s=client.get('mitsukeru-v2-engine')
I=json.loads((P/'backend-runtime-inventory.json').read_text());files=[FileUpload(str(F/'app'/n),'/opt/mitsukeru/app/'+n) for n in I['backend_modules']+I['required_script_closure']]
files.append(FileUpload((P/'deployment/daytona/start-engine.sh').read_bytes().replace(b'\r\n',b'\n'),'/opt/mitsukeru/deployment/daytona/start-engine.sh'))
preview=s.get_preview_link(4338);files.append(FileUpload(json.dumps({'url':preview.url,'token':preview.token,'activity_url':'https://metastability.tech/api/engine/activity'}).encode(),'/opt/mitsukeru/app/runtime-userdata/preview-access.json'))
s.fs.upload_files(files);print('Patched '+str(len(files))+' small runtime files; native image retained',flush=True)
s.stop(timeout=120);s.start(timeout=180);preview=s.get_preview_link(4338);c=json.loads((private/'daytona/engine-connection.json').read_text());c.update(preview_url=preview.url,preview_token=preview.token);(private/'daytona/engine-connection.json').write_text(json.dumps(c,indent=2))
print(json.dumps({'status':'restarted','sandbox_id':s.id,'build_info_keys':list(s.build_info.to_dict()) if hasattr(s,'build_info') and s.build_info else []}),flush=True)
