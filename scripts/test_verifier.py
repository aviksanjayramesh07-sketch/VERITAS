
import json
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.verifier import EvidenceVerifier


class FakeResponse:
    def __init__(self, data):
        self.text = json.dumps(data)


class FakeModels:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = 0

    def generate_content(self, **kwargs):
        self.calls += 1

        if not self.responses:
            raise RuntimeError("No mock response available.")

        response = self.responses.pop(0)

        if isinstance(response, Exception):
            raise response

        return FakeResponse(response)


class FakeClient:
    def __init__(self, responses):
        self.models = FakeModels(responses)


def assessment(sufficient=True, evidence_ids=None):
    return {
        "sufficient": sufficient,
        "confidence": 0.95 if sufficient else 0.30,
        "supported_claims": (
            ["The supplied evidence supports this claim."]
            if sufficient else []
        ),
        "unsupported_aspects": (
            [] if sufficient else ["Important information is missing."]
        ),
        "supporting_evidence_ids": evidence_ids or (
            ["E1"] if sufficient else []
        ),
        "reasoning": "Controlled test assessment.",
    }


def make_subquery(query, evidence):
    return {
        "query": query,
        "evidence": evidence,
    }


def make_evidence():
    return [{
        "source": "documents",
        "id": "doc-1",
        "content": "Artificial intelligence enables machines to perform tasks.",
        "url": None,
    }]


def test_verifier_retry_success():
    """A temporary 503 should retry and then succeed."""

    class TemporaryError(Exception):
        status_code = 503

    client = FakeClient([
        TemporaryError("Temporary unavailable"),
        assessment(),
    ])

    verifier = EvidenceVerifier(client=client, threshold=0.75)

    with patch("app.core.verifier.time.sleep"):
        result = verifier.verify({
            "subqueries": [
                make_subquery("What is AI?", make_evidence())
            ]
        })

    assert result["decision"] == "answer"
    assert client.models.calls == 2

    print("[PASS] Verifier retries temporary errors")


def test_verifier_permanent_error():
    """Permanent errors should not be retried."""

    class PermanentError(Exception):
        status_code = 401

    client = FakeClient([
        PermanentError("Unauthorized")
    ])

    verifier = EvidenceVerifier(client=client)

    try:
        verifier.verify({
            "subqueries": [
                make_subquery("What is AI?", make_evidence())
            ]
        })
    except PermanentError:
        pass
    else:
        raise AssertionError("Permanent error was not propagated.")

    assert client.models.calls == 1

    print("[PASS] Permanent errors are not retried")


def test_verifier_retry_exhaustion():
    """Verification should stop after three failed attempts."""

    class TemporaryError(Exception):
        status_code = 503

    client = FakeClient([
        TemporaryError("Service unavailable"),
        TemporaryError("Service unavailable"),
        TemporaryError("Service unavailable"),
    ])

    verifier = EvidenceVerifier(client=client)

    try:
        with patch("app.core.verifier.time.sleep"):
            verifier.verify({
                "subqueries": [
                    make_subquery("What is AI?", make_evidence())
                ]
            })
    except TemporaryError:
        pass
    else:
        raise AssertionError("Retry exhaustion was not propagated.")

    assert client.models.calls == 3

    print("[PASS] Verifier stops after three attempts")


def main():
    print("\n========== VERITAS VERIFIER TEST ==========")

    # Test sufficient evidence
    verifier = EvidenceVerifier(
        client=FakeClient([assessment()]),
        threshold=0.75,
    )

    result = verifier.verify({
        "subqueries": [
            make_subquery("What is AI?", make_evidence())
        ]
    })

    assert result["decision"] == "answer"
    assert result["sufficient_subqueries"] == 1
    assert result["assessments"][0]["supporting_evidence_ids"] == ["E1"]

    print("[PASS] Sufficient evidence verification")

    # Test partial evidence
    verifier = EvidenceVerifier(
        client=FakeClient([
            assessment(sufficient=True),
            assessment(sufficient=False),
        ]),
        threshold=0.75,
    )

    result = verifier.verify({
        "subqueries": [
            make_subquery("What is AI?", make_evidence()),
            make_subquery(
                "What is the latest AI breakthrough?",
                make_evidence(),
            ),
        ]
    })

    assert result["decision"] == "answer_with_gaps"
    assert result["sufficient_subqueries"] == 1
    assert result["total_subqueries"] == 2

    print("[PASS] Per-subquery evidence sufficiency")

    # Test complete evidence failure
    verifier = EvidenceVerifier(
        client=FakeClient([assessment(sufficient=False)]),
        threshold=0.75,
    )

    result = verifier.verify({
        "subqueries": [
            make_subquery("Unsupported question?", make_evidence())
        ]
    })

    assert result["decision"] == "abstain"

    print("[PASS] Insufficient evidence abstention")

    # Test empty evidence without calling Gemini
    verifier = EvidenceVerifier(
        client=FakeClient([]),
        threshold=0.75,
    )

    result = verifier.verify({
        "subqueries": [
            make_subquery("Question with no evidence?", [])
        ]
    })

    assert result["decision"] == "abstain"
    assert result["assessments"][0]["confidence"] == 0.0

    print("[PASS] Empty evidence handling")

    # Test invalid evidence reference
    verifier = EvidenceVerifier(
        client=FakeClient([
            assessment(evidence_ids=["UNKNOWN"])
        ]),
        threshold=0.75,
    )

    try:
        verifier.verify({
            "subqueries": [
                make_subquery("Test invalid citation?", make_evidence())
            ]
        })
    except ValueError:
        pass
    else:
        raise AssertionError("Invalid evidence ID was not rejected.")

    print("[PASS] Evidence reference validation")

    # Test threshold validation
    try:
        EvidenceVerifier(
            client=FakeClient([]),
            threshold=1.5,
        )
    except ValueError:
        pass
    else:
        raise AssertionError("Invalid threshold was not rejected.")

    print("[PASS] Verification threshold validation")

    # Test Gemini retry behaviour
    test_verifier_retry_success()
    test_verifier_permanent_error()
    test_verifier_retry_exhaustion()

    print("\n========== ALL VERIFIER TESTS PASSED ==========")


if __name__ == "__main__":
    main()
