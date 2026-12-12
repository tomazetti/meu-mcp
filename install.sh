#!/bin/sh
set -eu
umask 077
cd "$(dirname "$0")"
if [ "$(uname -s)" != Darwin ]; then echo 'This installer is for macOS.' >&2; exit 1; fi
PYTHON=${PYTHON:-python3.12}
"$PYTHON" -c 'import sys; assert sys.version_info >= (3,11), "Python >=3.11 required"'
command -v docker >/dev/null || { echo "Docker CLI not found." >&2; exit 1; }
if ! docker info >/dev/null 2>&1; then echo 'Start Docker Desktop before installing.' >&2; exit 1; fi
if command -v uv >/dev/null 2>&1; then
  uv venv --python "$PYTHON" .venv
  uv pip install --python .venv/bin/python -r requirements.txt
else
  "$PYTHON" -m venv .venv
  .venv/bin/python -m pip install -r requirements.txt
fi
.venv/bin/python -m unittest discover -s tests -v
# Explicitly require an existing, locally reviewed image; do not download implicitly.
.venv/bin/python ctl.py init-demo
.venv/bin/python ctl.py init-native-demo
.venv/bin/python ctl.py validate-config
printf '\nInstalled locally. Start worker with:\n  .venv/bin/python ctl.py agent install worker\n'
