
from pathlib import Path
from typing import Any

from app.core.embeddings import embedding_service
from app.core.config import settings
from app.retrieval.vector_store import VectorStore


class DocumentRetriever:
    """Connect Gemini embeddings to persistent vector retrieval."""

    def __init__(self, backend: str | None = None):
        self.vector_store = VectorStore(backend)
        self.backend = self.vector_store.backend

        self.index_path = (
            settings.FAISS_INDEX_PATH
            if self.backend == "faiss"
            else settings.DATA_DIR / "numpy_vectors.npz"
        )

        self._loaded_mtime = None
        self._dirty = False
        self._load_if_available()

    def _load_if_available(self) -> None:
        """Load or refresh the index when the saved file changes."""

        if not self.index_path.exists() or self._dirty:
            return

        current_mtime = self.index_path.stat().st_mtime_ns

        if current_mtime == self._loaded_mtime:
            return

        self.vector_store.load(self.index_path)
        self._loaded_mtime = current_mtime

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
            {
                key: value
                for key, value in document.items()
                if key != "text"
            } | {"text": text}
            for document, text in zip(documents, texts)
        ]

        ids = self.vector_store.add(
            vectors=vectors,
            metadatas=metadata,
        )

        self._dirty = True
        return ids

    def search(self, query: str, top_k: int | None = None):
        if not isinstance(query, str) or not query.strip():
            raise ValueError("Search query cannot be empty.")

        self._load_if_available()

        query_vector = embedding_service.embed_query(query)

        return self.vector_store.search(
            query_vector,
            top_k=(
                settings.DOCUMENT_TOP_K
                if top_k is None
                else top_k
            ),
        )

    def save(self, path: str | Path | None = None):
        target = Path(path) if path is not None else self.index_path
        self.vector_store.save(target)

        if target.resolve() == self.index_path.resolve():
            self._loaded_mtime = target.stat().st_mtime_ns
            self._dirty = False

    def load(self, path: str | Path | None = None):
        target = Path(path) if path is not None else self.index_path
        self.vector_store.load(target)

        if target.resolve() == self.index_path.resolve():
            self._loaded_mtime = target.stat().st_mtime_ns
            self._dirty = False

    def __len__(self):
        return len(self.vector_store)
