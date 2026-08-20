"""Scan LinkedIn scheduled posts and report which are missing caption text."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.database import SessionLocal, init_db
from app.models import Post, PostStatus
from app.services.linkedin import linkedin_service
from app.services.post_service import get_timezone
from scripts.fix_missing_scheduled_text import _card_has_text, _expand_scheduled_list


async def main() -> None:
    init_db()
    tz = get_timezone()
    db = SessionLocal()
    posts = [
        p
        for p in db.query(Post)
        .filter(Post.status == PostStatus.LINKEDIN_SCHEDULED.value, Post.scheduled_at.isnot(None))
        .order_by(Post.scheduled_at)
    ]
    if not await linkedin_service.is_logged_in():
        print("Not logged in")
        sys.exit(1)
    page = await linkedin_service.get_page()
    await linkedin_service._open_scheduled_posts_list(page)
    await page.wait_for_timeout(1500)
    await _expand_scheduled_list(page)
    missing: list[int] = []
    for p in posts:
        when = p.scheduled_at
        if when.tzinfo is None:
            when = when.replace(tzinfo=tz)
        else:
            when = when.astimezone(tz)
        has = await _card_has_text(page, when)
        line = f"[{p.id}] {when.strftime('%Y-%m-%d')} has_text={has} — {p.title[:45]}"
        print(line)
        if has is not True:
            missing.append(p.id)
    print(f"\nMissing captions: {missing}")
    await linkedin_service.close_browser()
    db.close()


if __name__ == "__main__":
    asyncio.run(main())
