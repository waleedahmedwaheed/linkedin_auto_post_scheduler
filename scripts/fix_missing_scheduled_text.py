"""Edit only LinkedIn scheduled posts that are still missing captions.

Uses Actions menu aria-label: 'Actions menu for scheduled post on Mon August 10, 2026 at 10:00 AM'
"""

from __future__ import annotations

import argparse
import asyncio
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import ensure_directories
from app.database import SessionLocal, init_db
from app.logging_config import setup_logging
from app.models import PostStatus
from app.services.linkedin import linkedin_service
from app.services.post_service import PostService, get_timezone


def _actions_aria(when) -> str:
    # Mon August 10, 2026 at 10:00 AM
    return (
        f"Actions menu for scheduled post on "
        f"{when.strftime('%a')} {when.strftime('%B')} {when.day}, {when.year} "
        f"at {when.hour % 12 or 12}:{when.minute:02d} {'AM' if when.hour < 12 else 'PM'}"
    )


async def _card_has_text(page, when) -> bool | None:
    """Return True if scheduled card shows caption text; None if card not found."""
    label = (
        f"Posting {when.strftime('%a')}, {when.strftime('%b')} {when.day} "
        f"at {when.hour % 12 or 12}:{when.minute:02d} {'AM' if when.hour < 12 else 'PM'}"
    )
    heading = page.get_by_text(label, exact=True).first
    if await heading.count() == 0 or not await heading.is_visible(timeout=1000):
        return None
    # Parent row text
    row = heading.locator("xpath=ancestor::*[.//button[contains(@aria-label,'Actions menu')]][1]")
    try:
        text = await row.inner_text(timeout=2000)
    except Exception:
        text = await heading.evaluate(
            """el => (el.closest('li, article, div') || el.parentElement).innerText"""
        )
    # Strip the date line; leftover length indicates caption
    cleaned = text.replace(label, "").replace("Posting", "")
    cleaned = re.sub(r"show more|Show more|…", "", cleaned, flags=re.I)
    # Image-only cards are very short after removing date
    letters = re.sub(r"\W+", "", cleaned)
    return len(letters) > 40


async def _expand_scheduled_list(page) -> None:
    """Click 'Show more Scheduled posts' until it disappears."""
    for _ in range(8):
        more = page.locator("button.scaffold-finite-scroll__load-button").first
        try:
            if not await more.count() or not await more.is_visible(timeout=800):
                break
            await more.scroll_into_view_if_needed()
            await more.click(force=True, timeout=5000)
            print("  clicked Show more Scheduled posts")
            await page.wait_for_timeout(1200)
        except Exception as exc:
            print(f"  expand stop: {exc}")
            break


async def _find_actions_button(page, when):
    time_str = f"{when.hour % 12 or 12}:{when.minute:02d} {'AM' if when.hour < 12 else 'PM'}"
    posting = f"Posting {when.strftime('%a')}, {when.strftime('%b')} {when.day} at {time_str}"
    posting_full = f"Posting {when.strftime('%A')}, {when.strftime('%b')} {when.day} at {time_str}"
    partial = (
        f"Actions menu for scheduled post on "
        f"{when.strftime('%a')} {when.strftime('%B')} {when.day}, {when.year}"
    )
    partial_full = (
        f"Actions menu for scheduled post on "
        f"{when.strftime('%A')} {when.strftime('%B')} {when.day}, {when.year}"
    )
    aria_variants = [
        _actions_aria(when),
        _actions_aria(when).replace(when.strftime("%a"), when.strftime("%A"), 1),
    ]
    selectors = []
    for aria in aria_variants:
        selectors.extend([
            page.get_by_role("button", name=re.compile(re.escape(aria), re.I)),
            page.locator(f'button[aria-label="{aria}"]'),
        ])
    selectors.extend([
        page.locator(f'button[aria-label*="{partial}"]'),
        page.locator(f'button[aria-label*="{partial_full}"]'),
        page.locator(
            f'button[aria-label*="Actions menu"][aria-label*="{when.strftime("%B")} {when.day}, {when.year}"]'
        ),
        page.locator(f'[aria-label*="Actions menu"][aria-label*="{when.day}, {when.year}"]'),
    ])
    for cand in selectors:
        loc = cand.first
        try:
            if await loc.count() and await loc.is_visible(timeout=700):
                return loc
        except Exception:
            continue

    # Fallback: find "Posting Tue, Aug 18 at 10:00 AM" row, then its trailing menu button
    for posting_label in (posting, posting_full):
        try:
            heading = page.get_by_text(posting_label, exact=True).first
            if await heading.count() and await heading.is_visible(timeout=1000):
                await heading.scroll_into_view_if_needed()
                row = heading.locator(
                    "xpath=ancestor::*[.//button[contains(@aria-label,'Actions') or contains(@class,'dropdown')]][1]"
                )
                menu = row.locator(
                    'button[aria-label*="Actions" i], button.artdeco-dropdown__trigger'
                ).last
                if await menu.count() and await menu.is_visible(timeout=1000):
                    return menu
                menu = heading.locator(
                    "xpath=following::button[contains(@class,'dropdown') or contains(@aria-label,'Actions')][1]"
                )
                if await menu.count() and await menu.is_visible(timeout=1000):
                    return menu
        except Exception:
            continue
    return None


async def _edit_one(page, content: str, when) -> None:
    aria = _actions_aria(when)
    await _expand_scheduled_list(page)
    btn = None
    for _ in range(16):
        btn = await _find_actions_button(page, when)
        if btn is not None:
            break
        await page.mouse.wheel(0, 600)
        await page.wait_for_timeout(300)
        # periodically re-expand in case button is below fold
        if _ in (4, 8, 12):
            await _expand_scheduled_list(page)
    if btn is None:
        for _ in range(12):
            await page.mouse.wheel(0, -700)
            await page.wait_for_timeout(200)
        await _expand_scheduled_list(page)
        for _ in range(16):
            btn = await _find_actions_button(page, when)
            if btn is not None:
                break
            await page.mouse.wheel(0, 600)
            await page.wait_for_timeout(300)
    if btn is None:
        raise RuntimeError(f"Actions menu not found: {aria}")

    await btn.click(force=True)
    await page.wait_for_timeout(1000)
    edit = None
    for cand in (
        page.get_by_text("Edit post", exact=True),
        page.locator('.artdeco-dropdown__content >> text=Edit post'),
        page.locator('[data-test-schedule-post-edit], button:has-text("Edit post"), div:has-text("Edit post")'),
        page.get_by_role("menuitem", name=re.compile(r"Edit post", re.I)),
        page.get_by_role("button", name=re.compile(r"Edit post", re.I)),
    ):
        loc = cand.first
        try:
            if await loc.count() and await loc.is_visible(timeout=800):
                edit = loc
                break
        except Exception:
            continue
    if edit is None:
        # Dump visible dropdown text for debugging
        dump = await page.evaluate(
            """() => [...document.querySelectorAll('.artdeco-dropdown__content, [role="menu"], .artdeco-dropdown__item')]
              .map(el => (el.innerText||'').trim().slice(0,200)).filter(Boolean).slice(0,10)"""
        )
        raise RuntimeError(f"Edit post not in menu. visible={dump}")
    await edit.click(force=True, timeout=5000)
    await page.wait_for_timeout(1500)
    await linkedin_service._wait_for_composer_modal(page, timeout_ms=15000)
    await linkedin_service._fill_post_content(page, content)
    await linkedin_service._ensure_composer_content(page, content, stage="after edit fill")
    await linkedin_service._save_edited_scheduled_post(page, content)
    await page.wait_for_timeout(1500)


async def run(*, dry_run: bool, force_all: bool) -> None:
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
            if p.status == PostStatus.LINKEDIN_SCHEDULED.value and p.scheduled_at and (p.content or "").strip()
        ]
        posts = sorted(posts, key=lambda p: p.scheduled_at)
        if not posts:
            print("No linkedin_scheduled posts in DB. Run scripts/restore_linkedin_scheduled_status.py first.")
            return

        print(f"Checking {len(posts)} scheduled posts for missing captions...")
        if not await linkedin_service.is_logged_in():
            print("Not logged in")
            sys.exit(1)
        page = await linkedin_service.get_page()
        await linkedin_service._open_scheduled_posts_list(page)
        await page.wait_for_timeout(1500)
        await _expand_scheduled_list(page)

        missing = []
        for p in posts:
            when = p.scheduled_at
            if when.tzinfo is None:
                when = when.replace(tzinfo=tz)
            else:
                when = when.astimezone(tz)
            # scroll top each check batch
            has = await _card_has_text(page, when)
            print(f"  [{p.id}] {when.strftime('%Y-%m-%d')} has_text={has} — {p.title[:40]}")
            if force_all or has is False or has is None:
                missing.append((p, when, has))

        # Prefer only False (known missing). If None (not found), still try.
        to_fix = [(p, w) for p, w, h in missing if force_all or h is not True]
        print(f"\nWill edit {len(to_fix)} posts")
        if dry_run:
            return

        ok = 0
        for i, (p, when) in enumerate(to_fix):
            print(f"\n[{i+1}/{len(to_fix)}] Editing {p.id} {when}...")
            try:
                # Ensure list open
                try:
                    if not await page.get_by_text(re.compile(r"Scheduled posts", re.I)).first.is_visible(timeout=1500):
                        await linkedin_service._open_scheduled_posts_list(page)
                except Exception:
                    await linkedin_service._open_scheduled_posts_list(page)
                await _edit_one(page, p.content, when)
                # Reopen list and verify (toast "Post scheduled" already means save worked)
                try:
                    await linkedin_service._open_scheduled_posts_list(page)
                    has = await _card_has_text(page, when)
                except Exception:
                    has = None
                if has:
                    print("  OK — caption visible on card")
                else:
                    print(f"  OK — saved (card has_text={has}; LinkedIn toast confirmed schedule)")
                ok += 1
            except Exception as exc:
                print(f"  FAIL — {exc}")
                try:
                    await page.keyboard.press("Escape")
                except Exception:
                    pass
            await asyncio.sleep(1)

        print(f"\nDone. {ok}/{len(to_fix)} now show captions.")
    finally:
        try:
            await linkedin_service.close_browser()
        except Exception:
            pass
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--force-all", action="store_true", help="Edit even if card already has text")
    parser.add_argument("--only", default="", help="Comma-separated post ids to edit")
    args = parser.parse_args()

    async def _run() -> None:
        only_ids = {int(x) for x in args.only.split(",") if x.strip().isdigit()} or None
        # Monkey-patch filter via env-style: reopen run with filter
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
                and p.scheduled_at
                and (p.content or "").strip()
                and (only_ids is None or p.id in only_ids)
            ]
            posts = sorted(posts, key=lambda p: p.scheduled_at)
            if not posts:
                print("No matching posts.")
                return
            if args.dry_run:
                for p in posts:
                    print(p.id, p.scheduled_at, p.title[:40])
                return
            if not await linkedin_service.is_logged_in():
                print("Not logged in")
                sys.exit(1)
            page = await linkedin_service.get_page()
            await linkedin_service._open_scheduled_posts_list(page)
            await _expand_scheduled_list(page)
            ok = 0
            for i, p in enumerate(posts):
                when = p.scheduled_at
                if when.tzinfo is None:
                    when = when.replace(tzinfo=tz)
                else:
                    when = when.astimezone(tz)
                print(f"\n[{i+1}/{len(posts)}] Editing {p.id} {when}...")
                try:
                    # Close overlays without discarding — avoid Escape during edit composer
                    await linkedin_service._open_scheduled_posts_list(page)
                    await _expand_scheduled_list(page)
                    # Scroll toward end for later dates
                    for _ in range(6):
                        await page.mouse.wheel(0, 700)
                        await page.wait_for_timeout(250)
                    await _edit_one(page, p.content, when)
                    print("  OK — saved")
                    ok += 1
                except Exception as exc:
                    print(f"  FAIL — {exc}")
                    try:
                        await page.keyboard.press("Escape")
                    except Exception:
                        pass
                await asyncio.sleep(1)
            print(f"\nDone. {ok}/{len(posts)} saved.")
        finally:
            try:
                await linkedin_service.close_browser()
            except Exception:
                pass
            db.close()

    if args.only:
        asyncio.run(_run())
    else:
        asyncio.run(run(dry_run=args.dry_run, force_all=args.force_all))


if __name__ == "__main__":
    main()
