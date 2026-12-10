import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from google import genai
from google.genai import types

from app.core.config import settings
def main():
    if not settings.GOOGLE_API_KEY:
        raise RuntimeError("Google API key is missing.")

    client = genai.Client(api_key=settings.GOOGLE_API_KEY)

    print("\n========== VERITAS GEMINI TEST ==========")

    # Test text generation
    print("\nTesting Gemini LLM...")

    response = client.models.generate_content(
        model=settings.LLM_MODEL,
        contents="Reply with exactly: VERITAS connection successful."
    )

    print("[PASS] Gemini LLM")
    print("Response:", response.text)

    # Test embeddings
    print("\nTesting Gemini embeddings...")

    embedding_response = client.models.embed_content(
        model=settings.EMBEDDING_MODEL,
        contents="Veritas is a truth-grounded retrieval framework.",
        config=types.EmbedContentConfig(
            task_type="RETRIEVAL_DOCUMENT",
            output_dimensionality=settings.EMBEDDING_DIMENSIONS,
        ),
    )

    vector = embedding_response.embeddings[0].values

    print("[PASS] Gemini embeddings")
    print("Vector dimensions:", len(vector))

    print("\n========== ALL TESTS COMPLETED ==========")


if __name__ == "__main__":
    main()
