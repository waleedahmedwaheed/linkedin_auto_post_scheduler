"""Post business logic and publishing orchestration."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import settings
from app.exceptions import LinkedInNotLoggedInError, PostPublishError
from app.logging_config import get_logger
from app.models import Post, PostStatus
from app.services.linkedin import linkedin_service

logger = get_logger("app.services.post_service")


def get_timezone() -> ZoneInfo:
    return ZoneInfo(settings.app_timezone)


def now_tz() -> datetime:
    return datetime.now(get_timezone())


class PostService:
    def __init__(self, db: Session):
        self.db = db

    def get_post(self, post_id: int) -> Post | None:
        return self.db.get(Post, post_id)

    def list_posts(self, skip: int = 0, limit: int = 100) -> list[Post]:
        return (
            self.db.query(Post)
            .order_by(Post.created_at.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )

    def get_stats(self) -> dict[str, int]:
        total = self.db.query(func.count(Post.id)).scalar() or 0
        stats = {"total": total}
        for status in PostStatus:
            count = self.db.query(func.count(Post.id)).filter(Post.status == status.value).scalar() or 0
            stats[status.value] = count
        return stats

    def create_post(
        self,
        title: str,
        content: str,
        image_path: str | None = None,
        video_path: str | None = None,
        scheduled_at: datetime | None = None,
        status: str = PostStatus.DRAFT.value,
    ) -> Post:
        post = Post(
            title=title,
            content=content,
            image_path=image_path,
            video_path=video_path,
            scheduled_at=scheduled_at,
            status=status,
        )
        self.db.add(post)
        self.db.commit()
        self.db.refresh(post)
        return post

    def update_post(
        self,
        post_id: int,
        title: str | None = None,
        content: str | None = None,
        image_path: str | None = None,
        scheduled_at: datetime | None = None,
        status: str | None = None,
        clear_image: bool = False,
    ) -> Post | None:
        post = self.get_post(post_id)
        if not post:
            return None

        if post.status in (PostStatus.PUBLISHED.value, PostStatus.PUBLISHING.value):
            raise PostPublishError("Cannot edit a published or publishing post.")

        if title is not None:
            post.title = title
        if content is not None:
            post.content = content
        if clear_image:
            post.image_path = None
        elif image_path is not None:
            post.image_path = image_path
        if scheduled_at is not None:
            post.scheduled_at = scheduled_at
        if status is not None:
            post.status = status

        self.db.commit()
        self.db.refresh(post)
        return post

    def delete_post(self, post_id: int) -> bool:
        post = self.get_post(post_id)
        if not post:
            return False
        if post.status == PostStatus.PUBLISHING.value:
            raise PostPublishError("Cannot delete a post while it is publishing.")
        self.db.delete(post)
        self.db.commit()
        return True

    def delete_all_posts(self) -> int:
        """Remove every post record. Caller should delete media files separately."""
        count = self.db.query(Post).delete()
        self.db.commit()
        return count

    def cancel_post(self, post_id: int) -> Post | None:
        post = self.get_post(post_id)
        if not post:
            return None
        if post.status not in (PostStatus.SCHEDULED.value, PostStatus.DRAFT.value):
            raise PostPublishError("Only draft or scheduled posts can be cancelled.")
        post.status = PostStatus.CANCELLED.value
        self.db.commit()
        self.db.refresh(post)
        return post

    def find_due_posts(self, now: datetime | None = None) -> list[Post]:
        current = now or now_tz()
        return (
            self.db.query(Post)
            .filter(
                Post.status == PostStatus.SCHEDULED.value,
                Post.scheduled_at <= current,
                Post.published_at.is_(None),
            )
            .order_by(Post.scheduled_at.asc())
            .all()
        )

    def acquire_for_publishing(self, post_id: int) -> Post | None:
        """Atomically mark post as publishing if eligible. Prevents duplicate publish."""
        post = self.get_post(post_id)
        if not post:
            return None

        if not post.is_publishable():
            logger.warning("Post %s is not publishable (status=%s, published_at=%s)", post_id, post.status, post.published_at)
            return None

        if post.published_at is not None:
            logger.warning("Post %s already published at %s", post_id, post.published_at)
            return None

        post.status = PostStatus.PUBLISHING.value
        post.error_message = None
        self.db.commit()
        self.db.refresh(post)
        return post

    async def publish_post(self, post_id: int) -> Post:
        """Publish a post immediately with duplicate prevention."""
        post = self.acquire_for_publishing(post_id)
        if not post:
            existing = self.get_post(post_id)
            if existing and existing.status == PostStatus.PUBLISHED.value:
                raise PostPublishError("This post has already been published.")
            raise PostPublishError("Post cannot be published in its current state.")

        try:
            logged_in = await linkedin_service.is_logged_in()
            if not logged_in:
                raise LinkedInNotLoggedInError(
                    "LinkedIn login required.",
                    "Please connect LinkedIn before publishing.",
                )

            if post.image_path and Path(post.image_path).exists():
                url = await linkedin_service.publish_image_post(post.content, post.image_path)
            else:
                url = await linkedin_service.publish_text_post(post.content)

            post.status = PostStatus.PUBLISHED.value
            post.published_at = now_tz()
            post.linkedin_post_url = url
            post.error_message = None
            self.db.commit()
            self.db.refresh(post)
            logger.info("Post %s published successfully", post_id)
            return post

        except Exception as exc:
            post = self.get_post(post_id)
            if post:
                post.status = PostStatus.FAILED.value
                post.error_message = getattr(exc, "user_message", None) or str(exc)
                self.db.commit()
                self.db.refresh(post)
            logger.error("Failed to publish post %s: %s", post_id, exc)
            raise

    def schedule_post(self, post_id: int, scheduled_at: datetime) -> Post | None:
        post = self.get_post(post_id)
        if not post:
            return None
        if not post.is_publishable() and post.status != PostStatus.DRAFT.value:
            raise PostPublishError("Post cannot be scheduled in its current state.")
        post.scheduled_at = scheduled_at
        post.status = PostStatus.SCHEDULED.value
        self.db.commit()
        self.db.refresh(post)
        return post

    async def schedule_post_on_linkedin(
        self,
        post_id: int,
        scheduled_at: datetime,
        *,
        skip_login_check: bool = False,
    ) -> Post:
        """Use Playwright to schedule the post on LinkedIn's native scheduler."""
        post = self.get_post(post_id)
        if not post:
            raise PostPublishError("Post not found.")
        if post.status == PostStatus.PUBLISHED.value or post.published_at is not None:
            raise PostPublishError("This post has already been published.")
        if post.status == PostStatus.LINKEDIN_SCHEDULED.value:
            raise PostPublishError("This post is already scheduled on LinkedIn.")

        if not skip_login_check:
            logged_in = await linkedin_service.is_logged_in()
            if not logged_in:
                raise LinkedInNotLoggedInError(
                    "LinkedIn login required.",
                    "Please connect LinkedIn before scheduling.",
                )

        try:
            if post.image_path and Path(post.image_path).exists():
                await linkedin_service.schedule_image_post(post.content, post.image_path, scheduled_at)
            else:
                await linkedin_service.schedule_text_post(post.content, scheduled_at)

            post.scheduled_at = scheduled_at
            post.status = PostStatus.LINKEDIN_SCHEDULED.value
            post.error_message = None
            self.db.commit()
            self.db.refresh(post)
            logger.info("Post %s scheduled on LinkedIn for %s", post_id, scheduled_at)
            return post
        except Exception as exc:
            post = self.get_post(post_id)
            if post:
                post.status = PostStatus.FAILED.value
                post.error_message = getattr(exc, "user_message", None) or str(exc)
                self.db.commit()
                self.db.refresh(post)
            raise
