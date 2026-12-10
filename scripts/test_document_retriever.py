
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.retrieval.document_retriever import DocumentRetriever


def main():
    print("\n========== DOCUMENT RETRIEVAL TEST ==========")

    documents = [
        {
            "text": "Artificial intelligence enables machines to perform tasks that normally require human intelligence.",
            "source": "ai_notes.txt",
        },
        {
            "text": "Python is a programming language widely used for software development and data science.",
            "source": "python_notes.txt",
        },
        {
            "text": "Relational databases organize information into tables containing rows and columns.",
            "source": "database_notes.txt",
        },
    ]

    retriever = DocumentRetriever(backend="numpy")

    ids = retriever.add_documents(documents)

    assert len(ids) == 3
    print("[PASS] Document ingestion and embedding")

    results = retriever.search(
        "What is artificial intelligence?",
        top_k=3,
    )

    assert len(results) == 3
    assert results[0]["metadata"]["source"] == "ai_notes.txt"

    print("[PASS] Semantic document retrieval")
    print("\nRetrieved documents:")

    for result in results:
        print(
            f"Score: {result['score']:.4f} | "
            f"Source: {result['metadata']['source']}"
        )

    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "documents.npz"

        retriever.save(path)

        restored = DocumentRetriever(backend="numpy")
        restored.load(path)

        assert len(restored) == 3
        print("\n[PASS] Persistent retrieval index")

    print("\n========== ALL TESTS COMPLETED ==========")


if __name__ == "__main__":
    main()
