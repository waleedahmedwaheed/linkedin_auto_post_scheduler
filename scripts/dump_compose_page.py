"""Dump LinkedIn /sharing/compose page controls after Start a post."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import ensure_directories
from app.logging_config import setup_logging
from app.services.linkedin import LINKEDIN_SELECTORS, linkedin_service


JS = """() => {
  const pick = (el) => ({
    tag: el.tagName,
    type: el.getAttribute('type'),
    role: el.getAttribute('role'),
    aria: el.getAttribute('aria-label'),
    name: el.getAttribute('name'),
    id: el.id || '',
    placeholder: el.getAttribute('placeholder') || el.getAttribute('data-placeholder') || '',
    accept: el.getAttribute('accept'),
    disabled: el.disabled || el.getAttribute('aria-disabled'),
    contenteditable: el.getAttribute('contenteditable'),
    cls: (el.className || '').toString().slice(0, 180),
    text: (el.innerText || el.textContent || '').trim().slice(0, 80),
  });
  const q = (sel) => Array.from(document.querySelectorAll(sel)).slice(0, 80).map(pick);
  return {
    url: location.href,
    h2: Array.from(document.querySelectorAll('h1,h2,h3')).map(el => (el.innerText||'').trim()).slice(0, 20),
    fileInputs: q('input[type="file"]'),
    buttons: q('button'),
    textboxes: q('[role="textbox"], [contenteditable="true"], textarea, .tiptap, .ProseMirror'),
  };
}"""


async def main() -> None:
    ensure_directories()
    setup_logging()
    await linkedin_service.is_logged_in()
    page = await linkedin_service.get_page()
    await page.goto(LINKEDIN_SELECTORS["feed_url"], wait_until="domcontentloaded", timeout=60000)
    await page.wait_for_timeout(2000)
    await linkedin_service._try_click_first_visible(
        page, LINKEDIN_SELECTORS["start_post_selectors"], "start post"
    )
    await page.wait_for_timeout(4000)
    dump = await page.evaluate(JS)
    out = Path("logs/compose_page_dump.txt")
    lines = [f"url={dump['url']}", f"headings={dump['h2']!r}", "", "=== FILE INPUTS ==="]
    for n in dump["fileInputs"]:
        lines.append(repr(n))
    lines += ["", "=== TEXTBOXES ==="]
    for n in dump["textboxes"]:
        lines.append(repr(n))
    lines += ["", "=== BUTTONS ==="]
    for n in dump["buttons"]:
        lines.append(repr(n))
    out.write_text("\n".join(lines), encoding="utf-8")
    print("wrote", out.resolve())
    print("url", dump["url"])
    print("headings", dump["h2"])
    print("files", len(dump["fileInputs"]), "buttons", len(dump["buttons"]))
    await linkedin_service.close_browser()


if __name__ == "__main__":
    asyncio.run(main())
