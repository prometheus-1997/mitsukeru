import json,requests
from pathlib import Path
P=Path('E:/Codex-Projects/Mitsureku v2/release-work');c=json.loads((P/'private/daytona/engine-connection.json').read_text());keys=json.loads((P/'private/worker-engine-secrets.json').read_text());headers={'X-Daytona-Preview-Token':c['preview_token'],'X-Mitsukeru-Engine-Key':keys['MITSUKERU_ENGINE_KEY'],'X-Mitsukeru-Workspace':'0123456789abcdef0123456789abcdef'}
for path in ('/api/health','/api/targets'):
 r=requests.get(c['preview_url']+path,headers=headers,timeout=90);print({'path':path,'status':r.status_code,'content_type':r.headers.get('Content-Type'),'body':r.text[:220] if r.status_code!=200 or path.endswith('health') else 'target_count='+str(len(r.json()['targets']))})
d=json.loads((P/'research/pocket-design/async-job-test.json').read_text());print('ASYNC SUMMARY',{k:({a:b for a,b in v.items() if a not in ('observed_progress','result')}if isinstance(v,dict) else v) for k,v in d.items()})
