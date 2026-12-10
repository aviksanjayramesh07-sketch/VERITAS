
from typing import Any

from app.core.config import settings
from app.core.planner import QueryPlan, query_planner
from app.core.verifier import EvidenceVerifier
from app.retrieval.router import RetrievalRouter


class RetryController:
    """Bounded retrieval, verification, and query reformulation."""

    def __init__(
        self,
        router=None,
        verifier=None,
        planner=None,
        max_retries=None,
    ):
        self.router = router or RetrievalRouter()
        self.verifier = verifier or EvidenceVerifier()
        self.planner = planner or query_planner

        self.max_retries = (
            settings.MAX_RETRIES
            if max_retries is None
            else max_retries
        )

        if (
            not isinstance(self.max_retries, int)
            or isinstance(self.max_retries, bool)
            or self.max_retries < 0
        ):
            raise ValueError(
                "max_retries must be a non-negative integer."
            )

    @staticmethod
    def _merge_evidence(existing, incoming):
        """Combine evidence without retaining exact duplicates."""

        merged = []
        seen = set()

        for item in existing + incoming:
            key = (
                item.get("source", ""),
                item.get("url") or "",
                item.get("content", "").strip().casefold(),
            )

            if key in seen:
                continue

            seen.add(key)
            merged.append(item)

        return merged

    @staticmethod
    def _merge_source_status(existing, incoming):
        """Preserve useful source status across attempts."""

        result = dict(existing or {})

        for source, status in (incoming or {}).items():
            previous = result.get(source)

            if status == "success" or previous is None:
                result[source] = status
            elif previous == "empty" and status != "empty":
                result[source] = status

        return result

    def _reformulate(self, original_query, assessment, attempt):
        """Create a focused replacement plan for a weak subquery."""

        missing = assessment.get("unsupported_aspects", [])

        reformulation_prompt = f"""
Original user question:
{original_query}

Subquery that needs better evidence:
{assessment["query"]}

Unsupported or missing aspects:
{missing}

Previous retrieval attempt:
{attempt}

Create a better, more focused retrieval plan for this subquery.

Improve the wording, identify missing concepts, and select appropriate
retrieval sources. Do not invent answers or assume unsupported facts.

Return a structured query plan using the normal VERITAS query planner.
"""

        return self.planner.plan_query(reformulation_prompt)

    def run(self, query: str) -> dict[str, Any]:
        """Run bounded retrieval and verification."""

        if not isinstance(query, str) or not query.strip():
            raise ValueError("Query cannot be empty.")

        original_query = query.strip()

        initial_plan = self.planner.plan_query(original_query)
        initial_retrieval = self.router.retrieve(initial_plan)

        working_subqueries = [
            dict(item) for item in initial_retrieval["subqueries"]
        ]

        intent = initial_retrieval["intent"]
        history = []

        verification = self.verifier.verify({
            "original_query": original_query,
            "intent": intent,
            "subqueries": working_subqueries,
        })

        history.append({
            "attempt": 0,
            "query": original_query,
            "decision": verification["decision"],
            "evidence_count": sum(
                item.get("evidence_count", 0)
                for item in working_subqueries
            ),
        })

        retries_used = 0

        while (
            verification["decision"] != "answer"
            and retries_used < self.max_retries
        ):
            failed_assessments = [
                item
                for item in verification["assessments"]
                if not item["sufficient"]
            ]

            if not failed_assessments:
                break

            retries_used += 1

            failed_queries = {
                assessment["query"]
                for assessment in failed_assessments
            }

            updated_subqueries = [
                dict(item)
                for item in working_subqueries
                if item["query"] not in failed_queries
            ]

            reformulated_queries = []
            replacement_origins = {}

            seen_queries = {
                item["query"].strip().casefold()
                for item in updated_subqueries
            }

            for assessment in failed_assessments:
                replacement_plan = self._reformulate(
                    original_query,
                    assessment,
                    retries_used,
                )

                for replacement in replacement_plan.subqueries:
                    normalized = replacement.query.strip().casefold()

                    if not normalized or normalized in seen_queries:
                        continue

                    seen_queries.add(normalized)
                    reformulated_queries.append(replacement)

                    replacement_origins[normalized] = assessment["query"]

            if not reformulated_queries:
                retries_used -= 1
                break

            retry_plan = QueryPlan(
                original_query=original_query,
                intent=intent,
                subqueries=reformulated_queries,
            )

            retry_retrieval = self.router.retrieve(retry_plan)

            for new_item in retry_retrieval["subqueries"]:
                normalized = new_item["query"].strip().casefold()

                original_failed_query = replacement_origins.get(normalized)

                old_item = next(
                    (
                        item
                        for item in working_subqueries
                        if item["query"] == original_failed_query
                    ),
                    None,
                )

                old_evidence = (
                    old_item.get("evidence", [])
                    if old_item else []
                )

                new_item["evidence"] = self._merge_evidence(
                    old_evidence,
                    new_item.get("evidence", []),
                )

                new_item["evidence_count"] = len(new_item["evidence"])

                new_item["source_status"] = self._merge_source_status(
                    old_item.get("source_status", {})
                    if old_item else {},
                    new_item.get("source_status", {}),
                )

                updated_subqueries.append(new_item)

            working_subqueries = updated_subqueries

            verification = self.verifier.verify({
                "original_query": original_query,
                "intent": intent,
                "subqueries": working_subqueries,
            })

            history.append({
                "attempt": retries_used,
                "query": [
                    item.query for item in reformulated_queries
                ],
                "decision": verification["decision"],
                "evidence_count": sum(
                    item.get("evidence_count", 0)
                    for item in working_subqueries
                ),
            })

        return {
            "original_query": original_query,
            "intent": intent,
            "decision": verification["decision"],
            "verification": verification,
            "subqueries": working_subqueries,
            "total_evidence": sum(
                item.get("evidence_count", 0)
                for item in working_subqueries
            ),
            "retries_used": retries_used,
            "total_attempts": retries_used + 1,
            "max_retries": self.max_retries,
            "history": history,
        }


retry_controller = RetryController
