"""Add missing captions to posts already scheduled on LinkedIn.

Opens each LinkedIn scheduled post (matched by date/time) and fills text from SQLite.

Usage:
    venv\\Scripts\\python.exe -u scripts\\fix_scheduled_post_text.py
    venv\\Scripts\\python.exe -u scripts\\fix_scheduled_post_text.py --limit 1
    venv\\Scripts\\python.exe -u scripts\\fix_scheduled_post_text.py --dry-run
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import ensure_directories
from app.database import SessionLocal, init_db
from app.logging_config import setup_logging
from app.models import PostStatus
from app.services.linkedin import linkedin_service
from app.services.post_service import PostService, get_timezone


async def run(*, dry_run: bool, limit: int | None, post_id: int | None) -> None:
    ensure_directories()
    setup_logging()
    init_db()
    tz = get_timezone()

    db = SessionLocal()
    try:
        svc = PostService(db)
        posts = [
            p
            for p in svc.list_posts(limit=500)
            if p.status == PostStatus.LINKEDIN_SCHEDULED.value
            and p.scheduled_at is not None
            and (p.content or "").strip()
        ]
        posts = sorted(posts, key=lambda p: p.scheduled_at)
        if post_id:
            posts = [p for p in posts if p.id == post_id]
        if limit:
            posts = posts[:limit]
        if not posts:
            print("No LinkedIn-scheduled posts with content found.")
            return

        print(f"Will update text on {len(posts)} LinkedIn scheduled posts")
        for p in posts:
            when = p.scheduled_at
            if when.tzinfo is None:
                when = when.replace(tzinfo=tz)
            print(f"  [{p.id}] {when.strftime('%Y-%m-%d %H:%M')} — {len(p.content)} chars — {p.title[:45]}")

        if dry_run:
            print("\nDRY RUN — no LinkedIn actions.")
            return

        print("\nChecking LinkedIn login...")
        if not await linkedin_service.is_logged_in():
            print("Not logged in — complete login in the browser, then re-run.")
            await linkedin_service.connect_linkedin()
            if not await linkedin_service.is_logged_in():
                print("ERROR: Still not logged into LinkedIn.")
                sys.exit(1)

        ok = 0
        for i, p in enumerate(posts):
            when = p.scheduled_at
            if when.tzinfo is None:
                when = when.replace(tzinfo=tz)
            else:
                when = when.astimezone(tz)
            print(f"\n[{i + 1}/{len(posts)}] Editing post {p.id} ({when})...")
            try:
                await linkedin_service.update_scheduled_post_text(p.content, when)
                print(f"  OK — text updated: {p.title[:50]}")
                ok += 1
            except Exception as exc:
                print(f"  FAIL — {exc}")
            await asyncio.sleep(2)

        print(f"\nDone. {ok}/{len(posts)} captions updated on LinkedIn.")
    finally:
        try:
            await linkedin_service.close_browser()
        except Exception:
            pass
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Fill missing text on LinkedIn scheduled posts.")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--post-id", type=int, default=0, help="Only update this post id")
    args = parser.parse_args()
    asyncio.run(
        run(
            dry_run=args.dry_run,
            limit=args.limit or None,
            post_id=args.post_id or None,
        )
    )


if __name__ == "__main__":
    main()
