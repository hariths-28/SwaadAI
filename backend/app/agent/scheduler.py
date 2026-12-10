"""Daily 07:00 start_morning() with APScheduler (PRD 16.2). Owner: P2.

Off by default. Set SCHEDULER_ENABLED=true (and optionally MORNING_TIME=07:00) in .env.
main.py calls start() on startup and stop() on shutdown.
"""
import logging

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from app.config import settings

log = logging.getLogger(__name__)
TZ = "Asia/Kolkata"
JOB_ID = "morning"

_scheduler: BackgroundScheduler | None = None


def _run_morning() -> None:
    from app.agent import ops_agent
    try:
        run_id = ops_agent.start_morning()
        log.info("scheduled morning started, run_id=%s", run_id)
    except Exception:
        log.exception("scheduled morning failed to start")


def _parse_hhmm(value: str) -> tuple[int, int]:
    try:
        h, m = value.split(":")
        h, m = int(h), int(m)
        if not (0 <= h < 24 and 0 <= m < 60):
            raise ValueError
        return h, m
    except ValueError:
        raise ValueError(f"MORNING_TIME must be HH:MM, got {value!r}")


def start() -> BackgroundScheduler | None:
    """Start the daily job. Returns None when SCHEDULER_ENABLED is false. Safe to call twice."""
    global _scheduler
    if not settings.scheduler_enabled:
        return None
    if _scheduler is not None:
        return _scheduler
    hour, minute = _parse_hhmm(settings.morning_time)
    sched = BackgroundScheduler(timezone=TZ)
    sched.add_job(_run_morning, CronTrigger(hour=hour, minute=minute, timezone=TZ), id=JOB_ID,
                  max_instances=1, coalesce=True, misfire_grace_time=600, replace_existing=True)
    sched.start()
    _scheduler = sched
    log.info("scheduler on: Ops agent runs daily at %02d:%02d %s", hour, minute, TZ)
    return sched


def stop() -> None:
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None


def next_run_time():
    """For /api/health-style checks and tests: when the daily job fires next, or None."""
    if _scheduler is None:
        return None
    job = _scheduler.get_job(JOB_ID)
    return job.next_run_time if job else None
