
import numpy as np
from google import genai
from google.genai import types

from app.core.config import settings


class GeminiEmbeddingService:
    """Generate normalized embeddings using Google's Gemini API."""

    def __init__(self):
        if not settings.GOOGLE_API_KEY:
            raise RuntimeError("GOOGLE_API_KEY is missing.")

        self.client = genai.Client(
            api_key=settings.GOOGLE_API_KEY
        )

        self.model = settings.EMBEDDING_MODEL
        self.dimensions = settings.EMBEDDING_DIMENSIONS

    def _embed(
        self,
        texts: list[str],
        task_type: str,
    ) -> np.ndarray:

        if not texts:
            return np.empty(
                (0, self.dimensions),
                dtype=np.float32,
            )

        response = self.client.models.embed_content(
            model=self.model,
            contents=texts,
            config=types.EmbedContentConfig(
                task_type=task_type,
                output_dimensionality=self.dimensions,
            ),
        )

        embeddings = response.embeddings or []

        if len(embeddings) != len(texts):
            raise RuntimeError(
                "Embedding response count does not match input count."
            )

        vectors = np.asarray(
            [item.values for item in embeddings],
            dtype=np.float32,
        )

        if vectors.shape != (len(texts), self.dimensions):
            raise RuntimeError(
                f"Unexpected embedding shape: {vectors.shape}"
            )

        norms = np.linalg.norm(vectors, axis=1, keepdims=True)

        if np.any(norms == 0):
            raise RuntimeError("Received a zero-length embedding.")

        return vectors / norms

    def embed_query(self, query: str) -> np.ndarray:
        if not query or not query.strip():
            raise ValueError("Query cannot be empty.")

        return self._embed(
            [query.strip()],
            "RETRIEVAL_QUERY",
        )[0]

    def embed_documents(
        self,
        documents: list[str],
        batch_size: int = 16,
    ) -> np.ndarray:

        if batch_size < 1:
            raise ValueError("Batch size must be positive.")

        if any(not text or not text.strip() for text in documents):
            raise ValueError("Documents cannot contain empty text.")

        if not documents:
            return np.empty(
                (0, self.dimensions),
                dtype=np.float32,
            )

        batches = []

        for start in range(0, len(documents), batch_size):
            batch = documents[start:start + batch_size]

            vectors = self._embed(
                batch,
                "RETRIEVAL_DOCUMENT",
            )

            batches.append(vectors)

        return np.vstack(batches)


# Shared service instance
embedding_service = GeminiEmbeddingService()
