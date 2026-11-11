import json,requests,datetime
from pathlib import Path
P=Path('E:/Codex-Projects/Mitsureku v2/release-work');private=P/'private/daytona';key=json.loads((private/'service-key.json').read_text())['value'];source=json.loads((private/'engine-state.json').read_text());build=source['buildInfo'];docker=build['dockerfileContent'];docker=docker.replace('ENTRYPOINT ["/opt/mitsukeru/deployment/daytona/start-engine.sh"]','ENTRYPOINT ["sleep","infinity"]')
body={'name':'mitsukeru-v2-gpu-validation','target':'earth','cpu':4,'memory':8,'disk':10,'gpu':1,'gpuType':['RTX-4090','L40S'],'buildInfo':{'dockerfileContent':docker,'contextHashes':build['contextHashes']},'public':False,'autoStopInterval':10,'autoDeleteInterval':0,'ttlMinutes':30,'labels':{'application':'mitsukeru-v2','purpose':'matched-cpu-gpu-validation'}}
r=requests.post('https://app.daytona.io/api/sandbox',headers={'Authorization':'Bearer '+key},json=body,timeout=120)
d=r.json();record={'http_status':r.status_code,'time_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
if r.ok:record.update(sandbox_id=d['id'],state=d.get('state'),cpu=d.get('cpu'),memory=d.get('memory'),gpu=d.get('gpu'));(private/'gpu-validation-sandbox.json').write_text(json.dumps({'sandbox_id':d['id']},indent=2))
else:record['error']=d.get('message',d.get('error','GPU request rejected'))
(P/'tests/results/daytona-gpu-provision.json').write_text(json.dumps(record,indent=2));print(json.dumps(record),flush=True)
