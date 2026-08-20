"""Open LinkedIn Schedule post modal and dump dialog controls for selector fixes."""

from __future__ import annotations

import asyncio
import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.database import SessionLocal, init_db
from app.services.linkedin import linkedin_service
from app.services.post_service import PostService, now_tz


async def main() -> None:
    init_db()
    db = SessionLocal()
    try:
        post = PostService(db).get_post(1)
        if not post or not post.image_path:
            print("Post 1 with image required")
            return

        print("Checking login...")
        logged = await linkedin_service.is_logged_in()
        print("logged_in=", logged)
        if not logged:
            print("Not logged in — complete login in browser then re-run")
            await linkedin_service.connect_linkedin()
            return

        page = await linkedin_service.get_page()
        await linkedin_service._open_image_composer(page, post.image_path)
        await linkedin_service._fill_post_content(page, "DEBUG schedule UI — discard, do not post")
        await linkedin_service._open_schedule_panel(page)
        await page.wait_for_timeout(2500)

        dlg = page.locator('div[role="dialog"]').filter(has_text="Schedule post").first
        if await dlg.count() == 0 or not await dlg.is_visible(timeout=2000):
            dlg = page.locator('div[role="dialog"]').last

        dump = await dlg.evaluate(
            """el => {
              const nodes = Array.from(el.querySelectorAll(
                'input,select,button,textarea,label,[role="combobox"],[role="listbox"],[role="option"],[contenteditable="true"]'
              ));
              return {
                text: (el.innerText || '').slice(0, 2000),
                nodes: nodes.slice(0, 120).map(n => ({
                  tag: n.tagName,
                  type: n.getAttribute('type'),
                  role: n.getAttribute('role'),
                  aria: n.getAttribute('aria-label'),
                  labelledby: n.getAttribute('aria-labelledby'),
                  name: n.getAttribute('name'),
                  id: n.id,
                  ph: n.getAttribute('placeholder'),
                  value: n.value || '',
                  text: (n.innerText || n.textContent || '').trim().slice(0, 80),
                  cls: (n.className || '').toString().slice(0, 80),
                })),
              };
            }"""
        )

        out = Path("logs/schedule_dialog_dump.txt")
        out.parent.mkdir(parents=True, exist_ok=True)
        lines = ["=== DIALOG TEXT ===", dump["text"], "", "=== NODES ==="]
        for n in dump["nodes"]:
            lines.append(
                f"{n['tag']} type={n['type']} role={n['role']} aria={n['aria']!r} "
                f"name={n['name']} id={n['id']} ph={n['ph']!r} value={n['value']!r} "
                f"text={n['text']!r} labelledby={n['labelledby']!r} cls={n['cls']!r}"
            )
        out.write_text("\n".join(lines), encoding="utf-8")

        shot = Path("logs/screenshots/schedule_ui_debug.png")
        shot.parent.mkdir(parents=True, exist_ok=True)
        await page.screenshot(path=str(shot), full_page=True)
        print("Wrote", out, "and", shot, "nodes=", len(dump["nodes"]))

        when = now_tz() + timedelta(days=1)
        when = when.replace(hour=10, minute=0, second=0, microsecond=0)
        try:
            await linkedin_service._set_schedule_datetime(page, when)
            print("datetime fill OK for", when)
            await linkedin_service._confirm_schedule(page)
            print("confirm schedule OK — CHECK LinkedIn for a DEBUG scheduled post and delete it")
        except Exception as exc:
            print("datetime/confirm FAIL:", exc)

        print("Browser open 30s — inspect Schedule modal, do not close Chromium early.")
        await page.wait_for_timeout(30000)
    finally:
        try:
            await linkedin_service.close_browser()
        except Exception:
            pass
        db.close()


if __name__ == "__main__":
    asyncio.run(main())
