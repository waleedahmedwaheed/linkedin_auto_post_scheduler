"""Dump currently open LinkedIn composer DOM so selectors can be updated."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import ensure_directories
from app.logging_config import setup_logging
from app.services.linkedin import LINKEDIN_SELECTORS, linkedin_service


JS = """() => {
  const pick = (el) => {
    if (!el) return null;
    return {
      tag: el.tagName,
      id: el.id || '',
      role: el.getAttribute('role'),
      aria: el.getAttribute('aria-label'),
      placeholder: el.getAttribute('placeholder') || el.getAttribute('data-placeholder') || '',
      contenteditable: el.getAttribute('contenteditable'),
      cls: (el.className || '').toString().slice(0, 220),
      text: (el.innerText || '').trim().slice(0, 180),
    };
  };
  const dialogs = Array.from(document.querySelectorAll('div[role="dialog"], .artdeco-modal, [class*="share"], [class*="composer"]'));
  const editors = Array.from(document.querySelectorAll(
    '[contenteditable="true"], textarea, [role="textbox"], [placeholder*="thoughts"], [data-placeholder*="thoughts"], [aria-label*="Share"], [aria-label*="post"]'
  ));
  return {
    title: document.title,
    url: location.href,
    dialogs: dialogs.slice(0, 20).map(pick),
    editors: editors.slice(0, 30).map(pick),
    createPost: pick(document.querySelector('[aria-label*="Create a post"], h2, .artdeco-modal__header')),
  };
}"""


async def main() -> None:
    ensure_directories()
    setup_logging()
    logged = await linkedin_service.is_logged_in()
    print("logged_in=", logged)
    page = await linkedin_service.get_page()
    await page.goto(LINKEDIN_SELECTORS["feed_url"], wait_until="domcontentloaded", timeout=60000)
    await page.wait_for_timeout(2500)
    clicked = await linkedin_service._try_click_first_visible(
        page, LINKEDIN_SELECTORS["start_post_selectors"], "start post"
    )
    print("clicked_start_post=", clicked)
    await page.wait_for_timeout(3000)
    dump = await page.evaluate(JS)
    out = Path("logs/composer_dom_dump.txt")
    out.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"url={dump['url']}", f"title={dump['title']}", "", "=== DIALOGS ==="]
    for d in dump["dialogs"]:
        lines.append(repr(d))
    lines += ["", "=== EDITORS ==="]
    for e in dump["editors"]:
        lines.append(repr(e))
    lines += ["", "=== HEADER ===", repr(dump["createPost"])]
    out.write_text("\n".join(lines), encoding="utf-8")
    shot = Path("logs/screenshots/composer_dom_dump.png")
    await page.screenshot(path=str(shot), full_page=False)
    print("wrote", out)
    print("shot", shot)
    await linkedin_service.close_browser()


if __name__ == "__main__":
    asyncio.run(main())
