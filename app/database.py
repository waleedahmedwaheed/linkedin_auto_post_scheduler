"""SQLAlchemy database setup."""

from collections.abc import Generator

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings


class Base(DeclarativeBase):
    pass


engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False},
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def migrate_db() -> None:
    """Add new columns to existing SQLite databases."""
    insp = inspect(engine)
    if not insp.has_table("posts"):
        return
    existing = {col["name"] for col in insp.get_columns("posts")}
    migrations = []
    if "image_generated_at" not in existing:
        migrations.append("ALTER TABLE posts ADD COLUMN image_generated_at DATETIME")
    if "image_style" not in existing:
        migrations.append("ALTER TABLE posts ADD COLUMN image_style VARCHAR(32)")
    if "video_path" not in existing:
        migrations.append("ALTER TABLE posts ADD COLUMN video_path VARCHAR(512)")
    if "video_generated_at" not in existing:
        migrations.append("ALTER TABLE posts ADD COLUMN video_generated_at DATETIME")
    if migrations:
        with engine.begin() as conn:
            for sql in migrations:
                conn.execute(text(sql))


def init_db() -> None:
    from app.models import Post  # noqa: F401

    Base.metadata.create_all(bind=engine)
    migrate_db()


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
