"""Single-instance SQLite review repository; schema is deliberately small for MVP."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from delphi.models import LLMCall, ReviewReport, ReviewTicket


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class ReviewStore:
    def __init__(self, data_dir: Path):
        self.data_dir = data_dir
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.path = data_dir / "delphi.sqlite3"
        self.initialize()

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=30)
        connection.row_factory = sqlite3.Row
        return connection

    def initialize(self) -> None:
        with self.connect() as connection:
            connection.execute("PRAGMA journal_mode=WAL")
            connection.execute("""CREATE TABLE IF NOT EXISTS reviews (
                id TEXT PRIMARY KEY, state TEXT NOT NULL, repo TEXT NOT NULL,
                created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
                error TEXT, result_json TEXT
            )""")
            # Kept apart from result_json: raw responses and reasoning can be large.
            connection.execute("""CREATE TABLE IF NOT EXISTS llm_calls (
                review_id TEXT NOT NULL, seq INTEGER NOT NULL, call_json TEXT NOT NULL,
                PRIMARY KEY (review_id, seq)
            )""")

    def recover(self) -> None:
        with self.connect() as connection:
            connection.execute("UPDATE reviews SET state='interrupted', updated_at=? WHERE state IN ('queued','running')", (_now(),))

    def create(self, repo: str) -> ReviewTicket:
        identifier = str(uuid4())
        created_at = _now()
        with self.connect() as connection:
            connection.execute("INSERT INTO reviews (id, state, repo, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                               (identifier, "queued", repo, created_at, created_at))
        return self.get(identifier)

    def update(self, identifier: str, state: str, *, report: ReviewReport | None = None,
               error: str | None = None) -> None:
        with self.connect() as connection:
            connection.execute(
                "UPDATE reviews SET state=?, updated_at=?, error=?, result_json=? WHERE id=?",
                (state, _now(), error, report.model_dump_json() if report else None, identifier),
            )

    def save_llm_calls(self, identifier: str, calls: list[LLMCall]) -> None:
        with self.connect() as connection:
            connection.executemany(
                "INSERT OR REPLACE INTO llm_calls (review_id, seq, call_json) VALUES (?, ?, ?)",
                [(identifier, call.seq, call.model_dump_json()) for call in calls])

    def llm_calls(self, identifier: str) -> list[LLMCall]:
        with self.connect() as connection:
            rows = connection.execute(
                "SELECT call_json FROM llm_calls WHERE review_id=? ORDER BY seq", (identifier,)
            ).fetchall()
        return [LLMCall.model_validate_json(row["call_json"]) for row in rows]

    def get(self, identifier: str) -> ReviewTicket | None:
        with self.connect() as connection:
            row = connection.execute("SELECT * FROM reviews WHERE id=?", (identifier,)).fetchone()
        if row is None:
            return None
        return ReviewTicket(review_id=row["id"], state=row["state"], repository_url=row["repo"],
                            created_at=row["created_at"], updated_at=row["updated_at"], error=row["error"],
                            report=ReviewReport.model_validate(json.loads(row["result_json"])) if row["result_json"] else None)

    def latest(self, limit: int = 15) -> list[ReviewTicket]:
        with self.connect() as connection:
            rows = connection.execute("SELECT id FROM reviews ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
        return [ticket for row in rows if (ticket := self.get(row["id"])) is not None]
