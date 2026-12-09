#!/usr/bin/env sh
set -eu
cd "$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
PORT="${CDSW_APP_PORT:-${PORT:-8080}}"
# Workbench application proxy publishes CDSW_APP_PORT. Docker maps 127.0.0.1 on host.
exec python -m uvicorn delphi.web:app --host 0.0.0.0 --port "$PORT" --workers 1
