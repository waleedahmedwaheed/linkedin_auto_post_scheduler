"""Dump schedule/clock controls on LinkedIn compose page."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import ensure_directories
from app.logging_config import setup_logging
from app.services.linkedin import LINKEDIN_SELECTORS, linkedin_service

JS = r"""() => {
  const pick = (el) => {
    if (!el) return null;
    return {
      tag: el.tagName,
      aria: el.getAttribute('aria-label'),
      title: el.getAttribute('title'),
      role: el.getAttribute('role'),
      href: el.getAttribute('href'),
      type: el.getAttribute('type'),
      disabled: !!(el.disabled || el.getAttribute('aria-disabled') === 'true'),
      cls: (el.className || '').toString().slice(0, 160),
      text: (el.innerText || '').trim().slice(0, 60),
    };
  };
  const hits = [];
  for (const el of document.querySelectorAll('button, a, [role="button"], [aria-label]')) {
    const aria = (el.getAttribute('aria-label') || '').toLowerCase();
    const title = (el.getAttribute('title') || '').toLowerCase();
    const text = (el.innerText || '').trim().toLowerCase();
    if (/schedule|clock|later|time/.test(aria + ' ' + title + ' ' + text)) {
      hits.push(pick(el));
    }
  }
  const post = Array.from(document.querySelectorAll('button')).find(b => (b.innerText||'').trim() === 'Post');
  let siblings = [];
  if (post && post.parentElement) {
    siblings = Array.from(post.parentElement.children).map(pick);
    let p = post.parentElement.parentElement;
    if (p) {
      siblings.push({parent2: Array.from(p.children).map(c => pick(c))});
    }
  }
  const svgs = Array.from(document.querySelectorAll('svg')).slice(0, 80).map(s => ({
    aria: s.getAttribute('aria-label') || s.getAttribute('data-test-icon'),
    parentAria: s.closest('button,a,[role="button"]') ? s.closest('button,a,[role="button"]').getAttribute('aria-label') : null,
    parentText: s.closest('button,a,[role="button"]') ? (s.closest('button,a,[role="button"]').innerText||'').trim().slice(0,40) : null,
    cls: (s.getAttribute('class') || '').toString().slice(0, 80),
  }));
  return { url: location.href, hits, siblings, svgs: svgs.filter(s => s.aria || s.parentAria || (s.parentText && s.parentText.length < 8)) };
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
    await page.wait_for_url("**/sharing/compose**", timeout=15000)
    await page.wait_for_timeout(2500)
    dump = await page.evaluate(JS)
    out = Path("logs/compose_schedule_dump.txt")
    out.write_text(repr(dump), encoding="utf-8")
    print("url", dump["url"])
    print("hits", dump["hits"])
    print("siblings", dump["siblings"])
    print("svgs", dump["svgs"][:40])
    await linkedin_service.close_browser()


if __name__ == "__main__":
    asyncio.run(main())
