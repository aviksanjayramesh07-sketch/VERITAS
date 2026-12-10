
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.planner import QueryPlan, QuerySubquery
from app.retrieval.router import RetrievalRouter


class FakeMemory:
    def search(self, query, top_k=5):
        return [
            {
                "id": "memory-1",
                "content": "The user previously studied artificial intelligence.",
                "similarity": 0.95,
                "metadata": {},
            }
        ]


class FakeDocuments:
    def search(self, query, top_k=5):
        return [
            {
                "id": "document-1",
                "text": "Artificial intelligence enables machines to perform tasks.",
                "score": 0.91,
                "metadata": {"source": "ai_notes.pdf"},
            }
        ]


class FakeWeb:
    def search(self, query, max_results=3):
        return {
            "results": [
                {
                    "title": "Latest AI Research",
                    "url": "https://example.com/ai",
                    "content": "Recent research explores artificial intelligence.",
                    "score": 0.89,
                }
            ]
        }


class FakePlanner:
    def plan_query(self, query):
        return QueryPlan(
            original_query=query,
            intent="Understand artificial intelligence",
            subqueries=[
                QuerySubquery(
                    query="Artificial intelligence research",
                    sources=["memory", "documents", "web"],
                    freshness_sensitive=True,
                    rationale="Retrieve personal context, documents, and current research.",
                )
            ],
        )


def main():
    print("\n========== VERITAS ROUTER TEST ==========")

    router = RetrievalRouter(
        memory=FakeMemory(),
        document_retriever=FakeDocuments(),
        web_client=FakeWeb(),
        planner=FakePlanner(),
    )

    # Test planning and retrieval
    result = router.plan_and_retrieve(
        "Tell me about artificial intelligence."
    )

    assert result["original_query"] == (
        "Tell me about artificial intelligence."
    )
    print("[PASS] Query planning and orchestration")

    # Test all three retrieval sources
    evidence = result["subqueries"][0]["evidence"]

    sources = {item["source"] for item in evidence}

    assert sources == {"memory", "documents", "web"}
    print("[PASS] Memory retrieval")

    assert any(item["source"] == "documents" for item in evidence)
    print("[PASS] Document retrieval")

    assert any(item["source"] == "web" for item in evidence)
    print("[PASS] Live web route using test double")

    # Test evidence aggregation
    assert result["total_evidence"] == 3
    assert result["subqueries"][0]["evidence_count"] == 3
    print("[PASS] Evidence aggregation")

    # Test source status
    statuses = result["subqueries"][0]["source_status"]

    assert statuses["memory"] == "success"
    assert statuses["documents"] == "success"
    assert statuses["web"] == "success"
    print("[PASS] Retrieval source status tracking")

    # Test empty source response
    class EmptyMemory:
        def search(self, query, top_k=5):
            return []

    empty_router = RetrievalRouter(
        memory=EmptyMemory(),
        document_retriever=FakeDocuments(),
        web_client=FakeWeb(),
        planner=FakePlanner(),
    )

    empty_result = empty_router.plan_and_retrieve("Test query")

    assert empty_result["subqueries"][0]["source_status"]["memory"] == "empty"
    print("[PASS] Empty source handling")

    print("\n========== ALL ROUTER TESTS PASSED ==========")


if __name__ == "__main__":
    main()
