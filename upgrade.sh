#!/bin/sh
# Upgrade from 0.3.0 through 0.6.0; preserve the private queue and configuration.
set -eu
umask 077
SOURCE=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
TARGET="$HOME/mcp-local"
PY="$TARGET/.venv/bin/python"
[ "$(uname -s)" = Darwin ] || { echo 'macOS only'; exit 1; }
[ "$(id -u)" -ne 0 ] || { echo 'Do not use sudo'; exit 1; }
[ "$SOURCE" != "$TARGET" ] || { echo 'Extract the release in a separate directory'; exit 1; }
[ -x "$PY" ] && [ -f "$TARGET/core.py" ] || { echo 'Existing installation not found'; exit 1; }
command -v brew >/dev/null
cd "$SOURCE"
"$PY" -m unittest discover -s tests -v
"$PY" ctl.py validate-config
BACKUP=$(mktemp -d "$HOME/meu-mcp-code-backup-070.XXXXXX")
FILES='core.py worker.py host_worker.py native.py native_dev.py egress_proxy.py server.py ctl.py smoke_mcp.py install.sh README.md requirements.txt mcp-stdio tunnel.sh upgrade.sh Dockerfile.development .dockerignore'
for f in $FILES; do
    [ -f "$SOURCE/$f" ] || { echo "Missing release file $f"; exit 1; }
    if [ -f "$TARGET/$f" ]; then cp -p "$TARGET/$f" "$BACKUP/$f"; fi
done
mkdir "$BACKUP/tests"
for f in "$TARGET/tests/"*.py; do [ ! -f "$f" ] || cp -p "$f" "$BACKUP/tests/"; done
stopping=0
changed=0
complete=0
recover() {
    result=$?
    trap - 0 HUP INT TERM
    if [ "$complete" -eq 1 ] || [ "$stopping" -eq 0 ]; then exit "$result"; fi
    set +e
    echo "Upgrade stopped (exit $result). Code backup: $BACKUP" >&2
    if [ "$changed" -eq 1 ]; then
        if "$PY" "$SOURCE/ctl.py" agent stop worker; then
            for f in $FILES; do
                if [ -f "$BACKUP/$f" ]; then cp -p "$BACKUP/$f" "$TARGET/$f"; else rm -f "$TARGET/$f"; fi
            done
            for f in "$SOURCE/tests/"*.py; do
                n=$(basename "$f")
                if [ -f "$BACKUP/tests/$n" ]; then cp -p "$BACKUP/tests/$n" "$TARGET/tests/$n"; else rm -f "$TARGET/tests/$n"; fi
            done
            echo 'Previous code restored. Queue and config were not replaced.' >&2
        else
            echo 'Could not stop the worker safely; inspect locally before restoring the backup.' >&2
        fi
    fi
    cd "$TARGET"
    "$PY" ctl.py agent install worker
    brew services start openai/tools/tunnel-client
    exit "$result"
}
trap recover 0
trap 'exit 130' HUP INT TERM
stopping=1
brew services stop openai/tools/tunnel-client
cd "$TARGET"
"$PY" -c 'import core; jobs=core.system_status()["jobs"]; assert not any(jobs.get(s,0) for s in ("queued","running","cleanup_pending")), "Finish or cancel active jobs before upgrading"'
# Use the new stop implementation, which waits until launchd has unloaded the service.
"$PY" "$SOURCE/ctl.py" agent stop worker
"$PY" -c 'import core,fcntl,time; f=open(core.home()/"worker.lock","a"); deadline=time.monotonic()+30
while True:
    try: fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB); break
    except BlockingIOError:
        if time.monotonic()>deadline: raise RuntimeError("Worker still running")
        time.sleep(.5)'
"$PY" -c 'import core; jobs=core.system_status()["jobs"]; assert not any(jobs.get(s,0) for s in ("queued","running","cleanup_pending")), "Active job found after stopping worker"'
changed=1
for f in $FILES; do cp -p "$SOURCE/$f" "$TARGET/$f"; done
mkdir -p "$TARGET/tests"
cp -p "$SOURCE/tests/"*.py "$TARGET/tests/"
"$PY" ctl.py validate-config
STARTED=$(date +%s)
"$PY" ctl.py agent install worker
"$PY" - "$STARTED" <<'PY'
import core,sys,time
since=int(sys.argv[1]); deadline=time.monotonic()+60
while time.monotonic()<deadline:
    s=core.system_status()
    if s['worker_online'] and s['docker_ready'] and s['last_heartbeat']>=since:
        print('Fresh worker heartbeat and Docker readiness: PASS'); break
    time.sleep(1)
else: raise SystemExit('Worker did not become ready')
PY
"$PY" smoke_mcp.py
brew services start openai/tools/tunnel-client
"$PY" ctl.py status
complete=1
printf '\nUpdated. Previous source: %s\n' "$BACKUP"
printf 'Existing authorizations and pending jobs are unchanged. Online development requires a separate explicit local opt-in; existing network policy is preserved.\n'
