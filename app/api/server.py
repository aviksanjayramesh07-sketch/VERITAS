
import logging
import time
from pathlib import Path
from uuid import uuid4
from typing import Any

from fastapi import FastAPI, HTTPException, UploadFile, File
from pydantic import BaseModel, Field, field_validator

from app.core.config import settings


logger = logging.getLogger("veritas.api")

app = FastAPI(
    title="VERITAS API",
    description=(
        "Agentic Retrieval-Augmented Generation over "
        "Live Data and Episodic Memory."
    ),
    version="1.0.0",
)

MAX_UPLOAD_SIZE = 10 * 1024 * 1024
SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt"}


# =========================
# REQUEST MODELS
# =========================

class QueryRequest(BaseModel):
    query: str = Field(min_length=1, max_length=10000)

    @field_validator("query")
    @classmethod
    def validate_query(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Query cannot be empty.")
        return value


class MemoryCreateRequest(BaseModel):
    content: str = Field(min_length=1, max_length=10000)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Memory content cannot be empty.")
        return value


class QueryResponse(BaseModel):
    query: str
    decision: str
    result: dict[str, Any]


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str


# =========================
# QUERY EXECUTION
# =========================

def execute_query(query: str) -> dict[str, Any]:
    from app.core.graph import run_veritas
    return run_veritas(query)


@app.get("/health", response_model=HealthResponse, tags=["System"])
def health_check():
    return HealthResponse(
        status="healthy",
        service="VERITAS",
        version="1.0.0",
    )


@app.post("/query", response_model=QueryResponse, tags=["Agent"])
def process_query(request: QueryRequest):
    start_time = time.perf_counter()

    try:
        result = execute_query(request.query)

        if not isinstance(result, dict):
            raise RuntimeError("Invalid result returned by VERITAS.")

        decision = result.get("decision")

        if not isinstance(decision, str):
            raise RuntimeError("VERITAS returned an invalid decision.")

        duration = time.perf_counter() - start_time

        try:
            from app.monitoring.activity import ActivityMonitor

            ActivityMonitor().record(
                query=request.query,
                status="success",
                decision=decision,
                duration_seconds=duration,
            )
        except Exception:
            logger.exception("Could not record successful query activity.")

        return QueryResponse(
            query=request.query,
            decision=decision,
            result=result,
        )

    except Exception as error:
        duration = time.perf_counter() - start_time

        try:
            from app.monitoring.activity import ActivityMonitor

            ActivityMonitor().record(
                query=request.query,
                status="failure",
                duration_seconds=duration,
                details={"error": str(error)},
            )
        except Exception:
            logger.exception("Could not record failed query activity.")

        logger.exception("VERITAS query processing failed.")

        raise HTTPException(
            status_code=500,
            detail="VERITAS processing failed. Check server logs.",
        ) from error


# =========================
# DOCUMENT MANAGEMENT
# =========================

@app.post("/documents/upload", tags=["Documents"])
async def upload_document(file: UploadFile = File(...)):
    filename = file.filename or "uploaded_document"
    extension = Path(filename).suffix.lower()

    if extension not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Only PDF, DOCX, and TXT files are supported.",
        )

    content = await file.read(MAX_UPLOAD_SIZE + 1)
    await file.close()

    if not content:
        raise HTTPException(
            status_code=400,
            detail="The uploaded file is empty.",
        )

    if len(content) > MAX_UPLOAD_SIZE:
        raise HTTPException(
            status_code=413,
            detail="File exceeds the 10 MB upload limit.",
        )

    upload_dir = settings.DATA_DIR / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)

    stored_path = upload_dir / f"{uuid4().hex}{extension}"
    stored_path.write_bytes(content)

    try:
        from app.retrieval.document_processor import DocumentProcessor

        processor = DocumentProcessor()
        result = processor.process_file(stored_path)

        return {
            "message": "Document uploaded and indexed successfully.",
            **result,
        }

    except ValueError as error:
        stored_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=str(error)) from error

    except Exception as error:
        stored_path.unlink(missing_ok=True)
        logger.exception("Document upload failed.")

        raise HTTPException(
            status_code=500,
            detail="Document processing failed. Check server logs.",
        ) from error


# =========================
# MEMORY MANAGEMENT
# =========================

@app.get("/memories", tags=["Memory"])
def list_memories():
    from app.memory.store import EpisodicMemory

    try:
        memory = EpisodicMemory()

        return {
            "memories": memory.list_memories(include_superseded=True),
            "active_count": memory.count(),
            "total_count": memory.count(include_superseded=True),
        }

    except Exception as error:
        logger.exception("Memory listing failed.")
        raise HTTPException(
            status_code=500,
            detail="Could not retrieve memories.",
        ) from error


@app.post("/memories", tags=["Memory"])
def create_memory(request: MemoryCreateRequest):
    from app.memory.store import EpisodicMemory

    try:
        memory = EpisodicMemory()

        return memory.add_memory(
            content=request.content,
            metadata=request.metadata,
        )

    except Exception as error:
        logger.exception("Memory creation failed.")
        raise HTTPException(
            status_code=500,
            detail="Memory creation failed. Check server logs.",
        ) from error


@app.delete("/memories/{memory_id}", tags=["Memory"])
def delete_memory(memory_id: str):
    from app.memory.store import EpisodicMemory

    try:
        memory = EpisodicMemory()
        deleted = memory.delete_memory(memory_id)

        if not deleted:
            raise HTTPException(
                status_code=404,
                detail="Memory not found.",
            )

        return {"status": "deleted", "id": memory_id}

    except HTTPException:
        raise

    except Exception as error:
        logger.exception("Memory deletion failed.")
        raise HTTPException(
            status_code=500,
            detail="Memory deletion failed.",
        ) from error


# =========================
# ACTIVITY MONITORING
# =========================

@app.get("/activity", tags=["Monitoring"])
def get_activity(limit: int = 50):
    from app.monitoring.activity import ActivityMonitor

    try:
        monitor = ActivityMonitor()

        return {
            "summary": monitor.summary(),
            "history": monitor.history(limit),
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error

    except Exception as error:
        logger.exception("Activity retrieval failed.")
        raise HTTPException(
            status_code=500,
            detail="Could not retrieve activity history.",
        ) from error
