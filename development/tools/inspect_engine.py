import json
from pathlib import Path
from daytona import Daytona,DaytonaConfig
P=Path('E:/Codex-Projects/Mitsureku v2/release-work');record=json.loads((P/'private/daytona/service-key.json').read_text());client=Daytona(DaytonaConfig(api_key=record['value'],target='us',otel_enabled=False))
s=client.get('mitsukeru-v2-engine')
print(json.dumps({'id':s.id,'state':str(s.state),'name':s.name,'cpu':s.cpu,'memory':s.memory,'disk':s.disk}))
(P/'private/daytona/pending-engine.json').write_text(json.dumps({'sandbox_id':s.id,'organization_id':'8c29934b-38b3-412a-b351-951aed9c9831'}))
