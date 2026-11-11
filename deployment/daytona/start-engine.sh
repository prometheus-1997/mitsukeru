#!/bin/sh
set -eu
SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
: "${MITSUKERU_ENGINE_KEY:?Set the private engine token via the sandbox environment}"
APP_ROOT="${MITSUKERU_APP_ROOT:-/opt/mitsukeru/app}"
PORT="${MITSUKERU_PORT:-4338}"
# The preview hostname is known only after sandbox creation. Persist just this
# non-secret host so a stopped sandbox can boot again without reconfiguration.
if [ -z "${MITSUKERU_PUBLIC_HOST:-}" ]; then
  while [ ! -s "$APP_ROOT/runtime-userdata/server-host.txt" ]; do sleep 1; done
  MITSUKERU_PUBLIC_HOST="$(cat "$APP_ROOT/runtime-userdata/server-host.txt")"
  export MITSUKERU_PUBLIC_HOST
fi
PYTHON="${MITSUKERU_RUNTIME_ROOT:-/opt/mitsukeru/runtime}/python/bin/python"
export MITSUKERU_TRUST_DAYTONA_PROXY=1
export MITSUKERU_BIND_ADDRESS="${MITSUKERU_BIND_ADDRESS:-0.0.0.0}"
export PYTHONPATH="$APP_ROOT"
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 PYTHONUNBUFFERED=1
mkdir -p "$APP_ROOT/temp" "$APP_ROOT/runtime-userdata"
export TEMP="$APP_ROOT/temp" TMP="$APP_ROOT/temp" TMPDIR="$APP_ROOT/temp"
cd "$APP_ROOT"
"$PYTHON" "$SCRIPT_DIR/preflight.py" "$APP_ROOT"
exec "$PYTHON" -B -m mitsukeru.public_gateway --port "$PORT"
