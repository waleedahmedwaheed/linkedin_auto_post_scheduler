"""APScheduler job for checking and publishing scheduled posts."""

from __future__ import annotations

import asyncio

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger

from app.database import SessionLocal
from app.logging_config import get_logger
from app.services.post_service import PostService

logger = get_logger("app.scheduler")

_scheduler: BackgroundScheduler | None = None
_publishing_lock = asyncio.Lock()


def check_scheduled_posts() -> None:
    """Find due posts and publish them one at a time."""
    db = SessionLocal()
    try:
        service = PostService(db)
        due_posts = service.find_due_posts()

        if not due_posts:
            return

        logger.info("Found %d due post(s) to publish", len(due_posts))
        due_ids = [post.id for post in due_posts]
    finally:
        db.close()

    for post_id in due_ids:
        try:
            logger.info("Publishing scheduled post %s", post_id)
            asyncio.run(_publish_post_by_id(post_id))
        except Exception as exc:
            logger.error("Failed to publish scheduled post %s: %s", post_id, exc)


async def _publish_post_by_id(post_id: int) -> None:
    async with _publishing_lock:
        db = SessionLocal()
        try:
            service = PostService(db)
            await service.publish_post(post_id)
        finally:
            db.close()


def start_scheduler() -> BackgroundScheduler:
    global _scheduler
    if _scheduler is not None:
        return _scheduler

    _scheduler = BackgroundScheduler(timezone="UTC")
    _scheduler.add_job(
        check_scheduled_posts,
        trigger=IntervalTrigger(seconds=30),
        id="check_scheduled_posts",
        replace_existing=True,
        max_instances=1,
    )
    _scheduler.start()
    logger.info("Scheduler started — checking for due posts every 30 seconds")
    return _scheduler


def stop_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None
        logger.info("Scheduler stopped")
