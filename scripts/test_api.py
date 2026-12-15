
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient

from app.api import server


client = TestClient(server.app)

import pytest

@pytest.fixture(autouse=True)
def isolate_api_activity(tmp_path, monkeypatch):
    from app.core.config import settings
    from app.core import research_store
    monkeypatch.setattr(settings, 'DATA_DIR', tmp_path)
    monkeypatch.setattr(research_store, 'DB', tmp_path/'research.db')



def test_health_endpoint():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"
    assert response.json()["service"] == "VERITAS"

    print("[PASS] Health endpoint")


def test_successful_query():
    original = server.execute_query

    try:
        server.execute_query = lambda query: {
            "original_query": query,
            "decision": "answer",
            "total_evidence": 3,
            "subqueries": [],
        }

        response = client.post(
            "/query",
            json={"query": "Explain artificial intelligence"},
        )

        assert response.status_code == 200

        data = response.json()

        assert data["decision"] == "answer"
        assert data["query"] == "Explain artificial intelligence"
        assert data["result"]["total_evidence"] == 3

        print("[PASS] Successful query endpoint")

    finally:
        server.execute_query = original


def test_query_normalization():
    original = server.execute_query
    received = []

    try:
        def fake_execute(query):
            received.append(query)

            return {
                "decision": "answer",
                "total_evidence": 0,
            }

        server.execute_query = fake_execute

        response = client.post(
            "/query",
            json={"query": "  Explain Python  "},
        )

        assert response.status_code == 200
        assert received == ["Explain Python"]

        print("[PASS] Query normalization")

    finally:
        server.execute_query = original


def test_empty_query():
    response = client.post(
        "/query",
        json={"query": "   "},
    )

    assert response.status_code == 422

    print("[PASS] Empty query validation")


def test_missing_query():
    response = client.post(
        "/query",
        json={},
    )

    assert response.status_code == 422

    print("[PASS] Missing query validation")


def test_internal_error_handling():
    original = server.execute_query

    try:
        def failing_execute(query):
            raise RuntimeError("Internal test failure")

        server.execute_query = failing_execute

        response = client.post(
            "/query",
            json={"query": "Test failure handling"},
        )

        assert response.status_code == 500
        assert response.json()["detail"] == (
            "VERITAS processing failed. Check server logs."
        )

        print("[PASS] Internal error handling")

    finally:
        server.execute_query = original


def main():
    print("\n========== VERITAS API TEST ==========")

    test_health_endpoint()
    test_successful_query()
    test_query_normalization()
    test_empty_query()
    test_missing_query()
    test_internal_error_handling()

    print("\n========== ALL API TESTS PASSED ==========")


if __name__ == "__main__":
    main()
