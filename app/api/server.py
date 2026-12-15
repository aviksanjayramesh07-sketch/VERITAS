
import logging
import time
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import uuid4
from typing import Any, Literal
from app.core.source_policy import restrict

from fastapi import FastAPI, HTTPException, UploadFile, File
from pydantic import BaseModel, Field, field_validator

from app.core.config import settings
from app.core import research_store as research


logger = logging.getLogger("veritas.api")

MAX_UPLOAD_SIZE = 10 * 1024 * 1024
SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt"}


# =========================
# APPLICATION LIFECYCLE
# =========================

@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        from app.monitoring.monitor_service import start_monitoring

        start_monitoring()
        logger.info("VERITAS proactive monitoring initialized.")

    except Exception:
        logger.exception(
            "Proactive monitoring could not be initialized."
        )

    yield

    try:
        from app.monitoring.scheduler import shutdown_scheduler

        shutdown_scheduler()
        logger.info("VERITAS monitoring scheduler stopped.")

    except Exception:
        logger.exception("Scheduler shutdown failed.")


app = FastAPI(
    title="VERITAS API",
    description=(
        "Agentic Retrieval-Augmented Generation over "
        "Live Data and Episodic Memory with Proactive Change Monitoring."
    ),
    version="4.0.0",
    lifespan=lifespan,
)


# =========================
# REQUEST MODELS
# =========================

class QueryRequest(BaseModel):
    query: str = Field(min_length=1, max_length=10000)
    reuse_recent: bool = False
    source_mode: Literal["auto", "documents", "web", "memory"] = "auto"
    document_ids: list[str] = Field(default_factory=list, max_length=100)

    @field_validator("query")
    @classmethod
    def validate_query(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Query cannot be empty.")
        return value


class MemoryCreateRequest(BaseModel):
    supersedes_id: str | None = None
    content: str = Field(min_length=1, max_length=10000)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Memory content cannot be empty.")
        return value


class MonitorSourceRequest(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    url: str = Field(min_length=1, max_length=2000)
    baseline_content: str = Field(default="", max_length=50000)
    check_interval_minutes: int = Field(default=60, ge=5, le=10080)

    @field_validator("title", "url")
    @classmethod
    def validate_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Field cannot be empty.")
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
        version="4.0.0",
    )


@app.get("/monitoring/status", tags=["Proactive Monitoring"])
def monitoring_status():
    from app.monitoring.scheduler import get_scheduler, list_jobs
    scheduler = get_scheduler()
    return {"running": scheduler.running, "jobs": list_jobs() if get_scheduler().running else []}


@app.post("/query", response_model=QueryResponse, tags=["Agent"])
def process_query(request: QueryRequest):
    start_time = time.perf_counter()

    try:
        cached = None
        started_revision = None
        try:
            started_revision = research.revision()
            if request.reuse_recent and request.source_mode == "auto" and not request.document_ids:
                cached = research.lookup(request.query)
        except Exception:
            logger.exception("Research index unavailable")
        if cached:
            ident, result = cached
            research.event("cache_hits")
        else:
            with restrict(request.source_mode, request.document_ids):
                result = execute_query(request.query)
            ident = None
            if isinstance(result, dict) and started_revision is not None and result.get("answer"):
                try:
                    ident = research.record(request.query, dict(result, _source_mode=request.source_mode, _document_ids=request.document_ids), started_revision)
                except Exception:
                    logger.exception("Could not index research")
        if isinstance(result, dict) and ident:
            result = dict(result, research_id=ident, cached=bool(cached))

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
                details={"answer_status":result.get("answer_status"),"evidence_count":result.get("total_evidence")},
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
            status_code=429 if getattr(error, "status_code", None) == 429 else 500,
            detail="Groq quota reached. Wait before retrying." if getattr(error, "status_code", None) == 429 else "VERITAS processing failed. Check server logs.",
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
        result = processor.process_file(stored_path, original_name=Path(filename).name)

        if result.get("status") == "duplicate":
            stored_path.unlink(missing_ok=True)
        else:
            research.invalidate()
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

        result = memory.add_memory(
            content=request.content,
            metadata=request.metadata,
            supersedes_id=request.supersedes_id,
        )
        research.invalidate()
        return result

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

        research.invalidate()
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


# =========================
# PROACTIVE CHANGE MONITORING
# =========================

@app.post("/monitoring/sources", tags=["Proactive Monitoring"])
def add_monitored_source(request: MonitorSourceRequest):
    from app.monitoring.change_store import create_source

    try:
        baseline = request.baseline_content.strip()
        if not baseline:
            from urllib.parse import urlparse
            from app.monitoring.change_detector import fetch_page
            parsed = urlparse(request.url)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                raise ValueError("A valid HTTP or HTTPS URL is required.")
            try:
                baseline = fetch_page(request.url)
            except Exception as error:
                raise ValueError("Automatic baseline capture failed. Check the URL or supply baseline text manually.") from error
        source_id = create_source(
            title=request.title,
            url=request.url,
            baseline_content=baseline,
            check_interval_minutes=request.check_interval_minutes,
        )

        return {
            "status": "created",
            "source_id": source_id,
            "title": request.title,
            "check_interval_minutes": request.check_interval_minutes,
        }

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error

    except Exception as error:
        logger.exception("Could not create monitored source.")
        raise HTTPException(
            status_code=500,
            detail="Could not create monitored source.",
        ) from error


@app.get("/monitoring/sources", tags=["Proactive Monitoring"])
def get_monitored_sources():
    from app.monitoring.change_store import list_sources

    try:
        return {"sources": list_sources()}

    except Exception as error:
        logger.exception("Could not list monitored sources.")
        raise HTTPException(
            status_code=500,
            detail="Could not retrieve monitored sources.",
        ) from error


@app.delete(
    "/monitoring/sources/{source_id}",
    tags=["Proactive Monitoring"],
)
def remove_monitored_source(source_id: int):
    from app.monitoring.change_store import (
        get_source,
        delete_source,
    )

    try:
        if not get_source(source_id):
            raise HTTPException(
                status_code=404,
                detail="Monitored source not found.",
            )

        delete_source(source_id)

        return {
            "status": "deleted",
            "source_id": source_id,
        }

    except HTTPException:
        raise

    except Exception as error:
        logger.exception("Could not delete monitored source.")
        raise HTTPException(
            status_code=500,
            detail="Could not delete monitored source.",
        ) from error


@app.get("/monitoring/notifications", tags=["Proactive Monitoring"])
def get_change_notifications(
    unread_only: bool = False,
    limit: int = 50,
):
    from app.monitoring.change_store import list_notifications

    if not 1 <= limit <= 200:
        raise HTTPException(
            status_code=400,
            detail="Limit must be between 1 and 200.",
        )

    try:
        notifications = list_notifications(
            unread_only=unread_only,
            limit=limit,
        )

        return {
            "notifications": notifications,
            "count": len(notifications),
        }

    except Exception as error:
        logger.exception("Could not retrieve notifications.")
        raise HTTPException(
            status_code=500,
            detail="Could not retrieve notifications.",
        ) from error


@app.patch(
    "/monitoring/notifications/{notification_id}/read",
    tags=["Proactive Monitoring"],
)
def mark_change_notification_read(notification_id: int):
    from app.monitoring.change_store import (
        list_notifications,
        mark_notification_read,
    )

    try:
        existing = [
            item
            for item in list_notifications(limit=200)
            if item["id"] == notification_id
        ]

        if not existing:
            raise HTTPException(
                status_code=404,
                detail="Notification not found.",
            )

        mark_notification_read(notification_id)

        return {
            "status": "read",
            "notification_id": notification_id,
        }

    except HTTPException:
        raise

    except Exception as error:
        logger.exception("Could not update notification.")
        raise HTTPException(
            status_code=500,
            detail="Could not update notification.",
        ) from error


# =========================
# MANUAL MONITORING TRIGGER
# =========================

@app.post(
    "/monitoring/check-now",
    tags=["Proactive Monitoring"],
)
def check_monitored_sources_now():
    """
    Immediately check every active source and verify detected changes.
    """
    try:
        from app.monitoring.monitor_service import monitor_all_sources

        results = monitor_all_sources()

        verified_changes = sum(
            1
            for result in results
            if result.get("status") == "verified_change"
        )

        return {
            "status": "completed",
            "sources_checked": len(results),
            "verified_changes": verified_changes,
            "results": results,
        }

    except Exception as error:
        logger.exception("Manual monitoring run failed.")

        raise HTTPException(
            status_code=500,
            detail="Manual monitoring failed. Check server logs.",
        ) from error


@app.get("/research/stats")
def research_stats():
    return research.stats()

@app.get("/research/status/{ident}")
def research_status(ident: str):
    return research.status(ident)


@app.get('/research/answers')
def research_answers():
    return {'answers': research.recent_answers()}


@app.get('/research/answers/{ident}')
def research_answer_detail(ident: str):
    result = research.answer_detail(ident)
    if result is None:
        raise HTTPException(status_code=404, detail='Research answer not found')
    return result


@app.get("/documents", tags=["Documents"])
def document_inventory():
    from app.retrieval.document_retriever import DocumentRetriever
    from app.core.document_catalog import inventory
    return {"documents": inventory(DocumentRetriever().vector_store.metadatas)}

class DocumentRetirement(BaseModel):
    replacement: str | None = None

@app.post("/documents/{ident}/retire", tags=["Documents"])
def retire_document(ident: str, request: DocumentRetirement):
    from app.core.document_catalog import retire
    rows = {r['id']:r for r in document_inventory()['documents']}
    if ident not in rows or not rows[ident]['active']:
        raise HTTPException(404, 'Active document not found')
    replacement = request.replacement
    if replacement and (replacement == ident or replacement not in rows or not rows[replacement]['active']):
        raise HTTPException(400, 'Invalid replacement')
    retire(ident, replacement)
    research.invalidate()
    return {'status':'retired','replacement':replacement}


class DocumentName(BaseModel):
    name: str = Field(min_length=1,max_length=250)

@app.patch('/documents/{ident}')
def rename_document(ident: str, request: DocumentName):
    from app.core.document_catalog import rename
    if ident not in {d['id'] for d in document_inventory()['documents']}: raise HTTPException(404,'Document not found')
    try: rename(ident,request.name)
    except ValueError as exc: raise HTTPException(400,str(exc)) from exc
    return {'status':'renamed'}

class SourceState(BaseModel):
    is_active: bool

@app.patch('/monitoring/sources/{source_id}')
def set_source_state(source_id: int, request: SourceState):
    from app.monitoring.change_store import get_connection, initialize_database
    initialize_database()
    with get_connection() as c:
        cur=c.execute('UPDATE monitored_sources SET is_active=? WHERE id=?',(int(request.is_active),source_id))
        if not cur.rowcount: raise HTTPException(404,'Source not found')
    return {'status':'updated'}

@app.get('/health/local')
def local_health():
    import sqlite3
    from app.monitoring.scheduler import get_scheduler
    from app.core.config import settings
    result={'Backend':'Online','Scheduler':'Running' if get_scheduler().running else 'Stopped'}
    try:
        with sqlite3.connect(':memory:') as c: c.execute('SELECT 1').fetchone()
        result['SQLite engine']='Available (in-memory check)'
    except sqlite3.Error: result['SQLite engine']='Error'
    for name,key in [('Groq','GROQ_API_KEY'),('Gemini','GOOGLE_API_KEY'),('Tavily','TAVILY_API_KEY')]:
        result[name]='Configured; connectivity not checked' if getattr(settings,key,'') else 'Not configured'
    result['Vector backend']=settings.VECTOR_BACKEND+' (configured)'
    return result
