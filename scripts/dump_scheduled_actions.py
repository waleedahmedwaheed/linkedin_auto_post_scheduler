"""List all scheduled-post Actions menu aria-labels after expanding the list."""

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
    await page.wait_for_timeout(1000)
    for i in range(6):
        btn = page.locator("button.scaffold-finite-scroll__load-button").first
        try:
            if await btn.count() and await btn.is_visible(timeout=800):
                await btn.click(force=True, timeout=5000)
                print("clicked load-more", i)
                await page.wait_for_timeout(1500)
        except Exception as exc:
            print("load-more stop", exc)
            break
        await page.mouse.wheel(0, 900)
        await page.wait_for_timeout(400)
    labels = await page.evaluate(
        """() => [...document.querySelectorAll('button[aria-label*="Actions menu for scheduled"]')]
          .map(b => b.getAttribute('aria-label'))"""
    )
    print("ACTIONS", len(labels))
    for a in labels:
        print(" ", a)
    previews = await page.evaluate(
        """() => [...document.querySelectorAll('button[aria-label*="Preview of the scheduled"]')]
          .map(b => b.innerText.trim())"""
    )
    print("PREVIEWS", previews)
    await page.screenshot(path="logs/screenshots/scheduled_all_dump.png")
    await linkedin_service.close_browser()


if __name__ == "__main__":
    asyncio.run(main())
