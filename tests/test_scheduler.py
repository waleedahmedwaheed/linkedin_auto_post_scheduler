"""Tests for scheduler due-post detection."""

from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch
from zoneinfo import ZoneInfo

from app.models import PostStatus
from app.scheduler import check_scheduled_posts
from app.services.post_service import PostService


TZ = ZoneInfo("Asia/Karachi")


def test_scheduler_finds_and_publishes_due_posts(db_session):
    service = PostService(db_session)
    past = datetime.now(TZ) - timedelta(minutes=1)
    post = service.create_post(
        title="Scheduler Test",
        content="Auto publish",
        scheduled_at=past,
        status=PostStatus.SCHEDULED.value,
    )

    with patch("app.scheduler.SessionLocal", return_value=db_session):
        with patch("app.scheduler.PostService") as MockService:
            instance = MockService.return_value
            instance.find_due_posts.return_value = [post]

            with patch("app.scheduler.asyncio.run") as mock_run:
                check_scheduled_posts()
                instance.find_due_posts.assert_called_once()
                mock_run.assert_called_once()


def test_scheduler_no_due_posts(db_session):
    with patch("app.scheduler.SessionLocal", return_value=db_session):
        with patch("app.scheduler.PostService") as MockService:
            instance = MockService.return_value
            instance.find_due_posts.return_value = []

            check_scheduled_posts()
            instance.find_due_posts.assert_called_once()
