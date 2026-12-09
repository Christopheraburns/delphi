"""Cloudera AI Workbench Application entrypoint (select this Python script in UI)."""
from __future__ import annotations

import os
import sys
from pathlib import Path


def main() -> None:
    os.chdir(Path(__file__).resolve().parent)
    port = os.environ.get("CDSW_APP_PORT", os.environ.get("PORT", "8080"))
    if not port.isdigit() or not 1 <= int(port) <= 65535:
        raise ValueError("Invalid application port")
    # Cloudera Workbench app proxy normally routes to localhost on the app port.
    # Docker uses start.sh with 0.0.0.0 inside the container instead.
    host = os.environ.get("DELPHI_BIND_HOST", "127.0.0.1")
    os.execv(sys.executable, [sys.executable, "-m", "uvicorn", "delphi.web:app",
                             "--host", host, "--port", port, "--workers", "1"])


if __name__ == "__main__":
    main()
