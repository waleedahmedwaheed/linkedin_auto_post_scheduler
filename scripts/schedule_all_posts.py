"""Schedule all draft posts — one per day at 10:00 Asia/Karachi.

Usage:
    venv\\Scripts\\python.exe scripts\\schedule_all_posts.py
    venv\\Scripts\\python.exe scripts\\schedule_all_posts.py --hours 12
    venv\\Scripts\\python.exe scripts\\schedule_all_posts.py --start-hours 2
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.database import SessionLocal, init_db
from app.models import PostStatus
from app.services.post_service import PostService, get_timezone, now_tz


def main() -> None:
    parser = argparse.ArgumentParser(description="Schedule all draft LinkedIn posts.")
    parser.add_argument(
        "--hours",
        type=float,
        default=24.0,
        help="Hours between posts (default: 24 = one per day)",
    )
    parser.add_argument(
        "--start-hours",
        type=float,
        default=None,
        help="Hours from now until first post (default: next 10:00 local)",
    )
    parser.add_argument(
        "--time",
        default="10:00",
        help="Local time HH:MM for daily schedule when --hours=24 (default 10:00)",
    )
    args = parser.parse_args()

    init_db()
    tz = get_timezone()
    now = now_tz()

    db = SessionLocal()
    try:
        svc = PostService(db)
        posts = [
            p
            for p in svc.list_posts(limit=500)
            if p.status == PostStatus.DRAFT.value and p.published_at is None
        ]
        posts = sorted(posts, key=lambda p: p.id)
        if not posts:
            print("No draft posts to schedule.")
            return

        if args.start_hours is not None:
            first = now + timedelta(hours=args.start_hours)
        elif abs(args.hours - 24.0) < 0.01:
            hour, minute = map(int, args.time.split(":"))
            first = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
            if first <= now:
                first += timedelta(days=1)
        else:
            first = now + timedelta(hours=1)

        print(f"Scheduling {len(posts)} posts (timezone={tz.key}, gap={args.hours}h)")
        for i, post in enumerate(posts):
            when = first + timedelta(hours=args.hours * i)
            # ensure timezone-aware
            if when.tzinfo is None:
                when = when.replace(tzinfo=tz)
            else:
                when = when.astimezone(tz)
            svc.schedule_post(post.id, when)
            print(f"  [{post.id}] {when.strftime('%Y-%m-%d %H:%M %Z')} — {post.title[:50]}")

        print("\nDone. Keep the app running (python run.py) so APScheduler can publish.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
