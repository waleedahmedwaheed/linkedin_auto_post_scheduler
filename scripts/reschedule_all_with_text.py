"""Delete all LinkedIn schedules and re-create with text-first flow (caption + image)."""

from __future__ import annotations

import argparse
import asyncio
import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import ensure_directories
from app.database import SessionLocal, init_db
from app.logging_config import setup_logging
from app.models import PostStatus
from app.services.linkedin import linkedin_service
from app.services.post_service import PostService, get_timezone, now_tz


async def run(*, dry_run: bool, hours_gap: float, time_str: str, limit: int | None) -> None:
    ensure_directories()
    setup_logging()
    init_db()
    tz = get_timezone()
    now = now_tz()
    hour, minute = map(int, time_str.split(":"))

    db = SessionLocal()
    try:
        svc = PostService(db)
        posts = [
            p
            for p in svc.list_posts(limit=500)
            if (p.content or "").strip()
            and p.image_path
            and Path(p.image_path).exists()
            and p.published_at is None
        ]
        posts = sorted(posts, key=lambda p: p.id)
        if limit:
            posts = posts[:limit]

        first = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if first <= now:
            first += timedelta(days=1)

        print(f"Will DELETE all LinkedIn schedules, then re-schedule {len(posts)} posts (text first, then image)")
        for i, p in enumerate(posts):
            when = first + timedelta(hours=hours_gap * i)
            print(f"  [{p.id}] {when.strftime('%Y-%m-%d %H:%M')} — {p.title[:50]}")

        if dry_run:
            print("\nDRY RUN")
            return

        if not await linkedin_service.is_logged_in():
            await linkedin_service.connect_linkedin()
            if not await linkedin_service.is_logged_in():
                print("ERROR: not logged in")
                sys.exit(1)

        page = await linkedin_service.get_page()
        print("\nDeleting existing scheduled posts on LinkedIn...")
        deleted = await linkedin_service.delete_all_scheduled_posts(page)
        print(f"Deleted {deleted} scheduled posts on LinkedIn")

        for p in posts:
            p.status = PostStatus.DRAFT.value
            p.scheduled_at = None
            p.error_message = None
        db.commit()

        ok = 0
        for i, p in enumerate(posts):
            when = first + timedelta(hours=hours_gap * i)
            if when.tzinfo is None:
                when = when.replace(tzinfo=tz)
            print(f"\n[{i + 1}/{len(posts)}] Scheduling post {p.id} for {when}...")
            try:
                await svc.schedule_post_on_linkedin(p.id, when, skip_login_check=True)
                print(f"  OK — {p.title[:50]}")
                ok += 1
            except Exception as exc:
                print(f"  FAIL — {exc}")
            await asyncio.sleep(4)

        print(f"\nDone. {ok}/{len(posts)} scheduled with captions.")
        print("Open LinkedIn → View all scheduled posts and confirm text shows under each image.")
    finally:
        try:
            await linkedin_service.close_browser()
        except Exception:
            pass
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--hours", type=float, default=24.0)
    parser.add_argument("--time", default="10:00")
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()
    asyncio.run(
        run(
            dry_run=args.dry_run,
            hours_gap=args.hours,
            time_str=args.time,
            limit=args.limit or None,
        )
    )


if __name__ == "__main__":
    main()
