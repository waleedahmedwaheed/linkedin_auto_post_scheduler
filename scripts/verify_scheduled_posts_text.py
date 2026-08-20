"""Dump LinkedIn scheduled posts list text to verify captions are present."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.database import SessionLocal, init_db
from app.logging_config import setup_logging
from app.services.linkedin import linkedin_service


async def main() -> None:
    setup_logging()
    init_db()
    if not await linkedin_service.is_logged_in():
        print("Not logged in")
        return
    page = await linkedin_service.get_page()
    await linkedin_service._open_scheduled_posts_list(page)
    await page.wait_for_timeout(1500)
    # Scroll to load all
    for _ in range(5):
        await page.mouse.wheel(0, 900)
        await page.wait_for_timeout(400)
    text = await page.evaluate(
        """() => {
          const dlg = [...document.querySelectorAll('[role="dialog"]')]
            .find(d => /scheduled posts/i.test(d.innerText || ''));
          return (dlg || document.body).innerText.slice(0, 8000);
        }"""
    )
    out = Path("logs/scheduled_posts_verify.txt")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    shot = Path("logs/screenshots/scheduled_posts_verify.png")
    shot.parent.mkdir(parents=True, exist_ok=True)
    await page.screenshot(path=str(shot), full_page=True)
    print(text[:2500])
    print("\n--- wrote", out, "and", shot)
    await linkedin_service.close_browser()


if __name__ == "__main__":
    asyncio.run(main())
