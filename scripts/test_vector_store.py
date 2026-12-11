import pytest
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.retrieval.vector_store import VectorStore

@pytest.mark.parametrize("backend", ["numpy"])
def test_backend(backend):
    print(f"\nTesting {backend.upper()} backend...")

    vectors = np.zeros((3, 768), dtype=np.float32)
    vectors[0, 0] = 1.0
    vectors[1, 1] = 1.0
    vectors[2, 2] = 1.0

    documents = [
        {"text": "Artificial intelligence"},
        {"text": "Python programming"},
        {"text": "Database systems"},
    ]

    query = vectors[0]

    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / (
            "index.faiss" if backend == "faiss" else "index.npz"
        )

        store = VectorStore(backend)
        store.add(
            vectors,
            metadatas=documents,
            ids=["doc1", "doc2", "doc3"],
        )

        assert len(store) == 3
        print("[PASS] Vector insertion")

        results = store.search(query, top_k=2)

        assert results[0]["id"] == "doc1"
        assert results[0]["score"] > 0.99
        print("[PASS] Similarity search and ranking")

        store.save(path)
        print("[PASS] Index persistence")

        restored = VectorStore(backend)
        restored.load(path)

        assert len(restored) == 3

        restored_results = restored.search(query, top_k=2)

        assert restored_results[0]["id"] == "doc1"
        assert restored_results[0]["metadata"]["text"] == (
            "Artificial intelligence"
        )
        print("[PASS] Index loading and metadata recovery")


def main():
    print("\n========== VERITAS VECTOR STORE TEST ==========")

    for backend in ["numpy", "faiss"]:
        test_backend(backend)

    print("\n========== ALL VECTOR TESTS PASSED ==========")


if __name__ == "__main__":
    main()
