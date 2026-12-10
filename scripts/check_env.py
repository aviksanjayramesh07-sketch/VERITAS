
import sys
import importlib
import sqlite3

print("\n========== VERITAS ENVIRONMENT CHECK ==========")
print("Python:", sys.version)

modules = [
    "numpy",
    "faiss",
    "chromadb",
    "langgraph",
    "langchain",
    "openai",
    "fastapi",
    "streamlit",
    "apscheduler",
    "pydantic",
]

print("\n---------- COMPONENT TESTS ----------")

for module in modules:
    try:
        importlib.import_module(module)
        print(f"[PASS] {module}")
    except Exception as error:
        print(f"[FAIL] {module}: {error}")

try:
    connection = sqlite3.connect(":memory:")
    connection.execute("SELECT 1")
    connection.close()
    print("[PASS] sqlite3")
except Exception as error:
    print(f"[FAIL] sqlite3: {error}")

print("\n========== CHECK COMPLETE ==========")
