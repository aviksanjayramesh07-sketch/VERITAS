
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np

from app.core.embeddings import embedding_service


def main():
    print("\n========== VERITAS EMBEDDING TEST ==========")

    # Test query embedding
    query = "What is artificial intelligence?"
    query_vector = embedding_service.embed_query(query)

    print("[PASS] Query embedding")
    print("Query shape:", query_vector.shape)

    # Test document embeddings
    documents = [
        "Artificial intelligence enables machines to perform tasks.",
        "Python is a popular programming language.",
    ]

    document_vectors = embedding_service.embed_documents(documents)

    print("[PASS] Document embeddings")
    print("Document matrix shape:", document_vectors.shape)

    # Test vector normalization
    query_norm = np.linalg.norm(query_vector)
    document_norms = np.linalg.norm(document_vectors, axis=1)

    assert np.isclose(query_norm, 1.0, atol=1e-5)
    assert np.allclose(document_norms, 1.0, atol=1e-5)

    print("[PASS] L2 normalization")

    # Test cosine similarity using normalized vectors
    similarities = document_vectors @ query_vector

    print("[PASS] Similarity calculation")
    print("Similarity scores:", similarities)

    print("\n========== ALL TESTS COMPLETED ==========")


if __name__ == "__main__":
    main()
