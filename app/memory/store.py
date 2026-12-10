
import json
import sqlite3
import uuid

from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

from app.core.config import settings
from app.core.embeddings import embedding_service


class EpisodicMemory:
    """Persistent semantic memory backed by SQLite."""

    def __init__(
        self,
        db_path: str | Path | None = None,
        embedder=None,
        dedup_threshold: float = 0.90,
    ):
        if not 0.0 <= dedup_threshold <= 1.0:
            raise ValueError(
                "Deduplication threshold must be between 0 and 1."
            )

        self.db_path = Path(db_path or settings.SQLITE_DB_PATH)
        self.embedder = embedder or embedding_service
        self.dimension = settings.EMBEDDING_DIMENSIONS
        self.dedup_threshold = dedup_threshold

        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize_database()

    @contextmanager
    def _connect(self):
        """Open a database connection and always close it."""
        connection = sqlite3.connect(str(self.db_path), timeout=30)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")

        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def _initialize_database(self):
        with self._connect() as connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS memories (
                    id TEXT PRIMARY KEY,
                    content TEXT NOT NULL,
                    embedding BLOB NOT NULL,
                    metadata TEXT NOT NULL DEFAULT '{}',
                    status TEXT NOT NULL DEFAULT 'active'
                        CHECK(status IN ('active', 'superseded')),
                    created_at TEXT NOT NULL,
                    superseded_by TEXT,
                    FOREIGN KEY(superseded_by)
                        REFERENCES memories(id) ON DELETE SET NULL
                )
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_memories_status
                ON memories(status)
            """)

    def _embed(self, text: str) -> np.ndarray:
        vector = np.asarray(
            self.embedder.embed_query(text),
            dtype=np.float32,
        ).reshape(-1)

        if vector.shape != (self.dimension,):
            raise ValueError(
                f"Expected an embedding with {self.dimension} dimensions; "
                f"received {vector.shape}."
            )

        if not np.all(np.isfinite(vector)):
            raise ValueError("Embedding contains non-finite values.")

        norm = np.linalg.norm(vector)

        if norm == 0:
            raise ValueError("Embedding cannot be a zero vector.")

        return vector / norm

    def _decode_row(self, row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "content": row["content"],
            "metadata": json.loads(row["metadata"]),
            "status": row["status"],
            "created_at": row["created_at"],
            "superseded_by": row["superseded_by"],
        }

    def add_memory(
        self,
        content: str,
        metadata: dict[str, Any] | None = None,
        supersedes_id: str | None = None,
    ) -> dict[str, Any]:
        """Add a memory, deduplicate it, or explicitly supersede another."""

        if not content or not content.strip():
            raise ValueError("Memory content cannot be empty.")

        content = content.strip()
        metadata = metadata or {}

        if not isinstance(metadata, dict):
            raise ValueError("Metadata must be a dictionary.")

        metadata_json = json.dumps(metadata, ensure_ascii=False)
        vector = self._embed(content)

        with self._connect() as connection:
            if supersedes_id:
                previous = connection.execute(
                    """
                    SELECT id FROM memories
                    WHERE id = ? AND status = 'active'
                    """,
                    (supersedes_id,),
                ).fetchone()

                if previous is None:
                    raise ValueError(
                        "The memory to supersede does not exist or is not active."
                    )
            else:
                existing = connection.execute(
                    """
                    SELECT id, content, embedding
                    FROM memories
                    WHERE status = 'active'
                    ORDER BY created_at ASC, id ASC
                    """
                ).fetchall()

                for row in existing:
                    old_vector = np.frombuffer(
                        row["embedding"],
                        dtype=np.float32,
                    )

                    if old_vector.shape != vector.shape:
                        raise ValueError(
                            "Stored memory embedding has incompatible dimensions."
                        )

                    similarity = float(np.dot(vector, old_vector))

                    if similarity >= self.dedup_threshold:
                        return {
                            "status": "duplicate",
                            "id": row["id"],
                            "duplicate_of": row["id"],
                            "similarity": similarity,
                            "message": (
                                "A sufficiently similar active memory "
                                "already exists."
                            ),
                        }

            memory_id = str(uuid.uuid4())
            created_at = datetime.now(timezone.utc).isoformat()

            connection.execute(
                """
                INSERT INTO memories (
                    id, content, embedding, metadata,
                    status, created_at, superseded_by
                )
                VALUES (?, ?, ?, ?, 'active', ?, NULL)
                """,
                (
                    memory_id,
                    content,
                    vector.tobytes(),
                    metadata_json,
                    created_at,
                ),
            )

            if supersedes_id:
                connection.execute(
                    """
                    UPDATE memories
                    SET status = 'superseded', superseded_by = ?
                    WHERE id = ?
                    """,
                    (memory_id, supersedes_id),
                )

        return {
            "status": "added",
            "id": memory_id,
            "superseded_id": supersedes_id,
        }

    def search(
        self,
        query: str,
        top_k: int = 5,
        include_superseded: bool = False,
    ) -> list[dict[str, Any]]:
        """Retrieve memories ranked by cosine similarity."""

        if not query or not query.strip():
            raise ValueError("Search query cannot be empty.")

        if top_k < 1:
            raise ValueError("top_k must be at least 1.")

        query_vector = self._embed(query)

        status_filter = (
            "" if include_superseded else "WHERE status = 'active'"
        )

        with self._connect() as connection:
            rows = connection.execute(
                f"""
                SELECT *
                FROM memories
                {status_filter}
                """
            ).fetchall()

        results = []

        for row in rows:
            vector = np.frombuffer(
                row["embedding"],
                dtype=np.float32,
            )

            if vector.shape != query_vector.shape:
                raise ValueError(
                    f"Memory {row['id']} has incompatible embedding dimensions."
                )

            similarity = float(np.dot(query_vector, vector))

            result = self._decode_row(row)
            result["similarity"] = similarity
            results.append(result)

        results.sort(
            key=lambda item: (
                -item["similarity"],
                item["created_at"],
                item["id"],
            )
        )

        return results[:top_k]

    def get_memory(self, memory_id: str) -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM memories WHERE id = ?",
                (memory_id,),
            ).fetchone()

        return self._decode_row(row) if row else None

    def list_memories(
        self,
        include_superseded: bool = False,
    ) -> list[dict[str, Any]]:
        status_filter = (
            "" if include_superseded else "WHERE status = 'active'"
        )

        with self._connect() as connection:
            rows = connection.execute(
                f"""
                SELECT *
                FROM memories
                {status_filter}
                ORDER BY created_at DESC, id ASC
                """
            ).fetchall()

        return [self._decode_row(row) for row in rows]

    def delete_memory(self, memory_id: str) -> bool:
        """Permanently delete one memory selected by the user."""

        with self._connect() as connection:
            cursor = connection.execute(
                "DELETE FROM memories WHERE id = ?",
                (memory_id,),
            )
            deleted = cursor.rowcount > 0

        return deleted

    def count(self, include_superseded: bool = False) -> int:
        status_filter = (
            "" if include_superseded else "WHERE status = 'active'"
        )

        with self._connect() as connection:
            row = connection.execute(
                f"SELECT COUNT(*) AS total FROM memories {status_filter}"
            ).fetchone()

        return int(row["total"])
