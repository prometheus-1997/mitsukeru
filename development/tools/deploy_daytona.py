import json,sys,datetime,os
from pathlib import Path
from daytona import Daytona,DaytonaConfig,CreateSandboxFromImageParams,Resources,Image
P=Path('E:/Codex-Projects/Mitsureku v2/release-work');F=Path('E:/Codex-Projects/MetaStability-x-Mitsukeru-v2');private=P/'private';private.mkdir(exist_ok=True)
c=json.loads((private/'daytona/config.json').read_text());p=next(x for x in c['profiles'] if x['id']==c['activeProfile'])
assert p['activeOrganizationId']=='8c29934b-38b3-412a-b351-951aed9c9831','IntelQuest AI organization must be selected'
a=p['api'];cfg=DaytonaConfig(api_url=a['url'],jwt_token=a['token']['accessToken'],organization_id=p['activeOrganizationId'],target='us',otel_enabled=False)
client=Daytona(cfg)
keys=json.loads((private/'worker-engine-secrets.json').read_text())
(F/'Dockerfile').write_text((F/'deployment/daytona/Dockerfile').read_text(),newline='\n')
print('Preparing curated image in IntelQuest AI; personal workspace untouched',flush=True)
image=Image.from_dockerfile(F/'Dockerfile',strict_context=True)
print('Curated Dockerfile validated',flush=True)
log=P/'temp/daytona-image-build.txt'
def build_log(line):
 with log.open('a',encoding='utf8') as f:f.write(line+'\n')
print('Uploading and building the scientific image...',flush=True)
sandbox=client.create(CreateSandboxFromImageParams(name='mitsukeru-v2-engine',image=image,resources=Resources(cpu=4,memory=8,disk=10),env_vars={'MITSUKERU_ENGINE_KEY':keys['MITSUKERU_ENGINE_KEY']},labels={'application':'mitsukeru-v2','purpose':'on-demand-oncology-engine'},public=False,auto_stop_interval=15,auto_archive_interval=1440,auto_delete_interval=-1),timeout=2400,on_snapshot_create_logs=build_log)
preview=sandbox.get_preview_link(4338)
from urllib.parse import urlsplit
host=urlsplit(preview.url).hostname
sandbox.process.exec('mkdir -p /opt/mitsukeru/app/runtime-userdata')
sandbox.fs.upload_file(host.encode(),'/opt/mitsukeru/app/runtime-userdata/server-host.txt')
record={'sandbox_id':sandbox.id,'organization_id':p['activeOrganizationId'],'region':'us','preview_url':preview.url,'preview_token':preview.token,'engine_key':keys['MITSUKERU_ENGINE_KEY'],'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
(private/'daytona/engine-connection.json').write_text(json.dumps(record,indent=2))
print(json.dumps({'status':'created','sandbox_id':sandbox.id,'organization':'IntelQuest AI','preview_url':preview.url,'auto_stop_minutes':15}),flush=True)
