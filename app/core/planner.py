
import json
import time
from typing import Literal

from pydantic import BaseModel, Field
from google import genai
from google.genai import types

from app.core.config import settings


class QuerySubquery(BaseModel):
    """An atomic query produced by the planner."""

    query: str = Field(description="A focused, independently searchable query.")

    sources: list[Literal["memory", "documents", "web"]] = Field(
        description="Sources suitable for retrieving evidence for this query."
    )

    freshness_sensitive: bool = Field(
        default=False,
        description="Whether this query requires current or recent information."
    )

    rationale: str = Field(
        description="Brief explanation of why this query is needed."
    )


class QueryPlan(BaseModel):
    """Structured query plan for Veritas."""

    original_query: str
    intent: str
    subqueries: list[QuerySubquery] = Field(min_length=1, max_length=5)


class QueryPlanner:
    """Use Gemini to decompose user questions into retrieval queries."""

    MAX_ATTEMPTS = 3
    RETRY_DELAYS = (1, 2)
    TRANSIENT_STATUS_CODES = {429, 500, 502, 503, 504}

    def __init__(self):
        if not settings.GOOGLE_API_KEY:
            raise RuntimeError("GOOGLE_API_KEY is missing.")

        self.client = genai.Client(api_key=settings.GOOGLE_API_KEY)
        self.model = settings.LLM_MODEL

    def _generate_with_retry(self, prompt: str):
        """Retry Gemini requests when temporary service errors occur."""

        for attempt in range(self.MAX_ATTEMPTS):
            try:
                return self.client.models.generate_content(
                    model=self.model,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=QueryPlan,
                        temperature=0.1,
                    ),
                )

            except Exception as error:
                status_code = getattr(error, "status_code", None)

                if (
                    status_code not in self.TRANSIENT_STATUS_CODES
                    or attempt == self.MAX_ATTEMPTS - 1
                ):
                    raise

                delay = self.RETRY_DELAYS[attempt]
                print(
                    f"Gemini temporarily unavailable "
                    f"(HTTP {status_code}). "
                    f"Retrying in {delay} second(s)..."
                )
                time.sleep(delay)

    def plan_query(self, query: str) -> QueryPlan:
        if not query or not query.strip():
            raise ValueError("Query cannot be empty.")

        query = query.strip()

        prompt = f"""
You are the query planning component of VERITAS,
a truth-grounded agentic retrieval framework.

Analyze the user's question and create a structured retrieval plan.

RULES:
1. Preserve the user's actual intent.
2. Break complex questions into focused atomic subqueries.
3. A simple question should normally produce one subquery.
4. Never create more than five subqueries.
5. Select appropriate retrieval sources:
   - memory: relevant information from previous interactions.
   - documents: information from the user's indexed documents.
   - web: external or current information.
6. Use web for recent, changing, or externally verifiable information.
7. Use memory when previous user context could help answer the question.
8. Use documents when the question concerns indexed reference material.
9. Do not invent facts or answers.
10. Mark freshness_sensitive when current information is important.

USER QUESTION:
{query}
"""

        response = self._generate_with_retry(prompt)

        if not response.text:
            raise RuntimeError("Gemini returned an empty query plan.")

        try:
            plan = QueryPlan.model_validate_json(response.text)
        except Exception as error:
            raise RuntimeError(
                f"Could not parse Gemini query plan: {error}"
            ) from error

        # Preserve the exact original question.
        plan.original_query = query

        # Remove duplicate subqueries while preserving their order.
        unique_queries = []
        seen = set()

        for subquery in plan.subqueries:
            normalized = subquery.query.strip().casefold()

            if normalized and normalized not in seen:
                subquery.query = subquery.query.strip()
                unique_queries.append(subquery)
                seen.add(normalized)

        if not unique_queries:
            raise RuntimeError("Planner produced no usable subqueries.")

        plan.subqueries = unique_queries[:5]

        return plan


query_planner = QueryPlanner()
