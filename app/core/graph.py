
from typing import Any, TypedDict
import re

from langgraph.graph import END, START, StateGraph

from app.core.retry import RetryController


def format_verified_claims(claims: list[str]) -> str:
    """Present verified claims without generating new factual content."""
    sentences = []
    for claim in claims:
        claim = re.sub(r"\s+", " ", claim).strip()
        if not claim:
            continue
        if claim[-1] not in ".!?":
            claim += "."
        sentences.append(claim)
    return (" " if len(sentences) <= 2 else "\n\n").join(sentences)


class VeritasState(TypedDict, total=False):
    """Shared state passed between VERITAS workflow nodes."""

    query: str
    normalized_query: str
    result: dict[str, Any]
    decision: str
    status: str
    error: str


class VeritasGraph:
    """
    LangGraph orchestration layer for VERITAS.

    Workflow:
    Query preparation
        -> Retrieval and verification
        -> Evidence-based answer synthesis
        -> Finalization
    """

    def __init__(self, retry_controller=None):
        self.retry_controller = (
            retry_controller
            if retry_controller is not None
            else RetryController()
        )

        self.graph = self._build_graph()

    def _prepare_query(self, state: VeritasState) -> VeritasState:
        """Validate and normalize the incoming user query."""

        query = state.get("query", "")

        if not isinstance(query, str) or not query.strip():
            raise ValueError("Query cannot be empty.")

        return {
            "normalized_query": query.strip(),
            "status": "query_prepared",
        }

    def _execute_agent(self, state: VeritasState) -> VeritasState:
        """Execute retrieval and evidence verification."""

        query = state["normalized_query"]
        result = self.retry_controller.run(query)

        return {
            "result": result,
            "decision": result["decision"],
            "status": "execution_completed",
        }

    def _synthesize_answer(self, state: VeritasState) -> VeritasState:
        """
        Synthesize answers using only claims from sufficient assessments.

        Partial answers explicitly identify unresolved aspects.
        """

        result = state["result"]
        verification = result.get("verification", {})
        decision = result.get("decision", "abstain")

        assessments = verification.get("assessments", [])

        supported_claims = []
        unresolved_aspects = []
        seen_claims = set()
        seen_gaps = set()

        for assessment in assessments:
            is_sufficient = assessment.get("sufficient", False)

            if is_sufficient:
                for claim in assessment.get("supported_claims", []):
                    if not isinstance(claim, str) or not claim.strip():
                        continue

                    cleaned_claim = claim.strip()
                    normalized = re.sub(r"\s+", " ", cleaned_claim).rstrip(".!?").casefold()

                    if normalized not in seen_claims:
                        supported_claims.append(cleaned_claim)
                        seen_claims.add(normalized)

            else:
                query = assessment.get("query", "Unspecified subquery")

                for aspect in assessment.get("unsupported_aspects", []):
                    if not isinstance(aspect, str) or not aspect.strip():
                        continue

                    cleaned_aspect = aspect.strip()
                    normalized = cleaned_aspect.casefold()

                    if normalized not in seen_gaps:
                        unresolved_aspects.append({
                            "query": query,
                            "aspect": cleaned_aspect,
                        })
                        seen_gaps.add(normalized)

        from app.core.relevance import founding_gaps
        gaps = founding_gaps(result.get("original_query", ""), supported_claims)
        if gaps and decision == "answer" and assessments:
            decision = "answer_with_gaps" if supported_claims else "abstain"
            result["decision"] = decision
            unresolved_aspects.extend({"query": result.get("original_query", ""), "aspect": gap} for gap in gaps)

        if decision == "answer" and supported_claims:
            answer = format_verified_claims(supported_claims)
            answer_status = "verified"

        elif decision == "answer_with_gaps" and supported_claims:
            answer = (
                "Partially verified answer:\n\n"
                + format_verified_claims(supported_claims)
            )
            answer_status = "partially_verified"

        else:
            answer = (
                "VERITAS could not establish an answer using "
                "sufficiently verified evidence."
            )
            answer_status = "insufficient_evidence"
            supported_claims = []

        result["answer"] = answer
        result["answer_status"] = answer_status
        result["verified_claims"] = supported_claims
        result["verified_claim_count"] = len(supported_claims)
        result["unresolved_aspects"] = unresolved_aspects

        return {
            "result": result,
            "status": "answer_synthesized",
        }

    def _finalize(self, state: VeritasState) -> VeritasState:
        """Mark the workflow as completed."""

        result = state["result"]

        return {
            "status": "completed",
            "decision": result["decision"],
        }

    def _build_graph(self):
        """Construct and compile the LangGraph workflow."""

        workflow = StateGraph(VeritasState)

        workflow.add_node("prepare_query", self._prepare_query)
        workflow.add_node("execute_agent", self._execute_agent)
        workflow.add_node("synthesize_answer", self._synthesize_answer)
        workflow.add_node("finalize", self._finalize)

        workflow.add_edge(START, "prepare_query")
        workflow.add_edge("prepare_query", "execute_agent")
        workflow.add_edge("execute_agent", "synthesize_answer")
        workflow.add_edge("synthesize_answer", "finalize")
        workflow.add_edge("finalize", END)

        return workflow.compile()

    def run(self, query: str) -> dict[str, Any]:
        """Run the complete VERITAS workflow."""

        if not isinstance(query, str) or not query.strip():
            raise ValueError("Query cannot be empty.")

        final_state = self.graph.invoke({
            "query": query,
        })

        return final_state["result"]


def build_veritas_graph(retry_controller=None):
    """Build a compiled VERITAS LangGraph instance."""

    return VeritasGraph(
        retry_controller=retry_controller
    )


def run_veritas(query: str) -> dict[str, Any]:
    """Convenience function for executing VERITAS."""

    global _default_graph

    if _default_graph is None:
        _default_graph = build_veritas_graph()

    return _default_graph.run(query)


_default_graph = None
