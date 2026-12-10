
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.graph import VeritasGraph


class FakeRetryController:
    def __init__(self):
        self.calls = []

    def run(self, query):
        self.calls.append(query)

        return {
            "original_query": query,
            "decision": "answer",
            "verification": {
                "decision": "answer",
            },
            "subqueries": [],
            "total_evidence": 3,
            "retries_used": 0,
            "total_attempts": 1,
            "max_retries": 2,
            "history": [],
        }


def test_successful_graph_execution():
    controller = FakeRetryController()
    graph = VeritasGraph(retry_controller=controller)

    result = graph.run("What is artificial intelligence?")

    assert result["decision"] == "answer"
    assert result["total_evidence"] == 3
    assert controller.calls == [
        "What is artificial intelligence?"
    ]

    print("[PASS] LangGraph workflow execution")


def test_query_normalization():
    controller = FakeRetryController()
    graph = VeritasGraph(retry_controller=controller)

    graph.run("  Explain machine learning  ")

    assert controller.calls[0] == "Explain machine learning"

    print("[PASS] Query normalization")


def test_empty_query():
    graph = VeritasGraph(
        retry_controller=FakeRetryController()
    )

    try:
        graph.run("   ")
    except ValueError:
        print("[PASS] Empty query validation")
    else:
        raise AssertionError("Empty query was accepted.")


def test_multiple_queries():
    controller = FakeRetryController()
    graph = VeritasGraph(retry_controller=controller)

    first = graph.run("Explain Python")
    second = graph.run("Explain Java")

    assert first["decision"] == "answer"
    assert second["decision"] == "answer"
    assert len(controller.calls) == 2

    print("[PASS] Multiple workflow executions")


def main():
    print("\n========== VERITAS LANGGRAPH TEST ==========")

    test_successful_graph_execution()
    test_query_normalization()
    test_empty_query()
    test_multiple_queries()

    print("\n========== ALL LANGGRAPH TESTS PASSED ==========")


if __name__ == "__main__":
    main()
