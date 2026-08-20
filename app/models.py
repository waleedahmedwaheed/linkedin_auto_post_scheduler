"""SQLAlchemy models."""

from datetime import datetime
from enum import Enum

from sqlalchemy import DateTime, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.database import Base


class PostStatus(str, Enum):
    DRAFT = "draft"
    SCHEDULED = "scheduled"  # local APScheduler will publish via Playwright
    LINKEDIN_SCHEDULED = "linkedin_scheduled"  # scheduled on LinkedIn native UI
    PUBLISHING = "publishing"
    PUBLISHED = "published"
    FAILED = "failed"
    CANCELLED = "cancelled"


class Post(Base):
    __tablename__ = "posts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    image_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    image_generated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    image_style: Mapped[str | None] = mapped_column(String(32), nullable=True)
    video_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    video_generated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default=PostStatus.DRAFT.value)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    linkedin_post_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    __table_args__ = (
        Index("ix_posts_status", "status"),
        Index("ix_posts_scheduled_at", "scheduled_at"),
    )

    def is_publishable(self) -> bool:
        """Return True if this post can be published (never published twice)."""
        return (
            self.status in (PostStatus.DRAFT.value, PostStatus.SCHEDULED.value, PostStatus.FAILED.value)
            and self.published_at is None
        )

    def is_due(self, now: datetime) -> bool:
        """Return True if a scheduled post is due for publishing."""
        return (
            self.status == PostStatus.SCHEDULED.value
            and self.scheduled_at is not None
            and self.scheduled_at <= now
            and self.published_at is None
        )
