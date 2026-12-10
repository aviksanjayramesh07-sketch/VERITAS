
from pathlib import Path
from typing import Any

from app.core.embeddings import embedding_service
from app.core.config import settings
from app.retrieval.vector_store import VectorStore


class DocumentRetriever:
    """Connect Gemini embeddings to the vector retrieval backend."""

    def __init__(self, backend: str | None = None):
        self.vector_store = VectorStore(backend)

    def add_documents(
        self,
        documents: list[dict[str, Any]],
        batch_size: int = 16,
    ) -> list[str]:
        if not documents:
            return []

        texts = []

        for document in documents:
            text = document.get("text")

            if not isinstance(text, str) or not text.strip():
                raise ValueError("Every document needs non-empty text.")

            texts.append(text.strip())

        vectors = embedding_service.embed_documents(
            texts,
            batch_size=batch_size,
        )

        metadata = [
            {key: value for key, value in document.items() if key != "text"}
            | {"text": text}
            for document, text in zip(documents, texts)
        ]

        return self.vector_store.add(
            vectors=vectors,
            metadatas=metadata,
        )

    def search(self, query: str, top_k: int | None = None):
        query_vector = embedding_service.embed_query(query)

        return self.vector_store.search(
            query_vector,
            top_k=top_k or settings.DOCUMENT_TOP_K,
        )

    def save(self, path: str | Path | None = None):
        self.vector_store.save(path)

    def load(self, path: str | Path | None = None):
        self.vector_store.load(path)

    def __len__(self):
        return len(self.vector_store)
