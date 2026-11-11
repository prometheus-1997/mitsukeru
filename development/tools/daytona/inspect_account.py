import json,requests
from pathlib import Path
D=Path('E:/Codex-Projects/Mitsureku v2/release-work');c=json.loads((D/'private/daytona/config.json').read_text());p=next(x for x in c['profiles'] if x['id']==c['activeProfile']);org=p['activeOrganizationId'];a=p['api'];token=a.get('key') or a['token']['accessToken'];headers={'Authorization':'Bearer '+token,'X-Daytona-Organization-ID':org}
result={}
for name,url in [('wallet','https://billing.app.daytona.io/v2/organization/'+org+'/wallet'),('tier','https://billing.app.daytona.io/v2/organization/'+org+'/tier'),('organization',a['url']+'/organizations/'+org),('usage',a['url']+'/organizations/'+org+'/usage')]:
 r=requests.get(url,headers=headers,timeout=40)
 try:body=r.json()
 except Exception:body={'error':'Non-JSON response'}
 result[name]={'status':r.status_code,'body':body}
(D/'private/daytona/account-inspection.json').write_text(json.dumps(result,indent=2))
for name,row in result.items():
 if name in ('wallet','tier'):print(name,row)
 else:print(name,{'status':row['status'],'body':{k:v for k,v in row['body'].items() if any(w in k.lower() for w in ('limit','max','quota','usage','suspended'))}})
