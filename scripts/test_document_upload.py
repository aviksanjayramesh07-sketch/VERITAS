
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient
from app.api.server import app

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    print("[PASS] API health")


def test_reject_unsupported_file():
    response = client.post(
        "/documents/upload",
        files={"file": ("test.exe", b"invalid", "application/octet-stream")},
    )
    assert response.status_code == 400
    print("[PASS] Unsupported file rejection")


def test_reject_empty_file():
    response = client.post(
        "/documents/upload",
        files={"file": ("empty.txt", b"", "text/plain")},
    )
    assert response.status_code == 400
    print("[PASS] Empty file rejection")


def test_reject_oversized_file():
    response = client.post(
        "/documents/upload",
        files={
            "file": (
                "large.txt",
                b"x" * (10 * 1024 * 1024 + 1),
                "text/plain",
            )
        },
    )
    assert response.status_code == 413
    print("[PASS] Oversized file rejection")


if __name__ == "__main__":
    print("\n========== DOCUMENT UPLOAD TEST ==========")

    test_health()
    test_reject_unsupported_file()
    test_reject_empty_file()
    test_reject_oversized_file()

    print("\n========== ALL UPLOAD TESTS PASSED ==========")
