
import json
import sqlite3
from pathlib import Path
from datetime import datetime, timezone
from typing import Any

from app.core.config import settings


class ActivityMonitor:
    """Persistent query history and activity monitoring."""

    def __init__(self, db_path: str | Path | None = None):
        self.db_path = Path(
            db_path or settings.DATA_DIR / "veritas_activity.db"
        )
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    def connect(self):
        return sqlite3.connect(str(self.db_path), timeout=30)

    def initialize(self):
        with self.connect() as connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS query_activity (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    query TEXT NOT NULL,
                    status TEXT NOT NULL,
                    decision TEXT,
                    duration_seconds REAL,
                    details TEXT,
                    created_at TEXT NOT NULL
                )
            """)

    def record(
        self,
        query: str,
        status: str,
        decision: str | None = None,
        duration_seconds: float | None = None,
        details: dict[str, Any] | None = None,
    ) -> int:
        if not query or not query.strip():
            raise ValueError("Query cannot be empty.")

        if status not in {"success", "failure"}:
            raise ValueError("Status must be success or failure.")

        with self.connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO query_activity (
                    query, status, decision, duration_seconds,
                    details, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    query.strip(),
                    status,
                    decision,
                    duration_seconds,
                    json.dumps(details or {}),
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
            return int(cursor.lastrowid)

    def history(self, limit: int = 50) -> list[dict[str, Any]]:
        if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
            raise ValueError("Limit must be a positive integer.")

        with self.connect() as connection:
            connection.row_factory = sqlite3.Row
            rows = connection.execute(
                """
                SELECT * FROM query_activity
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()

        results = []

        for row in rows:
            item = dict(row)
            item["details"] = json.loads(item["details"])
            results.append(item)

        return results

    def summary(self) -> dict[str, int]:
        with self.connect() as connection:
            row = connection.execute("""
                SELECT
                    COUNT(*) AS total,
                    SUM(CASE WHEN status = 'success' THEN 1 ELSE 0 END)
                        AS successful,
                    SUM(CASE WHEN status = 'failure' THEN 1 ELSE 0 END)
                        AS failed
                FROM query_activity
            """).fetchone()

        return {
            "total": row[0] or 0,
            "successful": row[1] or 0,
            "failed": row[2] or 0,
        }
