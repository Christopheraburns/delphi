"""Application log capture so operators can inspect failures from the UI.

Records are JSON lines under DELPHI_DATA_DIR, so they survive restarts like review history.
Only Delphi's own loggers are captured (not per-request access logs). Callers must not log
secrets or repository content; this module does not redact.
"""
from __future__ import annotations

import json
import logging
from collections import deque
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from pathlib import Path

CAPTURED_LOGGERS = ("delphi", "uvicorn.error")
_review_id: ContextVar[str | None] = ContextVar("delphi_review_id", default=None)


@contextmanager
def review_context(review_id: str):
    """Tag every record logged inside this block with the review it belongs to."""
    token = _review_id.set(review_id)
    try:
        yield
    finally:
        _review_id.reset(token)


class _JsonLineFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "time": datetime.fromtimestamp(record.created, timezone.utc)
            .isoformat(timespec="seconds"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "review_id": _review_id.get(),
        }
        if record.exc_info:
            entry["detail"] = self.formatException(record.exc_info)[-4000:]
        return json.dumps(entry)


def _log_path(data_dir: Path) -> Path:
    return data_dir / "logs" / "delphi.jsonl"


def install(data_dir: Path) -> None:
    """Attach the file handler once; safe to call repeatedly (tests re-import the app)."""
    path = _log_path(data_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    logging.getLogger("delphi").setLevel(logging.INFO)
    for name in CAPTURED_LOGGERS:
        logger = logging.getLogger(name)
        if any(getattr(h, "delphi_capture", None) == path for h in logger.handlers):
            continue
        handler = RotatingFileHandler(path, maxBytes=1_000_000, backupCount=2, encoding="utf-8")
        handler.setFormatter(_JsonLineFormatter())
        handler.delphi_capture = path  # type: ignore[attr-defined]
        logger.addHandler(handler)


def recent(data_dir: Path, limit: int = 300, review_id: str | None = None,
           min_level: str | None = None) -> list[dict]:
    """Newest-first entries from the current log file, optionally filtered."""
    path = _log_path(data_dir)
    if not path.exists():
        return []
    threshold = logging.getLevelName(min_level) if min_level else 0
    if not isinstance(threshold, int):
        threshold = 0
    matched: deque[dict] = deque(maxlen=limit)
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue
            if review_id and entry.get("review_id") != review_id:
                continue
            if logging.getLevelName(entry.get("level", "INFO")) < threshold:
                continue
            matched.append(entry)
    return list(reversed(matched))
