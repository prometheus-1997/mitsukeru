import json,requests,datetime
from pathlib import Path
P=Path('E:/Codex-Projects/Mitsureku v2/release-work');private=P/'private';c=json.loads((private/'daytona/config.json').read_text());profile=next(x for x in c['profiles'] if x['id']==c['activeProfile']);assert profile['activeOrganizationId']=='8c29934b-38b3-412a-b351-951aed9c9831'
api=profile['api'];headers={'Authorization':'Bearer '+api['token']['accessToken'],'X-Daytona-Organization-ID':profile['activeOrganizationId']};name='mitsukeru-v2-on-demand';f=private/'daytona/service-key.json'
if f.exists():record=json.loads(f.read_text());print('Using the previously approved Mitsukeru service key')
else:
 expires=(datetime.datetime.now(datetime.timezone.utc)+datetime.timedelta(days=90)).isoformat()
 r=requests.post(api['url'].rstrip('/')+'/api-keys',headers=headers,json={'name':name,'permissions':['write:sandboxes'],'expiresAt':expires},timeout=45)
 if not r.ok:print({'status':r.status_code,'error':r.json().get('message')});raise SystemExit(1)
 record=r.json();f.write_text(json.dumps(record,indent=2));print({'service_key_created':True,'name':name,'expires':expires,'response_fields':list(record)})
key=record.get('value') or record.get('key') or record.get('apiKey');assert isinstance(key,str)
w=private/'worker-engine-secrets.json';secrets=json.loads(w.read_text());secrets['DAYTONA_CONTROL_KEY']=key;w.write_text(json.dumps(secrets,indent=2))
print({'permissions':['write:sandboxes'],'billing_read':'Not granted by current IntelQuest AI role; no payment settings are changed'})
