
from pathlib import Path
import re
from app.core.source_policy import eligible
from app.core.document_catalog import retired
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

        store = self.vector_store
        limit = settings.DOCUMENT_TOP_K if top_k is None else top_k
        inactive = retired()
        allowed = lambda m: eligible(m) and m.get("document_id") not in inactive
        candidates = [{"id": i, "metadata": m} for i,m in zip(store.ids,store.metadatas) if allowed(m)]
        if not candidates:
            return []
        stop = {"the", "a", "an", "is", "are", "of", "for", "to", "in", "and", "what", "which", "who", "when", "how", "on", "with", "it", "its", "was", "were", "be", "as", "by", "from", "according", "exclusively", "uploaded", "document", "pdf"}
        words = set(re.findall(r"\w+", query.casefold())) - stop
        lexical = sorted(candidates, key=lambda x: len(words & set(re.findall(r"\w+", x["metadata"].get("text", "").casefold()))), reverse=True)
        lexical = [x for x in lexical if words & set(re.findall(r"\w+", x["metadata"].get("text", "").casefold()))]
        try:
            semantic = [x for x in store.search(embedding_service.embed_query(query), top_k=len(store)) if allowed(x["metadata"])]
        except Exception:
            semantic = []
        scores, rows = {}, {}
        for ranking in (semantic, lexical):
            for rank, row in enumerate(ranking):
                ident = row["id"]
                rows[ident] = row
                scores[ident] = scores.get(ident, 0) + 1/(60+rank+1)
        return [dict(rows[i], score=scores[i]) for i in sorted(scores, key=scores.get, reverse=True)[:limit]]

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
