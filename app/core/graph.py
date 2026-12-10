
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from app.core.retry import RetryController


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

    The existing RetryController handles planning, retrieval,
    evidence verification, and bounded query reformulation.
    LangGraph coordinates the execution workflow.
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
        """Execute the existing retrieval and verification pipeline."""

        query = state["normalized_query"]

        result = self.retry_controller.run(query)

        return {
            "result": result,
            "decision": result["decision"],
            "status": "execution_completed",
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
        workflow.add_node("finalize", self._finalize)

        workflow.add_edge(START, "prepare_query")
        workflow.add_edge("prepare_query", "execute_agent")
        workflow.add_edge("execute_agent", "finalize")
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
