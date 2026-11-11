from pathlib import Path
P=Path('E:/Codex-Projects/Mitsureku v2/release-work/deployment/daytona');p=P/'start-engine.sh';s=p.read_text();s=s.replace(': "${MITSUKERU_PUBLIC_HOST:?Set the exact preview hostname, without scheme or path}"\n','')
s=s.replace('PORT="${MITSUKERU_PORT:-4338}"','''PORT="${MITSUKERU_PORT:-4338}"
# The preview hostname is known only after sandbox creation. Persist just this
# non-secret host so a stopped sandbox can boot again without reconfiguration.
if [ -z "${MITSUKERU_PUBLIC_HOST:-}" ]; then
  while [ ! -s "$APP_ROOT/runtime-userdata/server-host.txt" ]; do sleep 1; done
  MITSUKERU_PUBLIC_HOST="$(cat "$APP_ROOT/runtime-userdata/server-host.txt")"
  export MITSUKERU_PUBLIC_HOST
fi''')
p.write_text(s,newline='\n')
F=Path('E:/Codex-Projects/MetaStability-x-Mitsukeru-v2/deployment/daytona')
for name in ('Dockerfile','requirements-linux.lock','start-engine.sh','preflight.py'):
 (F/name).write_text((P/name).read_text(),newline='\n')
# Service-only secrets; never packaged, displayed, or passed in command arguments.
import json,secrets
private=P.parents[1]/'private';private.mkdir(exist_ok=True)
f=private/'worker-engine-secrets.json'
if not f.exists():f.write_text(json.dumps({'MITSUKERU_ENGINE_KEY':secrets.token_urlsafe(48),'MITSUKERU_SESSION_KEY':secrets.token_urlsafe(48)},indent=2))
print('Prepared restart-safe host bootstrap and private engine/session secrets')
