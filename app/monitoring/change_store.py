
import sqlite3
import json
from pathlib import Path
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse


BASE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "proactive_monitoring.db"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_connection() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(DB_PATH, timeout=15)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_database() -> None:
    with get_connection() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS monitored_sources (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                url TEXT NOT NULL,
                baseline_content TEXT NOT NULL,
                check_interval_minutes INTEGER NOT NULL DEFAULT 60,
                last_checked_at TEXT,
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS change_notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_id INTEGER NOT NULL,
                old_content TEXT NOT NULL,
                new_content TEXT NOT NULL,
                summary TEXT NOT NULL,
                verified INTEGER NOT NULL DEFAULT 0,
                is_read INTEGER NOT NULL DEFAULT 0,
                detected_at TEXT NOT NULL,
                previous_facts TEXT NOT NULL DEFAULT '[]',
                updated_facts TEXT NOT NULL DEFAULT '[]',
                confidence REAL,
                FOREIGN KEY(source_id)
                    REFERENCES monitored_sources(id)
                    ON DELETE CASCADE
            )
        """)

        # Safely migrate databases created by earlier VERITAS versions.
        existing_columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(change_notifications)"
            ).fetchall()
        }

        migrations = {
            "previous_facts": (
                "ALTER TABLE change_notifications "
                "ADD COLUMN previous_facts TEXT NOT NULL DEFAULT '[]'"
            ),
            "updated_facts": (
                "ALTER TABLE change_notifications "
                "ADD COLUMN updated_facts TEXT NOT NULL DEFAULT '[]'"
            ),
            "confidence": (
                "ALTER TABLE change_notifications "
                "ADD COLUMN confidence REAL"
            ),
        }

        for column, statement in migrations.items():
            if column not in existing_columns:
                connection.execute(statement)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_notifications_source
            ON change_notifications(source_id)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_notifications_unread
            ON change_notifications(is_read)
        """)


def create_source(
    title: str,
    url: str,
    baseline_content: str,
    check_interval_minutes: int = 60,
) -> int:
    title = title.strip()
    url = url.strip()
    baseline_content = baseline_content.strip()

    parsed = urlparse(url)

    if not title:
        raise ValueError("Source title cannot be empty.")

    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("A valid HTTP or HTTPS URL is required.")

    if not baseline_content:
        raise ValueError("Baseline content cannot be empty.")

    if check_interval_minutes < 5:
        raise ValueError("Minimum monitoring interval is 5 minutes.")

    initialize_database()

    with get_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")
        if connection.execute("SELECT 1 FROM monitored_sources WHERE url=? AND is_active=1",(url,)).fetchone():
            raise ValueError("This website is already actively monitored.")
        cursor = connection.execute(
            """
            INSERT INTO monitored_sources (
                title, url, baseline_content,
                check_interval_minutes, created_at
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                title,
                url,
                baseline_content,
                check_interval_minutes,
                _now(),
            ),
        )

        return int(cursor.lastrowid)


def get_source(source_id: int) -> dict[str, Any] | None:
    initialize_database()

    with get_connection() as connection:
        row = connection.execute(
            "SELECT * FROM monitored_sources WHERE id = ?",
            (source_id,),
        ).fetchone()

        return dict(row) if row else None


def list_sources(active_only: bool = False) -> list[dict[str, Any]]:
    initialize_database()

    query = "SELECT * FROM monitored_sources"

    if active_only:
        query += " WHERE is_active = 1"

    query += " ORDER BY created_at DESC"

    with get_connection() as connection:
        rows = connection.execute(query).fetchall()
        return [dict(row) for row in rows]


def update_source_snapshot(
    source_id: int,
    new_content: str,
) -> None:
    initialize_database()

    with get_connection() as connection:
        connection.execute(
            """
            UPDATE monitored_sources
            SET baseline_content = ?,
                last_checked_at = ?
            WHERE id = ?
            """,
            (new_content.strip(), _now(), source_id),
        )


def record_notification(
    source_id: int,
    old_content: str,
    new_content: str,
    summary: str,
    verified: bool,
    previous_facts: list[str] | None = None,
    updated_facts: list[str] | None = None,
    confidence: float | None = None,
    advance_snapshot: bool = False,
) -> int:
    initialize_database()

    with get_connection() as connection:
        if advance_snapshot:
            connection.execute("BEGIN IMMEDIATE")
            current = connection.execute("SELECT baseline_content FROM monitored_sources WHERE id=?", (source_id,)).fetchone()
            if current is None or current["baseline_content"] != old_content:
                return 0
        cursor = connection.execute(
            """
            INSERT INTO change_notifications (
                source_id,
                old_content,
                new_content,
                summary,
                verified,
                detected_at,
                previous_facts,
                updated_facts,
                confidence
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                source_id,
                old_content,
                new_content,
                summary,
                int(verified),
                _now(),
                json.dumps(previous_facts or []),
                json.dumps(updated_facts or []),
                confidence,
            ),
        )

        if advance_snapshot:
            connection.execute("UPDATE monitored_sources SET baseline_content=?, last_checked_at=? WHERE id=?", (new_content.strip(), _now(), source_id))
        return int(cursor.lastrowid)


def list_notifications(
    unread_only: bool = False,
    limit: int = 50,
) -> list[dict[str, Any]]:
    initialize_database()

    query = """
        SELECT
            n.*,
            s.title AS source_title,
            s.url AS source_url
        FROM change_notifications n
        JOIN monitored_sources s ON s.id = n.source_id
    """

    if unread_only:
        query += " WHERE n.is_read = 0"

    query += " ORDER BY n.detected_at DESC LIMIT ?"

    with get_connection() as connection:
        rows = connection.execute(query, (limit,)).fetchall()

        notifications = []

        for row in rows:
            notification = dict(row)

            notification["previous_facts"] = json.loads(
                notification["previous_facts"] or "[]"
            )
            notification["updated_facts"] = json.loads(
                notification["updated_facts"] or "[]"
            )

            notifications.append(notification)

        return notifications


def mark_notification_read(notification_id: int) -> None:
    initialize_database()

    with get_connection() as connection:
        connection.execute(
            """
            UPDATE change_notifications
            SET is_read = 1
            WHERE id = ?
            """,
            (notification_id,),
        )


def deactivate_source(source_id: int) -> None:
    initialize_database()

    with get_connection() as connection:
        connection.execute(
            """
            UPDATE monitored_sources
            SET is_active = 0
            WHERE id = ?
            """,
            (source_id,),
        )


def delete_source(source_id: int) -> None:
    initialize_database()

    with get_connection() as connection:
        connection.execute(
            "DELETE FROM monitored_sources WHERE id = ?",
            (source_id,),
        )


initialize_database()


def mark_source_checked(source_id: int) -> None:
    """Record a monitoring attempt without modifying the baseline."""
    initialize_database()

    with get_connection() as connection:
        connection.execute(
            """
            UPDATE monitored_sources
            SET last_checked_at = ?
            WHERE id = ?
            """,
            (_now(), source_id),
        )
