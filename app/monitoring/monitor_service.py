
import logging
from threading import Lock
from typing import Any

from app.core.config import settings
from app.monitoring import change_store
from app.monitoring.change_detector import check_source
from app.monitoring.change_verifier import change_verifier
from app.monitoring.scheduler import (
    add_interval_job,
    start_scheduler,
)

logger = logging.getLogger(__name__)


_monitor_lock = Lock()

def _process_source(source_id: int) -> dict[str, Any]:
    result = check_source(source_id)

    if result["status"] != "change_detected":
        return result

    old_content = result["old_content"]
    new_content = result["new_content"]

    try:
        assessment = change_verifier.verify_change(
            old_content=old_content,
            new_content=new_content,
        )

        if assessment.get("status") != "success":
            return {
                "status": assessment.get(
                    "status", "verification_unavailable"
                ),
                "source_id": source_id,
                "message": "Verification failed. Previous snapshot preserved.",
            }

        if not assessment["meaningful_change"]:
            change_store.update_source_snapshot(
                source_id, new_content
            )
            return {
                "status": "insignificant_change",
                "source_id": source_id,
            }

        if not assessment["verified"]:
            return {
                "status": "unverified_change",
                "source_id": source_id,
                "confidence": assessment["confidence"],
                "message": "Change detected but did not pass verification.",
            }

        from app.core import research_store
        source = change_store.get_source(source_id)
        research_store.invalidate(source.get("url") if source else None)
        notification_id = change_store.record_notification(
            source_id=source_id,
            old_content=old_content,
            new_content=new_content,
            summary=assessment["summary"],
            verified=True,
            previous_facts=assessment.get("previous_facts", []),
            updated_facts=assessment.get("updated_facts", []),
            confidence=assessment.get("confidence"),
            advance_snapshot=True,
        )

        if not notification_id:
            return {"status": "unchanged", "source_id": source_id}

        return {
            "status": "verified_change",
            "source_id": source_id,
            "notification_id": notification_id,
            "summary": assessment["summary"],
            "confidence": assessment["confidence"],
            "previous_facts": assessment["previous_facts"],
            "updated_facts": assessment["updated_facts"],
        }

    except Exception:
        logger.exception(
            "Monitoring failed for source %s", source_id
        )
        return {
            "status": "processing_error",
            "source_id": source_id,
        }


def process_source(source_id: int) -> dict[str, Any]:
    if not _monitor_lock.acquire(blocking=False):
        return {"status": "busy", "source_id": source_id}
    try:
        change_store.mark_source_checked(source_id)
        return _process_source(source_id)
    finally:
        _monitor_lock.release()


def monitor_all_sources() -> list[dict[str, Any]]:
    results = []

    sources = change_store.list_sources(active_only=True)

    for source in sources:
        try:
            results.append(process_source(source["id"]))
        except Exception:
            logger.exception(
                "Failed to monitor source %s", source["id"]
            )
            results.append({
                "status": "processing_error",
                "source_id": source["id"],
            })

    return results


def monitor_due_sources() -> list[dict[str, Any]]:
    """Check only sources whose configured interval has elapsed."""
    from datetime import datetime, timezone, timedelta

    results = []
    now = datetime.now(timezone.utc)

    for source in change_store.list_sources(active_only=True):
        try:
            last_checked = source.get("last_checked_at")
            interval = timedelta(
                minutes=source["check_interval_minutes"]
            )

            if last_checked:
                last = datetime.fromisoformat(last_checked)
                if last.tzinfo is None:
                    last = last.replace(tzinfo=timezone.utc)

                if now - last < interval:
                    continue

            results.append(process_source(source["id"]))

        except Exception:
            logger.exception(
                "Scheduled monitoring failed for source %s",
                source["id"],
            )

    return results


def start_monitoring() -> None:
    start_scheduler()

    add_interval_job(
        job_id="veritas_proactive_monitoring",
        function=monitor_due_sources,
        minutes=1,
    )
