import json,requests
from pathlib import Path
P=Path('E:/Codex-Projects/Mitsureku v2/release-work');key=json.loads((P/'private/daytona/service-key.json').read_text())['value'];id=json.loads((P/'private/daytona/pending-engine.json').read_text())['sandbox_id']
r=requests.get('https://app.daytona.io/api/sandbox/'+id,headers={'Authorization':'Bearer '+key},timeout=40);r.raise_for_status();d=r.json();(P/'private/daytona/engine-state.json').write_text(json.dumps(d,indent=2));print({k:v for k,v in d.items() if any(w in k.lower() for w in ('state','image','snapshot','error','stop','class','region'))})
