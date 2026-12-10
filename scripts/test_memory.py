
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.memory.store import EpisodicMemory


class FakeEmbedder:
    """Deterministic test embeddings; no external API calls."""

    def __init__(self):
        self.dimension = 768

    def embed_query(self, text):
        vector = np.zeros(self.dimension, dtype=np.float32)
        text = text.lower()

        if "coffee" in text:
            vector[0] = 1.0
        elif "tea" in text:
            vector[1] = 1.0
        else:
            vector[2] = 1.0

        return vector


def main():
    print("\n========== VERITAS MEMORY TEST ==========")

    with tempfile.TemporaryDirectory() as folder:
        db_path = Path(folder) / "test_memory.db"

        memory = EpisodicMemory(
            db_path=db_path,
            embedder=FakeEmbedder(),
            dedup_threshold=0.90,
        )

        # Empty database handling
        assert memory.search("coffee") == []
        assert memory.count() == 0
        print("[PASS] Empty memory handling")

        # Memory insertion
        first = memory.add_memory(
            "The user prefers coffee.",
            metadata={"category": "preference"},
        )

        assert first["status"] == "added"
        first_id = first["id"]
        print("[PASS] Memory insertion")

        # Semantic retrieval
        results = memory.search("coffee preference")

        assert len(results) == 1
        assert results[0]["id"] == first_id
        assert results[0]["similarity"] > 0.99
        print("[PASS] Semantic memory retrieval")

        # Deduplication
        duplicate = memory.add_memory(
            "The user prefers coffee.",
            metadata={"category": "preference"},
        )

        assert duplicate["status"] == "duplicate"
        assert duplicate["duplicate_of"] == first_id
        assert memory.count() == 1
        print("[PASS] Semantic deduplication")

        # Explicit contradiction supersession
        updated = memory.add_memory(
            "The user now prefers tea.",
            metadata={"category": "preference"},
            supersedes_id=first_id,
        )

        assert updated["status"] == "added"
        new_id = updated["id"]

        old_memory = memory.get_memory(first_id)

        assert old_memory["status"] == "superseded"
        assert old_memory["superseded_by"] == new_id
        assert memory.count() == 1
        assert memory.count(include_superseded=True) == 2
        print("[PASS] Contradiction supersession and history")

        # Normal search excludes superseded memories
        results = memory.search("tea preference")

        assert len(results) == 1
        assert results[0]["id"] == new_id
        print("[PASS] Active-only memory retrieval")

        # Memory inspection
        all_memories = memory.list_memories(include_superseded=True)

        assert len(all_memories) == 2
        print("[PASS] Memory inspection")

        # User-controlled deletion
        assert memory.delete_memory(new_id) is True
        assert memory.delete_memory(new_id) is False
        print("[PASS] Memory deletion")

        # Database persistence
        restored = EpisodicMemory(
            db_path=db_path,
            embedder=FakeEmbedder(),
        )

        assert restored.count() == 0
        assert restored.count(include_superseded=True) == 1
        print("[PASS] SQLite persistence")

    print("\n========== ALL MEMORY TESTS PASSED ==========")


if __name__ == "__main__":
    main()
