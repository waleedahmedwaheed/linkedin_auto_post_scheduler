"""Schedule all draft posts ON LinkedIn via Playwright (native Schedule UI).

1 post per day at 10:00 Asia/Karachi starting tomorrow.
LinkedIn keeps the schedule — this app does not need to stay running.

Usage:
    venv\\Scripts\\python.exe scripts\\schedule_posts_on_linkedin.py
    venv\\Scripts\\python.exe scripts\\schedule_posts_on_linkedin.py --dry-run
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import ensure_directories, settings
from app.database import SessionLocal, init_db
from app.logging_config import setup_logging
from app.models import PostStatus
from app.services.linkedin import linkedin_service
from app.services.post_service import PostService, get_timezone, now_tz


async def run(
    *,
    dry_run: bool,
    hours_gap: float,
    time_str: str,
    limit: int | None,
    start_date: str | None,
) -> None:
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
            if p.status in (PostStatus.DRAFT.value, PostStatus.FAILED.value, PostStatus.SCHEDULED.value)
            and p.published_at is None
        ]
        posts = sorted(posts, key=lambda p: p.id)
        if limit is not None and limit > 0:
            posts = posts[:limit]
        if not posts:
            print("No draft posts to schedule.")
            return

        if start_date:
            d = datetime.strptime(start_date, "%Y-%m-%d").date()
            first = datetime(d.year, d.month, d.day, hour, minute, tzinfo=tz)
        else:
            first = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
            if first <= now:
                first += timedelta(days=1)
            # Avoid colliding with posts already on LinkedIn's schedule
            already = [
                p.scheduled_at
                for p in svc.list_posts(limit=500)
                if p.status == PostStatus.LINKEDIN_SCHEDULED.value and p.scheduled_at
            ]
            if already:
                latest = max(already)
                if latest.tzinfo is None:
                    latest = latest.replace(tzinfo=tz)
                else:
                    latest = latest.astimezone(tz)
                nxt = latest + timedelta(hours=hours_gap)
                nxt = nxt.replace(hour=hour, minute=minute, second=0, microsecond=0)
                if nxt <= latest:
                    nxt += timedelta(days=1)
                if nxt > first:
                    first = nxt

        print(f"Will schedule {len(posts)} posts on LinkedIn via Playwright")
        print(f"Timezone: {tz.key} | first: {first.strftime('%Y-%m-%d %H:%M')} | gap: {hours_gap}h")
        print(f"Headless: {settings.linkedin_headless}")
        for i, p in enumerate(posts):
            when = first + timedelta(hours=hours_gap * i)
            print(f"  [{p.id}] {when.strftime('%Y-%m-%d %H:%M %Z')} — {p.title[:55]}")

        if dry_run:
            print("\nDRY RUN — no LinkedIn actions.")
            return

        print("\nChecking LinkedIn login...")
        logged_in = await linkedin_service.is_logged_in()
        if not logged_in:
            print("Not logged in — opening LinkedIn login. Complete login in the browser, then re-run.")
            await linkedin_service.connect_linkedin()
            logged_in = await linkedin_service.is_logged_in()
            if not logged_in:
                print("ERROR: Still not logged into LinkedIn.")
                sys.exit(1)

        ok = 0
        for i, p in enumerate(posts):
            when = first + timedelta(hours=hours_gap * i)
            if when.tzinfo is None:
                when = when.replace(tzinfo=tz)
            else:
                when = when.astimezone(tz)
            print(f"\n[{i + 1}/{len(posts)}] Scheduling post {p.id} for {when}...")
            try:
                # Skip redundant login check — browser already open from script check
                await svc.schedule_post_on_linkedin(p.id, when, skip_login_check=True)
                print(f"  OK — LinkedIn scheduled: {p.title[:50]}")
                ok += 1
            except Exception as exc:
                print(f"  FAIL — {exc}")
            await asyncio.sleep(3)

        print(f"\nDone. {ok}/{len(posts)} scheduled on LinkedIn.")
        print("Check LinkedIn -> Posts / scheduled content. App can stay closed.")
    finally:
        try:
            await linkedin_service.close_browser()
        except Exception:
            pass
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Schedule drafts on LinkedIn via Playwright.")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--hours", type=float, default=24.0, help="Hours between posts (default 24)")
    parser.add_argument("--time", default="10:00", help="Local HH:MM for first/daily posts")
    parser.add_argument("--limit", type=int, default=0, help="Only schedule first N drafts (0=all)")
    parser.add_argument("--start", default="", help="First date YYYY-MM-DD (default: tomorrow or after last LinkedIn-scheduled)")
    args = parser.parse_args()
    asyncio.run(
        run(
            dry_run=args.dry_run,
            hours_gap=args.hours,
            time_str=args.time,
            limit=args.limit or None,
            start_date=args.start or None,
        )
    )


if __name__ == "__main__":
    main()
