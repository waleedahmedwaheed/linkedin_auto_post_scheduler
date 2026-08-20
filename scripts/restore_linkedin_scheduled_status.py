"""Restore local DB status after aborted reschedule (LinkedIn schedules still exist)."""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.database import SessionLocal, init_db
from app.models import Post, PostStatus

SCHEDULE = {
    1: datetime(2026, 8, 10, 10, 0),
    2: datetime(2026, 8, 11, 10, 0),
    4: datetime(2026, 8, 12, 10, 0),
    5: datetime(2026, 8, 13, 10, 0),
    8: datetime(2026, 8, 14, 10, 0),
    9: datetime(2026, 8, 15, 10, 0),
    10: datetime(2026, 8, 16, 10, 0),
    11: datetime(2026, 8, 17, 10, 0),
    12: datetime(2026, 8, 18, 10, 0),
    13: datetime(2026, 8, 19, 10, 0),
    14: datetime(2026, 8, 20, 10, 0),
    15: datetime(2026, 8, 21, 10, 0),
}


def main() -> None:
    init_db()
    tz = ZoneInfo("Asia/Karachi")
    db = SessionLocal()
    try:
        for pid, when in SCHEDULE.items():
            post = db.get(Post, pid)
            if not post:
                print("missing", pid)
                continue
            post.status = PostStatus.LINKEDIN_SCHEDULED.value
            post.scheduled_at = when.replace(tzinfo=tz)
            post.error_message = None
            print(pid, post.scheduled_at, post.title[:40])
        db.commit()
        print("restored", len(SCHEDULE), "posts")
    finally:
        db.close()


if __name__ == "__main__":
    main()
