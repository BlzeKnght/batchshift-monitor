"""Transactional report persistence. Only derived findings enter the database."""

import json
import sqlite3
from contextlib import closing
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from .drift import Comparison


class ReportStore:
    """Open a short-lived SQLite connection for each operation."""

    def __init__(self, path: Path) -> None:
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS reports (
                    id TEXT PRIMARY KEY, created TEXT NOT NULL, title TEXT NOT NULL,
                    alerts INTEGER NOT NULL, payload TEXT NOT NULL
                )
            """)

    def save(self, comparison: Comparison, title: str) -> dict[str, Any]:
        report = {
            "id": uuid4().hex,
            "created": datetime.now(UTC).isoformat(timespec="seconds"),
            "title": title,
            "alerts": sum(f.status == "review" for f in comparison.features),
            **asdict(comparison),
        }
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute(
                "INSERT INTO reports (id, created, title, alerts, payload) "
                "VALUES (:id, :created, :title, :alerts, :payload)",
                {**report, "payload": json.dumps(report, allow_nan=False)},
            )
        return report

    def recent(self) -> list[dict[str, Any]]:
        with closing(sqlite3.connect(self.path)) as db:
            db.row_factory = sqlite3.Row
            rows = db.execute(
                "SELECT id, created, title, alerts FROM reports "
                "ORDER BY rowid DESC LIMIT 20"
            )
            return [dict(row) for row in rows]

    def get(self, report_id: str) -> dict[str, Any] | None:
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute(
                "SELECT payload FROM reports WHERE id = ?", (report_id,)
            ).fetchone()
        return json.loads(row[0]) if row else None
