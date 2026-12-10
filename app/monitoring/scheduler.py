
import logging
from collections.abc import Callable
from typing import Any

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.jobstores.memory import MemoryJobStore


logger = logging.getLogger(__name__)

_scheduler: BackgroundScheduler | None = None


def get_scheduler() -> BackgroundScheduler:
    """Return the shared background scheduler."""
    global _scheduler

    if _scheduler is None:
        _scheduler = BackgroundScheduler(
            jobstores={"default": MemoryJobStore()},
            timezone="UTC",
            job_defaults={
                "coalesce": True,
                "max_instances": 1,
                "misfire_grace_time": 300,
            },
        )

    return _scheduler


def start_scheduler() -> None:
    """Start the scheduler if it is not already running."""
    scheduler = get_scheduler()

    if not scheduler.running:
        scheduler.start()
        logger.info("VERITAS background scheduler started.")


def add_interval_job(
    job_id: str,
    function: Callable[..., Any],
    minutes: int = 60,
    **kwargs: Any,
) -> None:
    """Register or replace a recurring background job."""
    if minutes < 1:
        raise ValueError("Interval must be at least one minute.")

    scheduler = get_scheduler()

    scheduler.add_job(
        function,
        trigger="interval",
        minutes=minutes,
        id=job_id,
        replace_existing=True,
        kwargs=kwargs,
    )

    logger.info(
        "Registered scheduled job '%s' every %s minutes.",
        job_id,
        minutes,
    )


def remove_job(job_id: str) -> None:
    """Remove a scheduled job if it exists."""
    scheduler = get_scheduler()

    if scheduler.get_job(job_id):
        scheduler.remove_job(job_id)


def list_jobs() -> list[dict[str, Any]]:
    """Return scheduled job information."""
    return [
        {
            "id": job.id,
            "name": job.name,
            "next_run_time": (
                job.next_run_time.isoformat()
                if job.next_run_time
                else None
            ),
        }
        for job in get_scheduler().get_jobs()
    ]


def shutdown_scheduler() -> None:
    """Stop the scheduler safely."""
    global _scheduler

    if _scheduler is not None and _scheduler.running:
        _scheduler.shutdown(wait=False)
        logger.info("VERITAS background scheduler stopped.")
