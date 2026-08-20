"""Verify captions by opening Edit post and reading composer text."""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.database import SessionLocal, init_db
from app.models import Post, PostStatus
from app.services.linkedin import linkedin_service
from app.services.post_service import get_timezone
from scripts.fix_missing_scheduled_text import _expand_scheduled_list, _find_actions_button


async def _verify_edit_text(page, when) -> tuple[bool, int]:
    btn = await _find_actions_button(page, when)
    if btn is None:
        return False, 0
    await btn.click(force=True)
    await page.wait_for_timeout(800)
    edit = page.get_by_text("Edit post", exact=True).first
    if not await edit.count():
        return False, 0
    await edit.click(force=True, timeout=5000)
    await page.wait_for_timeout(1500)
    await linkedin_service._wait_for_composer_modal(page)
    editor = await linkedin_service._composer_editor(page)
    text = await linkedin_service._read_editor_text(editor)
    await page.keyboard.press("Escape")
    await page.wait_for_timeout(500)
    return len(text) >= 40, len(text)


async def main(only_ids: set[int] | None = None) -> None:
    init_db()
    tz = get_timezone()
    db = SessionLocal()
    posts = [
        p
        for p in db.query(Post)
        .filter(Post.status == PostStatus.LINKEDIN_SCHEDULED.value, Post.scheduled_at.isnot(None))
        .order_by(Post.scheduled_at)
    ]
    if only_ids:
        posts = [p for p in posts if p.id in only_ids]
    page = await linkedin_service.get_page()
    await linkedin_service._open_scheduled_posts_list(page)
    await _expand_scheduled_list(page)
    ok = 0
    for p in posts:
        when = p.scheduled_at
        if when.tzinfo is None:
            when = when.replace(tzinfo=tz)
        else:
            when = when.astimezone(tz)
        has, n = await _verify_edit_text(page, when)
        status = "OK" if has else "MISSING"
        print(f"[{p.id}] {when.strftime('%Y-%m-%d')} {status} ({n} chars) — {p.title[:40]}")
        if has:
            ok += 1
        await linkedin_service._open_scheduled_posts_list(page)
        await page.wait_for_timeout(800)
    print(f"\nVerified {ok}/{len(posts)} have caption in Edit view")
    await linkedin_service.close_browser()
    db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", default="", help="Comma-separated post ids")
    args = parser.parse_args()
    ids = {int(x) for x in args.only.split(",") if x.strip().isdigit()} or None
    asyncio.run(main(ids))
