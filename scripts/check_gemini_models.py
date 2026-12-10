import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from google import genai
from app.core.config import settings

client = genai.Client(api_key=settings.GOOGLE_API_KEY)

print("Testing Gemini 2.5 Flash...")

try:
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents="Reply with exactly: VERITAS TEST SUCCESS"
    )

    print("\nSUCCESS!")
    print(response.text)

except Exception as error:
    print("\nFAILED!")
    print(type(error).__name__, error)