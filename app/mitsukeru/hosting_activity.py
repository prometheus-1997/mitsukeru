"""Keep Daytona awake only while the gateway owns actual unfinished jobs."""
import json,os,urllib.request
from pathlib import Path
from urllib.parse import urlsplit

def refresh_active_compute(root,active,opener=urllib.request.urlopen):
    if not active:return 'idle'
    path=Path(root)/'runtime-userdata/preview-access.json'
    if not path.is_file():return 'local'
    record=json.loads(path.read_text(encoding='utf8'))
    activity=record.get('activity_url')
    if activity:
        endpoint=urlsplit(activity)
        if endpoint.scheme!='https' or endpoint.hostname not in ('metastability.tech','mitsukeru.metastability.tech') or endpoint.path!='/api/engine/activity' or endpoint.query or endpoint.fragment or endpoint.username or endpoint.password:
            raise ValueError('Invalid engine activity endpoint')
        key=os.environ.get('MITSUKERU_ENGINE_KEY','')
        if len(key)<32:raise ValueError('Missing engine activity credential')
        request=urllib.request.Request(activity,data=b'{}',method='POST',headers={'Content-Type':'application/json','X-Mitsukeru-Engine-Key':key})
        with opener(request,timeout=10) as response:
            if response.status!=200:raise OSError('Active compute heartbeat failed')
        return 'active'
    url=urlsplit(record.get('url',''))
    expected=os.environ.get('MITSUKERU_PUBLIC_HOST','')
    if url.scheme!='https' or not url.hostname or url.hostname!=expected or url.username or url.password or url.path not in ('','/') or url.query or url.fragment:raise ValueError('Invalid self-preview identity')
    token=record.get('token');key=os.environ.get('MITSUKERU_ENGINE_KEY','')
    if not isinstance(token,str) or not token or len(key)<32:raise ValueError('Missing self-preview credentials')
    request=urllib.request.Request('https://'+url.netloc+'/api/health',headers={'X-Daytona-Preview-Token':token,'X-Mitsukeru-Engine-Key':key,'X-Mitsukeru-Workspace':'00000000000000000000000000000000'})
    with opener(request,timeout=10) as response:
        if response.status!=200:raise OSError('Active compute heartbeat failed')
    return 'active'
