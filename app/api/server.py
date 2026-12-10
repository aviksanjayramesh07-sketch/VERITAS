
import logging
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, field_validator


logger = logging.getLogger("veritas.api")


app = FastAPI(
    title="VERITAS API",
    description=(
        "Agentic Retrieval-Augmented Generation over "
        "Live Data and Episodic Memory."
    ),
    version="1.0.0",
)


class QueryRequest(BaseModel):
    """Request model for user queries."""

    query: str = Field(
        min_length=1,
        max_length=10000,
        description="Question to process using VERITAS.",
    )

    @field_validator("query")
    @classmethod
    def validate_query(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("Query cannot be empty.")

        return value


class QueryResponse(BaseModel):
    """Structured response returned by VERITAS."""

    query: str
    decision: str
    result: dict[str, Any]


class HealthResponse(BaseModel):
    """API health status."""

    status: str
    service: str
    version: str


def execute_query(query: str) -> dict[str, Any]:
    """
    Execute a query using the VERITAS LangGraph workflow.

    Import lazily to avoid initializing AI services
    when the API module is first imported.
    """

    from app.core.graph import run_veritas

    return run_veritas(query)


@app.get(
    "/health",
    response_model=HealthResponse,
    tags=["System"],
)
def health_check():
    """Check whether the VERITAS API is running."""

    return HealthResponse(
        status="healthy",
        service="VERITAS",
        version="1.0.0",
    )


@app.post(
    "/query",
    response_model=QueryResponse,
    tags=["Agent"],
)
def process_query(request: QueryRequest):
    """Process a question through the complete VERITAS pipeline."""

    try:
        result = execute_query(request.query)

        if not isinstance(result, dict):
            raise RuntimeError("Invalid result returned by VERITAS.")

        decision = result.get("decision")

        if not isinstance(decision, str):
            raise RuntimeError("VERITAS returned an invalid decision.")

        return QueryResponse(
            query=request.query,
            decision=decision,
            result=result,
        )

    except Exception as error:
        logger.exception("VERITAS query processing failed.")

        raise HTTPException(
            status_code=500,
            detail="VERITAS processing failed. Check server logs.",
        ) from error
