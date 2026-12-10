
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.retrieval.web_search import WebSearch


class FakeTavilyClient:
    def __init__(self):
        self.calls = []

    def search(self, query, max_results):
        self.calls.append({
            "query": query,
            "max_results": max_results,
        })

        return {
            "results": [
                {
                    "title": "Python Documentation",
                    "url": "https://example.com/python",
                    "content": "Python is a programming language.",
                    "score": 0.95,
                }
            ]
        }


def test_successful_search():
    fake_client = FakeTavilyClient()
    search = WebSearch(client=fake_client)

    result = search.search(
        "Python programming",
        max_results=3,
    )

    assert len(result["results"]) == 1
    assert result["results"][0]["title"] == "Python Documentation"
    assert fake_client.calls[0]["query"] == "Python programming"
    assert fake_client.calls[0]["max_results"] == 3

    print("[PASS] Successful web search")


def test_empty_query():
    search = WebSearch(client=FakeTavilyClient())

    try:
        search.search("   ")
    except ValueError:
        print("[PASS] Empty query validation")
    else:
        raise AssertionError("Empty query was accepted.")


def test_missing_api_key():
    search = WebSearch(api_key="")

    assert not search.available

    try:
        search.search("Python")
    except RuntimeError:
        print("[PASS] Missing API key handling")
    else:
        raise AssertionError("Missing API key was not handled.")


def test_invalid_result_limit():
    search = WebSearch(client=FakeTavilyClient())

    try:
        search.search("Python", max_results=0)
    except ValueError:
        print("[PASS] Invalid result limit validation")
    else:
        raise AssertionError("Invalid result limit was accepted.")


def main():
    print("\n========== VERITAS WEB SEARCH TEST ==========")

    test_successful_search()
    test_empty_query()
    test_missing_api_key()
    test_invalid_result_limit()

    print("\n========== ALL WEB SEARCH TESTS PASSED ==========")


if __name__ == "__main__":
    main()
