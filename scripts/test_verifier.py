
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.verifier import EvidenceVerifier


class FakeResponse:
    def __init__(self, data):
        self.text = json.dumps(data)


class FakeModels:
    def __init__(self, responses):
        self.responses = list(responses)

    def generate_content(self, **kwargs):
        if not self.responses:
            raise RuntimeError("No mock response available.")

        return FakeResponse(self.responses.pop(0))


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
            make_subquery("What is the latest AI breakthrough?", make_evidence()),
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

    print("\n========== ALL VERIFIER TESTS PASSED ==========")


if __name__ == "__main__":
    main()
