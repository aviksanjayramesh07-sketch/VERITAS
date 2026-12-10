
import json
import uuid
from pathlib import Path
from typing import Any

import numpy as np

from app.core.config import settings


class VectorStore:
    """Unified persistent vector store using NumPy or FAISS."""

    def __init__(self, backend: str | None = None):
        self.backend = backend or settings.VECTOR_BACKEND

        if self.backend not in {"numpy", "faiss"}:
            raise ValueError(f"Unsupported vector backend: {self.backend}")

        self.dimension = settings.EMBEDDING_DIMENSIONS
        self.vectors = np.empty((0, self.dimension), dtype=np.float32)
        self.ids: list[str] = []
        self.metadatas: list[dict[str, Any]] = []
        self.index = None

        if self.backend == "faiss":
            try:
                import faiss
            except ImportError as error:
                raise RuntimeError(
                    "FAISS is unavailable. Select VECTOR_BACKEND=numpy "
                    "or install faiss-cpu."
                ) from error

            self.index = faiss.IndexFlatIP(self.dimension)

    def _normalize(self, vectors: np.ndarray) -> np.ndarray:
        vectors = np.asarray(vectors, dtype=np.float32)

        if vectors.ndim == 1:
            vectors = vectors.reshape(1, -1)

        if vectors.ndim != 2 or vectors.shape[1] != self.dimension:
            raise ValueError(
                f"Expected vectors with shape (n, {self.dimension}); "
                f"received {vectors.shape}."
            )

        if not np.all(np.isfinite(vectors)):
            raise ValueError("Vectors contain non-finite values.")

        norms = np.linalg.norm(vectors, axis=1, keepdims=True)

        if np.any(norms == 0):
            raise ValueError("Zero-length vectors cannot be indexed.")

        return np.ascontiguousarray(vectors / norms, dtype=np.float32)

    def add(
        self,
        vectors: np.ndarray,
        metadatas: list[dict[str, Any]] | None = None,
        ids: list[str] | None = None,
    ) -> list[str]:
        vectors = self._normalize(vectors)
        count = len(vectors)

        if metadatas is None:
            metadatas = [{} for _ in range(count)]

        if len(metadatas) != count:
            raise ValueError("Metadata count must match vector count.")

        if ids is None:
            ids = [str(uuid.uuid4()) for _ in range(count)]

        if len(ids) != count:
            raise ValueError("ID count must match vector count.")

        if len(set(ids)) != len(ids):
            raise ValueError("Duplicate IDs in the submitted batch.")

        if set(ids).intersection(self.ids):
            raise ValueError("An ID already exists in this vector store.")

        if self.backend == "numpy":
            self.vectors = np.vstack((self.vectors, vectors))
        else:
            self.index.add(vectors)

        self.ids.extend(ids)
        self.metadatas.extend(metadatas)

        return ids

    def search(
        self,
        query_vector: np.ndarray,
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        if top_k < 1:
            raise ValueError("top_k must be at least 1.")

        if not self.ids:
            return []

        query = self._normalize(query_vector)

        if len(query) != 1:
            raise ValueError("Search accepts exactly one query vector.")

        limit = min(top_k, len(self.ids))

        if self.backend == "numpy":
            scores = (self.vectors @ query[0]).flatten()
            positions = np.argsort(scores)[::-1][:limit]
            selected_scores = scores[positions]
        else:
            scores, positions = self.index.search(query, limit)
            positions = positions[0]
            selected_scores = scores[0]

        results = []

        for position, score in zip(positions, selected_scores):
            if position < 0:
                continue

            results.append({
                "id": self.ids[int(position)],
                "score": float(score),
                "metadata": self.metadatas[int(position)],
            })

        return results

    def save(self, path: str | Path | None = None) -> None:
        if path is None:
            path = (
                settings.FAISS_INDEX_PATH
                if self.backend == "faiss"
                else settings.DATA_DIR / "numpy_vectors.npz"
            )

        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)

        if self.backend == "numpy":
            np.savez_compressed(
                path,
                vectors=self.vectors,
                ids=np.asarray(self.ids, dtype=str),
                metadatas=np.asarray(
                    [json.dumps(item) for item in self.metadatas],
                    dtype=str,
                ),
            )
        else:
            import faiss

            faiss.write_index(self.index, str(path))

            metadata_path = path.with_suffix(".json")
            metadata_path.write_text(
                json.dumps({
                    "dimension": self.dimension,
                    "ids": self.ids,
                    "metadatas": self.metadatas,
                }, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

    def load(self, path: str | Path | None = None) -> None:
        if path is None:
            path = (
                settings.FAISS_INDEX_PATH
                if self.backend == "faiss"
                else settings.DATA_DIR / "numpy_vectors.npz"
            )

        path = Path(path)

        if self.backend == "numpy":
            with np.load(path, allow_pickle=False) as data:
                vectors = data["vectors"]
                ids = data["ids"].tolist()
                metadatas = [
                    json.loads(item)
                    for item in data["metadatas"].tolist()
                ]

            if vectors.shape != (len(ids), self.dimension):
                raise ValueError("Saved NumPy index has invalid dimensions.")

            if len(metadatas) != len(ids):
                raise ValueError("Saved metadata count does not match IDs.")

            self.vectors = self._normalize(vectors) if len(vectors) else vectors
            self.ids = ids
            self.metadatas = metadatas

        else:
            import faiss

            metadata_path = path.with_suffix(".json")
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))

            if metadata["dimension"] != self.dimension:
                raise ValueError("Saved FAISS index has incompatible dimensions.")

            index = faiss.read_index(str(path))

            if index.d != self.dimension or index.ntotal != len(metadata["ids"]):
                raise ValueError("FAISS index and metadata do not match.")

            if len(metadata["ids"]) != len(metadata["metadatas"]):
                raise ValueError("Saved metadata count does not match IDs.")

            self.index = index
            self.ids = metadata["ids"]
            self.metadatas = metadata["metadatas"]

    def __len__(self) -> int:
        return len(self.ids)
