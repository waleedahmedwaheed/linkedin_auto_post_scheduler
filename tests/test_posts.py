"""Tests for post CRUD and publishing logic."""

from datetime import datetime, timedelta
from unittest.mock import AsyncMock, patch
from zoneinfo import ZoneInfo

import pytest

from app.exceptions import PostPublishError
from app.models import PostStatus
from app.services.post_service import PostService


TZ = ZoneInfo("Asia/Karachi")


def _now():
    return datetime.now(TZ)


def test_create_post(db_session):
    service = PostService(db_session)
    post = service.create_post(title="My Post", content="Content here")
    assert post.id is not None
    assert post.status == PostStatus.DRAFT.value


def test_update_post(db_session):
    service = PostService(db_session)
    post = service.create_post(title="Original", content="Old content")
    updated = service.update_post(post.id, title="Updated", content="New content")
    assert updated.title == "Updated"
    assert updated.content == "New content"


def test_schedule_post(db_session):
    service = PostService(db_session)
    post = service.create_post(title="Scheduled", content="Future post")
    scheduled_at = _now() + timedelta(hours=1)
    result = service.schedule_post(post.id, scheduled_at)
    assert result.status == PostStatus.SCHEDULED.value
    assert result.scheduled_at is not None
    # SQLite may return naive datetimes; compare without tzinfo
    stored = result.scheduled_at.replace(tzinfo=None)
    expected = scheduled_at.replace(tzinfo=None)
    assert abs((stored - expected).total_seconds()) < 1


def test_find_due_posts(db_session):
    service = PostService(db_session)
    past = _now() - timedelta(minutes=5)
    future = _now() + timedelta(hours=1)

    due = service.create_post(
        title="Due", content="Due now", scheduled_at=past, status=PostStatus.SCHEDULED.value
    )
    service.create_post(
        title="Future", content="Not yet", scheduled_at=future, status=PostStatus.SCHEDULED.value
    )

    due_posts = service.find_due_posts(_now())
    assert len(due_posts) == 1
    assert due_posts[0].id == due.id


def test_duplicate_prevention(db_session):
    service = PostService(db_session)
    post = service.create_post(title="Once", content="Publish once")
    acquired = service.acquire_for_publishing(post.id)
    assert acquired.status == PostStatus.PUBLISHING.value

    second = service.acquire_for_publishing(post.id)
    assert second is None


def test_published_post_not_publishable(db_session):
    service = PostService(db_session)
    post = service.create_post(title="Done", content="Already published")
    post.status = PostStatus.PUBLISHED.value
    post.published_at = _now()
    db_session.commit()

    assert not post.is_publishable()
    result = service.acquire_for_publishing(post.id)
    assert result is None


def test_cancel_post(db_session):
    service = PostService(db_session)
    post = service.create_post(
        title="Cancel me",
        content="Will be cancelled",
        scheduled_at=_now() + timedelta(hours=1),
        status=PostStatus.SCHEDULED.value,
    )
    cancelled = service.cancel_post(post.id)
    assert cancelled.status == PostStatus.CANCELLED.value


def test_failed_post_can_retry(db_session):
    service = PostService(db_session)
    post = service.create_post(title="Failed", content="Retry me")
    post.status = PostStatus.FAILED.value
    post.error_message = "Network error"
    db_session.commit()

    assert post.is_publishable()
    acquired = service.acquire_for_publishing(post.id)
    assert acquired.status == PostStatus.PUBLISHING.value


@pytest.mark.asyncio
async def test_publish_post_success(db_session):
    service = PostService(db_session)
    post = service.create_post(title="Publish", content="Hello LinkedIn")

    with patch("app.services.post_service.linkedin_service") as mock_li:
        mock_li.is_logged_in = AsyncMock(return_value=True)
        mock_li.publish_text_post = AsyncMock(return_value="https://linkedin.com/post/123")

        result = await service.publish_post(post.id)
        assert result.status == PostStatus.PUBLISHED.value
        assert result.published_at is not None
        assert result.linkedin_post_url == "https://linkedin.com/post/123"


@pytest.mark.asyncio
async def test_publish_post_failure(db_session):
    service = PostService(db_session)
    post = service.create_post(title="Fail", content="Will fail")

    with patch("app.services.post_service.linkedin_service") as mock_li:
        mock_li.is_logged_in = AsyncMock(return_value=True)
        mock_li.publish_text_post = AsyncMock(side_effect=Exception("Browser crashed"))

        with pytest.raises(Exception):
            await service.publish_post(post.id)

        refreshed = service.get_post(post.id)
        assert refreshed.status == PostStatus.FAILED.value
        assert refreshed.error_message is not None


@pytest.mark.asyncio
async def test_publish_already_published(db_session):
    service = PostService(db_session)
    post = service.create_post(title="Done", content="Already out")
    post.status = PostStatus.PUBLISHED.value
    post.published_at = _now()
    db_session.commit()

    with pytest.raises(PostPublishError):
        await service.publish_post(post.id)
