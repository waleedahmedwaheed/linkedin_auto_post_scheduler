"""Open scheduled list, click first More menu, dump menu items."""

from __future__ import annotations

import asyncio
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.logging_config import setup_logging
from app.services.linkedin import linkedin_service


async def main() -> None:
    setup_logging()
    assert await linkedin_service.is_logged_in()
    page = await linkedin_service.get_page()
    await linkedin_service._open_scheduled_posts_list(page)
    await page.wait_for_timeout(1500)
    dialog = page.locator('div[role="dialog"]').filter(
        has_text=re.compile(r"Scheduled posts", re.I)
    ).first
    print("dialog visible", await dialog.is_visible())
    # All buttons in dialog
    btns = await dialog.evaluate(
        """el => [...el.querySelectorAll('button')].map(b => ({
          aria: b.getAttribute('aria-label'),
          text: (b.innerText||'').trim().slice(0,60),
          cls: (b.className||'').toString().slice(0,80)
        }))"""
    )
    for b in btns:
        print("BTN", b)
    more = dialog.locator(
        'button[aria-label*="More" i], button[aria-label*="control" i], button.artdeco-dropdown__trigger'
    )
    print("more count", await more.count())
    if await more.count():
        btn = more.first
        print("clicking", await btn.get_attribute("aria-label"))
        await btn.click(force=True)
        await page.wait_for_timeout(1500)
        items = await page.evaluate(
            """() => [...document.querySelectorAll(
              '[role="menuitem"], .artdeco-dropdown__item, .artdeco-dropdown__content li, [role="option"], ul[role="menu"] *, .artdeco-dropdown__content *'
            )].filter(el => !!(el.offsetWidth||el.offsetHeight))
              .map(el => ({
                tag: el.tagName,
                role: el.getAttribute('role'),
                text: (el.innerText||'').trim().slice(0,100),
                aria: el.getAttribute('aria-label'),
                cls: (el.className||'').toString().slice(0,60)
              }))"""
        )
        print("MENU count", len(items))
        for it in items[:40]:
            print("MENU", it)
        html = await page.evaluate(
            """() => {
              const d = document.querySelector('.artdeco-dropdown__content, [data-test-dropdown-menu], ul[role="menu"]');
              return d ? d.outerHTML.slice(0, 2000) : 'no-dropdown-html';
            }"""
        )
        print("DROPDOWN_HTML", html[:1500])
        await page.screenshot(path="logs/screenshots/scheduled_more_menu.png")
        print("screenshot logs/screenshots/scheduled_more_menu.png")
    await page.wait_for_timeout(5000)
    await linkedin_service.close_browser()


if __name__ == "__main__":
    asyncio.run(main())
