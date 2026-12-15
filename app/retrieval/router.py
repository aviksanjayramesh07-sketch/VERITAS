
from typing import Any
from app.core.source_policy import sources

from app.core.config import settings
from app.core.planner import QueryPlan, query_planner
from app.memory.store import EpisodicMemory
from app.retrieval.document_retriever import DocumentRetriever
from app.retrieval.web_search import WebSearch


class RetrievalRouter:
    """
    Route planned queries to episodic memory,
    document retrieval, and live web search.
    """

    def __init__(
        self,
        memory=None,
        document_retriever=None,
        web_client=None,
        planner=None,
    ):
        self.memory = memory or EpisodicMemory()

        self.document_retriever = (
            document_retriever or DocumentRetriever()
        )

        self.planner = planner or query_planner

        self.web_client = (
            web_client if web_client is not None else WebSearch()
        )

        # Support both real WebSearch instances and injected test clients.
        if not getattr(self.web_client, "available", True):
            self.web_client = None

    @staticmethod
    def _normalize_evidence(
        item: dict[str, Any],
        source: str,
    ) -> dict[str, Any]:
        """Normalize different retrieval results into one format."""

        metadata = item.get("metadata") or {}

        if not isinstance(metadata, dict):
            metadata = {}

        content = (
            item.get("content")
            or item.get("text")
            or item.get("snippet")
            or metadata.get("text")
            or ""
        )

        score = item.get(
            "similarity",
            item.get("score"),
        )

        return {
            "source": source,
            "id": item.get("id"),
            "title": (
                item.get("title")
                or metadata.get("title")
                or metadata.get("file_name")
            ),
            "content": str(content),
            "url": (
                item.get("url")
                or metadata.get("url")
            ),
            "score": score,
            "metadata": metadata,
        }

    def _retrieve_memory(self, query: str):
        results = self.memory.search(
            query,
            top_k=settings.MEMORY_TOP_K,
        )

        return [
            self._normalize_evidence(item, "memory")
            for item in results
        ]

    def _retrieve_documents(self, query: str):
        results = self.document_retriever.search(
            query,
            top_k=settings.DOCUMENT_TOP_K,
        )

        return [
            self._normalize_evidence(item, "documents")
            for item in results
        ]

    def _retrieve_web(self, query: str):
        if self.web_client is None:
            return None

        response = self.web_client.search(
            query=query,
            max_results=settings.WEB_TOP_K,
        )

        results = response.get("results", [])

        return [
            self._normalize_evidence(item, "web")
            for item in results
        ]

    @staticmethod
    def _deduplicate(evidence):
        """Remove duplicate evidence within a subquery."""

        unique = []
        seen = set()

        for item in evidence:
            url = item.get("url")
            content = item.get("content", "")

            key = (
                url.strip().casefold()
                if url
                else content.strip().casefold()
            )

            if not key or key in seen:
                continue

            seen.add(key)
            unique.append(item)

        return unique

    def retrieve(self, plan: QueryPlan | dict) -> dict[str, Any]:
        """Execute retrieval for every planned subquery."""

        if isinstance(plan, dict):
            plan = QueryPlan.model_validate(plan)

        subquery_results = []
        errors = []

        for subquery in plan.subqueries:
            query = subquery.query
            evidence = []
            source_status = {}

            for source in sources(subquery.sources):
                try:
                    if source == "memory":
                        results = self._retrieve_memory(query)

                    elif source == "documents":
                        results = self._retrieve_documents(query)

                    elif source == "web":
                        results = self._retrieve_web(query)

                        if results is None:
                            source_status[source] = (
                                "unavailable: API key missing"
                            )
                            continue

                    else:
                        source_status[source] = "unsupported"
                        continue

                    evidence.extend(results)

                    source_status[source] = (
                        "success" if results else "empty"
                    )

                except Exception as error:
                    source_status[source] = "error"

                    errors.append({
                        "query": query,
                        "source": source,
                        "error": str(error),
                    })

            evidence = self._deduplicate(evidence)

            subquery_results.append({
                "query": query,
                "freshness_sensitive": subquery.freshness_sensitive,
                "rationale": subquery.rationale,
                "sources_requested": subquery.sources,
                "source_status": source_status,
                "evidence": evidence,
                "evidence_count": len(evidence),
            })

        total_evidence = sum(
            item["evidence_count"]
            for item in subquery_results
        )

        return {
            "original_query": plan.original_query,
            "intent": plan.intent,
            "subqueries": subquery_results,
            "total_evidence": total_evidence,
            "errors": errors,
        }

    def plan_and_retrieve(self, query: str) -> dict[str, Any]:
        """Plan a user query and retrieve supporting evidence."""

        plan = self.planner.plan_query(query)

        return self.retrieve(plan)


retrieval_router = RetrievalRouter
