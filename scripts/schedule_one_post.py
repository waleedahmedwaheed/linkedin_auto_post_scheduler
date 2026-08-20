"""Schedule a single post on LinkedIn by id and datetime."""

from __future__ import annotations

import argparse
import asyncio
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import ensure_directories
from app.database import SessionLocal, init_db
from app.logging_config import setup_logging
from app.models import Post, PostStatus
from app.services.linkedin import linkedin_service
from app.services.post_service import PostService, get_timezone


async def run(post_id: int, date_str: str, time_str: str) -> None:
    ensure_directories()
    setup_logging()
    init_db()
    tz = get_timezone()
    hour, minute = map(int, time_str.split(":"))
    y, m, d = map(int, date_str.split("-"))
    when = datetime(y, m, d, hour, minute, tzinfo=tz)
    db = SessionLocal()
    try:
        svc = PostService(db)
        p = db.query(Post).filter(Post.id == post_id).first()
        if not p:
            print(f"Post {post_id} not found")
            sys.exit(1)
        p.status = PostStatus.DRAFT.value
        p.scheduled_at = None
        p.error_message = None
        db.commit()
        print(f"Scheduling post {post_id} for {when} — {p.title[:50]}")
        if not await linkedin_service.is_logged_in():
            await linkedin_service.connect_linkedin()
        await svc.schedule_post_on_linkedin(post_id, when, skip_login_check=True)
        print("OK")
    finally:
        try:
            await linkedin_service.close_browser()
        except Exception:
            pass
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("post_id", type=int)
    parser.add_argument("--date", required=True, help="YYYY-MM-DD")
    parser.add_argument("--time", default="10:00")
    args = parser.parse_args()
    asyncio.run(run(args.post_id, args.date, args.time))


if __name__ == "__main__":
    main()
