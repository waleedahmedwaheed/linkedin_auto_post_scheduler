"""Tests for database initialization."""

from app.database import Base
from app.models import Post, PostStatus


def test_database_tables_created(db_session):
    tables = Base.metadata.tables.keys()
    assert "posts" in tables


def test_post_model_defaults(db_session):
    post = Post(title="Test", content="Hello world")
    db_session.add(post)
    db_session.commit()
    db_session.refresh(post)

    assert post.id is not None
    assert post.status == PostStatus.DRAFT.value
    assert post.published_at is None
    assert post.linkedin_post_url is None
    assert post.created_at is not None
