from pathlib import Path
P=Path('E:/Codex-Projects/Mitsureku v2/release-work');p=P/'app/mitsukeru/hosting_activity.py';s=p.read_text();needle="    url=urlsplit(record.get('url',''))";addition='''    activity=record.get('activity_url')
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
''';s=s.replace(needle,addition+needle);p.write_text(s)
