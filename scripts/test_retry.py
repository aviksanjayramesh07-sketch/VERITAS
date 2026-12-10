
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.planner import QueryPlan, QuerySubquery
from app.core.retry import RetryController


class FakePlanner:
    def __init__(self):
        self.calls = 0

    def plan_query(self, query):
        self.calls += 1

        return QueryPlan(
            original_query=query,
            intent="Test query",
            subqueries=[
                QuerySubquery(
                    query=f"Improved search query {self.calls}",
                    sources=["documents"],
                    freshness_sensitive=False,
                    rationale="Improve evidence retrieval.",
                )
            ],
        )


class FakeRouter:
    def __init__(self):
        self.calls = 0

    def retrieve(self, plan):
        self.calls += 1

        results = []

        for subquery in plan.subqueries:
            results.append({
                "query": subquery.query,
                "freshness_sensitive": subquery.freshness_sensitive,
                "rationale": subquery.rationale,
                "sources_requested": subquery.sources,
                "source_status": {"documents": "success"},
                "evidence": [{
                    "source": "documents",
                    "id": f"doc-{self.calls}",
                    "content": f"Evidence from attempt {self.calls}",
                    "url": f"https://example.com/{self.calls}",
                    "score": 0.9,
                }],
                "evidence_count": 1,
            })

        return {
            "original_query": plan.original_query,
            "intent": plan.intent,
            "subqueries": results,
            "total_evidence": len(results),
            "errors": [],
        }


class FakeVerifier:
    def __init__(self, decisions):
        self.decisions = list(decisions)
        self.calls = 0

    def verify(self, retrieval):
        decision = self.decisions.pop(0)
        self.calls += 1

        assessments = []

        for item in retrieval["subqueries"]:
            sufficient = decision == "answer"

            assessments.append({
                "query": item["query"],
                "sufficient": sufficient,
                "confidence": 0.95 if sufficient else 0.3,
                "supported_claims": (
                    ["Supported claim"] if sufficient else []
                ),
                "unsupported_aspects": (
                    [] if sufficient else ["More evidence is needed."]
                ),
                "supporting_evidence_ids": (
                    ["E1"] if sufficient else []
                ),
                "reasoning": "Controlled test.",
            })

        return {
            "decision": decision,
            "assessments": assessments,
            "sufficient_subqueries": sum(
                item["sufficient"] for item in assessments
            ),
            "total_subqueries": len(assessments),
        }


def test_success_after_retry():
    planner = FakePlanner()
    router = FakeRouter()
    verifier = FakeVerifier(["abstain", "answer"])

    controller = RetryController(
        router=router,
        verifier=verifier,
        planner=planner,
        max_retries=2,
    )

    result = controller.run("Explain artificial intelligence.")

    assert result["decision"] == "answer"
    assert result["retries_used"] == 1
    assert result["total_attempts"] == 2
    assert router.calls == 2

    print("[PASS] Successful answer after retry")

    # Verify evidence from both attempts is preserved.
    assert len(result["subqueries"]) == 1

    retry_evidence = result["subqueries"][0]["evidence"]

    assert len(retry_evidence) == 2

    assert any(
        "Evidence from attempt 1" in item["content"]
        for item in retry_evidence
    )

    assert any(
        "Evidence from attempt 2" in item["content"]
        for item in retry_evidence
    )

    print("[PASS] Evidence preservation across retries")


def test_retry_limit():
    planner = FakePlanner()
    router = FakeRouter()
    verifier = FakeVerifier([
        "abstain",
        "abstain",
        "abstain",
    ])

    controller = RetryController(
        router=router,
        verifier=verifier,
        planner=planner,
        max_retries=2,
    )

    result = controller.run("Explain artificial intelligence.")

    assert result["decision"] == "abstain"
    assert result["retries_used"] == 2
    assert result["total_attempts"] == 3
    assert router.calls == 3

    print("[PASS] Maximum retry limit and abstention")


def test_zero_retries():
    planner = FakePlanner()
    router = FakeRouter()
    verifier = FakeVerifier(["abstain"])

    controller = RetryController(
        router=router,
        verifier=verifier,
        planner=planner,
        max_retries=0,
    )

    result = controller.run("Explain artificial intelligence.")

    assert result["decision"] == "abstain"
    assert result["retries_used"] == 0
    assert result["total_attempts"] == 1
    assert router.calls == 1

    print("[PASS] Zero-retry configuration")


def test_invalid_retry_limit():
    for invalid_value in [-1, True]:
        try:
            RetryController(
                router=FakeRouter(),
                verifier=FakeVerifier([]),
                planner=FakePlanner(),
                max_retries=invalid_value,
            )
        except ValueError:
            pass
        else:
            raise AssertionError(
                f"Invalid retry limit {invalid_value} was accepted."
            )

    print("[PASS] Invalid retry limit validation")


def test_empty_query():
    controller = RetryController(
        router=FakeRouter(),
        verifier=FakeVerifier([]),
        planner=FakePlanner(),
        max_retries=2,
    )

    try:
        controller.run("   ")
    except ValueError:
        print("[PASS] Empty query validation")
    else:
        raise AssertionError("Empty query was accepted.")


def main():
    print("\n========== VERITAS RETRY TEST ==========")

    test_success_after_retry()
    test_retry_limit()
    test_zero_retries()
    test_invalid_retry_limit()
    test_empty_query()

    print("\n========== ALL RETRY TESTS PASSED ==========")


if __name__ == "__main__":
    main()
