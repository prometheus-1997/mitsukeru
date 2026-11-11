import json
from pathlib import Path
from daytona import Daytona,DaytonaConfig
P=Path('E:/Codex-Projects/Mitsureku v2/release-work');key=json.loads((P/'private/daytona/service-key.json').read_text())['value'];s=Daytona(DaytonaConfig(api_key=key,target='us',otel_enabled=False)).get('mitsukeru-v2-engine')
s.fs.upload_file(str(P/'app/mitsukeru/affinity.py'),'/opt/mitsukeru/app/mitsukeru/affinity.py');s.stop(timeout=120);s.start(timeout=180);print('Precision-corrected engine restarted; original model tensors unchanged',flush=True)
