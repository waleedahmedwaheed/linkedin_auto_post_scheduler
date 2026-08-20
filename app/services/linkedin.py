"""LinkedIn browser automation service using Playwright."""

from __future__ import annotations

import asyncio
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from playwright.async_api import BrowserContext, Page, Playwright, async_playwright

from app.config import settings
from app.exceptions import LinkedInChallengeError, LinkedInError, LinkedInNotLoggedInError
from app.logging_config import get_logger

logger = get_logger("app.services.linkedin")

# Centralized selectors — update here when LinkedIn UI changes.
LINKEDIN_SELECTORS: dict[str, str | list[str]] = {
    "login_url": "https://www.linkedin.com/login",
    "feed_url": "https://www.linkedin.com/feed/",
    "home_indicator": 'a[href="/feed/"]',
    "global_nav_me": 'button[aria-label*="Me"], img.global-nav__me-photo',
    "start_post_selectors": [
        'button[aria-label="Start a post"]',
        'button[aria-label*="Start a post"]',
        'button[data-test-id="share-box-feed-entry__trigger"]',
        '.share-box-feed-entry__trigger',
        'button.share-box-feed-entry__trigger',
        'div.share-box-feed-entry__top-bar',
        'div[role="button"]:has-text("Start a post")',
        'button:has-text("Start a post")',
        '.share-box-feed-entry',
        '[data-placeholder="Start a post"]',
    ],
    "post_editor_selectors": [
        '.tiptap.ProseMirror[contenteditable="true"]',
        'div[role="textbox"][contenteditable="true"].tiptap',
        '.share-creation-state div[role="textbox"][contenteditable="true"]',
        '.share-creation-state .ql-editor[contenteditable="true"]',
        'div.share-creation-state__text-editor div[role="textbox"]',
        '.share-box-modal div[role="textbox"][contenteditable="true"]',
        'div[role="dialog"] div[role="textbox"][contenteditable="true"]',
        'div[role="textbox"][contenteditable="true"]',
    ],
    "post_button_selectors": [
        '.share-creation-state button.share-actions__primary-action',
        '.share-creation-state button[aria-label="Post"]',
        'button.share-actions__primary-action:not([disabled])',
        'button[aria-label="Post"]:not([disabled])',
    ],
    "schedule_open_selectors": [
        'button[aria-label*="Schedule"]',
        'button[aria-label*="schedule"]',
        '.share-creation-state button:has-text("Schedule")',
        'div[role="dialog"] button:has-text("Schedule")',
        'button.share-actions__scheduled-post-btn',
        '.share-creation-state .share-actions__schedule-button',
        'button[data-test-modal-id*="schedule"]',
    ],
    "schedule_confirm_selectors": [
        'button[aria-label="Schedule"]',
        'button:has-text("Schedule")',
        '.share-box-footer__primary-btn:has-text("Schedule")',
        'button.share-actions__primary-action:has-text("Schedule")',
        'div[role="dialog"] button.artdeco-button--primary:has-text("Schedule")',
    ],
    "composer_modal_selectors": [
        '.share-creation-state',
        '.share-box-modal',
        'div.artdeco-modal:has(div[role="textbox"])',
        'div[role="dialog"]:has(div[role="textbox"])',
        '.tiptap.ProseMirror[contenteditable="true"]',
        'div[role="textbox"][contenteditable="true"].tiptap',
        'div[role="textbox"][contenteditable="true"]',
    ],
    "feed_photo_selectors": [
        '.share-box-feed-entry__bottom-bar button:has-text("Photo")',
        '.share-box-feed-entry__detour-container button:has-text("Photo")',
        '.share-box-feed-entry button:has-text("Photo")',
        '.share-box-feed-entry__container button:has-text("Photo")',
        'div.share-box-feed-entry button[aria-label*="Photo"]',
        'div.share-box-feed-entry button[aria-label*="photo"]',
        '.share-box-feed-entry__image-detour-btn',
        'button.share-box-feed-entry__image-detour-btn',
    ],
    "composer_modal": '.share-creation-state, .share-box-modal, div[role="dialog"], .tiptap.ProseMirror',
    "image_button_selectors": [
        'button[aria-label="Photo"]',
        'button[aria-label="Add media"]',
        '.share-box-feed-entry button:has-text("Photo")',
        '.share-box-feed-entry__container button:has-text("Photo")',
        'div.share-box-feed-entry button[aria-label*="Photo"]',
        '.share-creation-state button[aria-label="Add media"]',
        '.share-creation-state button[aria-label*="Add media"]',
        '.share-creation-state button[aria-label*="Add an image"]',
        '.share-creation-state button[aria-label*="Add a photo"]',
        '.share-creation-state button[aria-label*="photo"]',
        '.share-creation-state button[aria-label*="image"]',
        '.share-creation-state button[aria-label*="Image"]',
        '.share-box-feed-entry__container button[aria-label*="Add media"]',
        '.share-box-feed-entry__container button[aria-label*="photo"]',
        '.share-creation-state .share-box-image-icon',
        '.share-box-image-icon',
        'button[data-test-id="share-media-upload"]',
        '.share-creation-state button[data-test-id*="media"]',
    ],
    "file_input_selectors": [
        '.share-box-feed-entry__container input[type="file"]',
        '.share-box-feed-entry input[type="file"]',
        '.share-creation-state input[type="file"]',
        '.share-box input[type="file"]',
        'div[role="dialog"] input[type="file"]',
        'input[type="file"][accept*="image"]',
        'input[type="file"][accept*=".png"]',
        'input[type="file"][accept*=".jpg"]',
        'input[type="file"]',
    ],
    "image_editor_next_selectors": [
        'div[role="dialog"] button:has-text("Next")',
        'button:has-text("Next")',
        '.share-creation-state button.share-box-footer__primary-btn',
        'button.share-box-footer__primary-btn[aria-label="Next"]',
        '.share-creation-state button[aria-label="Next"]',
        'button[aria-label="Next"]',
    ],
    "image_preview_selectors": [
        '.share-creation-state img[src*="blob:"]',
        '.share-creation-state img[src*="data:"]',
        '.share-creation-state .share-box-image-preview',
        '.share-creation-state .share-box-image__image',
        '.share-creation-state figure img',
        'img[src*="blob:"]',
        'img[src*="data:image"]',
    ],
    "file_input": 'input[type="file"]',
    "challenge_indicators": [
        'iframe[src*="captcha"]',
        'form[action*="checkpoint"]',
        'input[name="pin"]',
        'input[name="verificationPin"]',
        '#challenge-dialog',
        'h1:has-text("security verification")',
        'h1:has-text("Let\'s do a quick security check")',
    ],
    "logged_in_indicators": [
        'a[href="/feed/"]',
        'button[aria-label*="Me"]',
        'img.global-nav__me-photo',
        'nav.global-nav',
        '.scaffold-layout__main',
    ],
}


class LinkedInService:
    """Manages persistent Playwright browser context for LinkedIn."""

    def __init__(self) -> None:
        self._playwright: Playwright | None = None
        self._context: BrowserContext | None = None
        self._page: Page | None = None
        self._lock = asyncio.Lock()
        self._login_status: str = "unknown"

    async def _ensure_browser(self, for_login: bool = False) -> None:
        """Launch Chromium with persistent profile (caller must hold lock if needed)."""
        if self._context is not None:
            return

        logger.info("Starting Playwright browser with persistent profile")
        self._playwright = await async_playwright().start()
        self._context = await self._playwright.chromium.launch_persistent_context(
            user_data_dir=str(settings.browser_profile_dir),
            headless=settings.linkedin_headless and not for_login,
            viewport={"width": 1280, "height": 900},
            args=["--disable-blink-features=AutomationControlled"],
        )
        try:
            await self._context.grant_permissions(
                ["clipboard-read", "clipboard-write"],
                origin="https://www.linkedin.com",
            )
        except Exception:
            pass
        if self._context.pages:
            self._page = self._context.pages[0]
        else:
            self._page = await self._context.new_page()

    async def start_browser(self, for_login: bool = False) -> None:
        """Launch Chromium with persistent profile."""
        async with self._lock:
            await self._ensure_browser(for_login=for_login)

    async def get_browser(self) -> BrowserContext:
        if self._context is None:
            await self._ensure_browser()
        assert self._context is not None
        return self._context

    async def get_page(self) -> Page:
        # Recover if Chromium was closed externally
        if self._context is not None:
            try:
                _ = list(self._context.pages)
            except Exception:
                self._context = None
                self._page = None
                self._playwright = None
        if self._page is not None and self._page.is_closed():
            self._page = None
        if self._page is None:
            context = await self.get_browser()
            self._page = context.pages[0] if context.pages else await context.new_page()
        return self._page

    async def close_browser(self) -> None:
        async with self._lock:
            try:
                if self._context:
                    await self._context.close()
                if self._playwright:
                    await self._playwright.stop()
            except Exception as exc:
                logger.warning("Error closing browser: %s", exc)
            finally:
                self._context = None
                self._page = None
                self._playwright = None

    async def _take_screenshot(self, name: str) -> None:
        try:
            page = await self.get_page()
            timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
            path = settings.screenshots_dir / f"{name}_{timestamp}.png"
            settings.screenshots_dir.mkdir(parents=True, exist_ok=True)
            await page.screenshot(path=str(path), full_page=True)
            logger.info("Screenshot saved: %s", path)
        except Exception as exc:
            logger.warning("Failed to take screenshot: %s", exc)

    async def _detect_challenge(self, page: Page) -> bool:
        indicators = LINKEDIN_SELECTORS["challenge_indicators"]
        for selector in indicators:
            try:
                if await page.locator(selector).count() > 0:
                    return True
            except Exception:
                continue
        url = page.url.lower()
        challenge_keywords = ("checkpoint", "challenge", "captcha", "verification", "login")
        if any(kw in url for kw in challenge_keywords) and "/feed" not in url:
            return True
        return False

    async def is_logged_in(self) -> bool:
        """Check whether LinkedIn session is active."""
        try:
            await self.start_browser()
            page = await self.get_page()
            await page.goto(LINKEDIN_SELECTORS["feed_url"], wait_until="domcontentloaded", timeout=60000)
            await page.wait_for_timeout(2000)

            if await self._detect_challenge(page):
                self._login_status = "login_required"
                return False

            for selector in LINKEDIN_SELECTORS["logged_in_indicators"]:
                try:
                    if await page.locator(selector).first.is_visible(timeout=3000):
                        self._login_status = "connected"
                        return True
                except Exception:
                    continue

            if "/feed" in page.url and "login" not in page.url.lower():
                self._login_status = "connected"
                return True

            self._login_status = "login_required"
            return False
        except Exception as exc:
            logger.error("Error checking login status: %s", exc)
            self._login_status = "unknown"
            return False

    def get_status(self) -> str:
        return self._login_status

    async def connect_linkedin(self) -> dict[str, Any]:
        """Open LinkedIn login page for manual authentication."""
        await self.close_browser()
        await self.start_browser(for_login=True)
        page = await self.get_page()
        await page.goto(LINKEDIN_SELECTORS["login_url"], wait_until="domcontentloaded", timeout=60000)
        logger.info("LinkedIn login page opened for manual authentication")

        # Wait up to 5 minutes for user to complete login (including MFA/CAPTCHA)
        max_wait_seconds = 300
        poll_interval = 3
        elapsed = 0

        while elapsed < max_wait_seconds:
            await page.wait_for_timeout(poll_interval * 1000)
            elapsed += poll_interval

            if await self._detect_challenge(page):
                logger.info("Security challenge detected — waiting for user to complete manually")
                continue

            for selector in LINKEDIN_SELECTORS["logged_in_indicators"]:
                try:
                    if await page.locator(selector).first.is_visible(timeout=1000):
                        self._login_status = "connected"
                        await page.goto(LINKEDIN_SELECTORS["feed_url"], wait_until="domcontentloaded")
                        await self.close_browser()
                        return {"status": "connected", "message": "LinkedIn connected successfully."}
                except Exception:
                    continue

            if "/feed" in page.url:
                self._login_status = "connected"
                await self.close_browser()
                return {"status": "connected", "message": "LinkedIn connected successfully."}

        await self.close_browser()
        raise LinkedInChallengeError(
            "Login not completed within timeout.",
            "Please complete LinkedIn login manually and try again.",
        )

    async def _verify_logged_in_on_page(self, page: Page) -> bool:
        """Check login state on the current page without navigating away."""
        if await self._detect_challenge(page):
            return False
        for selector in LINKEDIN_SELECTORS["logged_in_indicators"]:
            try:
                if await page.locator(selector).first.is_visible(timeout=2000):
                    return True
            except Exception:
                continue
        return "/feed" in page.url and "login" not in page.url.lower()

    async def _try_click_first_visible(self, page: Page, selectors: list[str], label: str) -> bool:
        """Try multiple selectors; click the first visible match."""
        for selector in selectors:
            try:
                locator = page.locator(selector).first
                if await locator.count() == 0:
                    continue
                await locator.wait_for(state="visible", timeout=3000)
                await locator.scroll_into_view_if_needed()
                try:
                    await locator.click(timeout=5000)
                except Exception:
                    # React overlays sometimes block Playwright clicks — use JS click
                    await locator.evaluate("el => el.click()")
                logger.info("Clicked %s via selector: %s", label, selector)
                return True
            except Exception:
                continue

        # Text-based fallback
        for text in ("Start a post", "Start post", "Create a post"):
            try:
                locator = page.get_by_text(text, exact=False).first
                if await locator.count() == 0:
                    continue
                await locator.wait_for(state="visible", timeout=2000)
                await locator.scroll_into_view_if_needed()
                try:
                    await locator.click(timeout=5000)
                except Exception:
                    await locator.evaluate("el => el.click()")
                logger.info("Clicked %s via text: %s", label, text)
                return True
            except Exception:
                continue

        return False

    async def _wait_for_first_visible(self, page: Page, selectors: list[str], timeout_ms: int = 15000):
        """Return the first locator that becomes visible."""
        per_selector = max(2000, timeout_ms // max(len(selectors), 1))
        for selector in selectors:
            try:
                locator = page.locator(selector).first
                await locator.wait_for(state="visible", timeout=per_selector)
                return locator
            except Exception:
                continue
        raise LinkedInError(
            f"No visible element found for selectors: {selectors[:3]}...",
            "Could not find the LinkedIn post editor. LinkedIn UI may have changed.",
        )

    def _is_compose_page(self, page: Page) -> bool:
        return "/sharing/compose" in (page.url or "")

    async def _composer_editor_visible(self, page: Page) -> bool:
        editors = page.locator(
            ".tiptap.ProseMirror[contenteditable='true'], "
            "div[role='textbox'][contenteditable='true'], "
            ".ql-editor[contenteditable='true']"
        )
        try:
            n = await editors.count()
        except Exception:
            return False
        for i in range(n):
            loc = editors.nth(i)
            try:
                if await loc.is_visible(timeout=400):
                    return True
            except Exception:
                continue
        return False

    async def _is_composer_modal_open(self, page: Page) -> bool:
        if self._is_compose_page(page) and await self._composer_editor_visible(page):
            return True
        for selector in LINKEDIN_SELECTORS["composer_modal_selectors"]:
            try:
                loc = page.locator(selector).first
                if await loc.count() > 0 and await loc.is_visible(timeout=500):
                    if selector in (
                        ".tiptap.ProseMirror[contenteditable=\"true\"]",
                        'div[role="textbox"][contenteditable="true"].tiptap',
                        'div[role="textbox"][contenteditable="true"]',
                    ):
                        return True
                    editor = loc.locator(
                        'div[role="textbox"][contenteditable="true"], '
                        ".ql-editor[contenteditable=\"true\"], "
                        ".tiptap.ProseMirror[contenteditable=\"true\"]"
                    ).first
                    if await editor.count() == 0:
                        # Selector already points at the editor itself
                        return True
                    if await editor.is_visible(timeout=400):
                        return True
            except Exception:
                continue
        return False

    async def _wait_for_composer_modal(self, page: Page, timeout_ms: int = 20000) -> None:
        try:
            await page.wait_for_url("**/sharing/compose**", timeout=min(8000, timeout_ms))
        except Exception:
            pass
        deadline = time.monotonic() + timeout_ms / 1000
        while time.monotonic() < deadline:
            if await self._is_composer_modal_open(page):
                logger.info(
                    "Composer modal open: %s",
                    "sharing/compose" if self._is_compose_page(page) else "legacy modal",
                )
                return
            await page.wait_for_timeout(250)
        await self._take_screenshot("composer_modal_not_found")
        raise LinkedInError(
            "LinkedIn post composer modal did not open.",
            "Could not open LinkedIn post composer. Check logs/screenshots/.",
        )

    async def _prepare_feed_page(self, page: Page) -> None:
        await page.goto(LINKEDIN_SELECTORS["feed_url"], wait_until="domcontentloaded", timeout=60000)
        try:
            await page.wait_for_load_state("networkidle", timeout=15000)
        except Exception:
            pass
        await page.evaluate("window.scrollTo(0, 0)")
        await page.wait_for_timeout(2000)
        await self._dismiss_blocking_modals(page)

        if await self._detect_challenge(page):
            await self._take_screenshot("challenge_detected")
            raise LinkedInChallengeError(
                "LinkedIn security challenge detected.",
                "LinkedIn requires verification. Please reconnect and complete the challenge manually.",
            )

        if not await self._verify_logged_in_on_page(page):
            self._login_status = "login_required"
            raise LinkedInNotLoggedInError(
                "Not logged into LinkedIn.",
                "LinkedIn login required. Please connect your account from Settings.",
            )
        self._login_status = "connected"

    async def _open_post_composer(self, page: Page) -> None:
        await self._prepare_feed_page(page)

        if await self._is_composer_modal_open(page):
            logger.info("Post composer modal already open")
            return

        start_selectors = LINKEDIN_SELECTORS["start_post_selectors"]
        clicked = await self._try_click_first_visible(page, start_selectors, "start post")
        if not clicked:
            await self._take_screenshot("start_post_not_found")
            raise LinkedInError(
                "Could not find Start a post button.",
                "Could not open LinkedIn post composer. Check logs/screenshots/ and update selectors.",
            )

        await page.wait_for_timeout(1500)
        try:
            await page.wait_for_url("**/sharing/compose**", timeout=8000)
        except Exception:
            pass
        await self._wait_for_composer_modal(page)

    async def _composer_editor(self, page: Page):
        """Visible post body editor inside the share composer only."""
        composer = await self._composer_root(page)
        selectors = [
            '.tiptap.ProseMirror[contenteditable="true"]',
            'div[role="textbox"][contenteditable="true"]',
            '.ql-editor[contenteditable="true"]',
            'div.share-creation-state__text-editor div[role="textbox"]',
        ]
        for selector in selectors:
            loc = composer.locator(selector).first
            try:
                if await loc.count() and await loc.is_visible(timeout=3000):
                    return loc
            except Exception:
                continue
        return await self._wait_for_first_visible(page, LINKEDIN_SELECTORS["post_editor_selectors"], timeout_ms=8000)

    async def _read_editor_text(self, editor) -> str:
        try:
            text = (await editor.inner_text()).strip()
            if text:
                return text
        except Exception:
            pass
        try:
            return (await editor.evaluate("el => (el.innerText || el.textContent || '').trim()")).strip()
        except Exception:
            return ""

    async def _schedule_dialog_open(self, page: Page) -> bool:
        try:
            confirm = page.get_by_role("button", name=re.compile(r"^Confirm$", re.I)).first
            if await confirm.count() and await confirm.is_visible(timeout=400):
                return True
        except Exception:
            pass
        try:
            dlg = page.locator('div[role="dialog"]').filter(
                has_text=re.compile(r"Schedule post", re.I)
            ).first
            return bool(await dlg.count() and await dlg.is_visible(timeout=500))
        except Exception:
            return False

    async def _find_composer_editor_dom(self, page: Page):
        """Find editor in DOM even when schedule modal covers the composer."""
        for selector in (
            'div[role="dialog"] div[role="textbox"][contenteditable="true"]',
            'div[role="dialog"] .ql-editor[contenteditable="true"]',
            '.share-creation-state div[role="textbox"][contenteditable="true"]',
            '.ql-editor[contenteditable="true"]',
        ):
            loc = page.locator(selector).last
            try:
                if await loc.count():
                    return loc
            except Exception:
                continue
        raise LinkedInError(
            "Composer editor not found in DOM.",
            "Could not locate LinkedIn post editor.",
        )

    async def _restore_composer_text_js(self, page: Page, content: str) -> bool:
        """Set caption via DOM when the schedule modal blocks normal editor clicks."""
        editor = await self._find_composer_editor_dom(page)
        try:
            ok = await editor.evaluate(
                """(el, text) => {
                    el.focus();
                    try { document.execCommand('selectAll', false, null); } catch (e) {}
                    try { document.execCommand('delete', false, null); } catch (e) {}
                    let ok = false;
                    try { ok = document.execCommand('insertText', false, text); } catch (e) {}
                    if (!ok) {
                      el.textContent = text;
                    }
                    el.dispatchEvent(new InputEvent('input', {
                      bubbles: true, inputType: 'insertText', data: text
                    }));
                    return ((el.innerText || el.textContent || '').trim().length > 20);
                }""",
                content,
            )
            return bool(ok)
        except Exception as exc:
            logger.debug("JS restore composer text failed: %s", exc)
            return False

    async def _ensure_composer_content(self, page: Page, content: str, *, stage: str = "") -> None:
        """Re-fill caption if LinkedIn cleared it (common after image attach or schedule UI)."""
        content = (content or "").strip()
        if not content:
            return

        min_ok = min(40, max(1, len(content) // 4))
        probe = re.sub(r"\s+", " ", content[:80]).strip().lower()

        async def _text_ok(got: str) -> bool:
            got_norm = re.sub(r"\s+", " ", got[:120]).strip().lower()
            return len(got) >= min_ok and (
                not probe or probe[:30] in got_norm or got_norm[:30] in probe
            )

        if await self._schedule_dialog_open(page):
            try:
                editor = await self._find_composer_editor_dom(page)
                got = await self._read_editor_text(editor)
            except LinkedInError:
                got = ""
            if await _text_ok(got):
                logger.info(
                    "Composer text OK%s (%s chars, schedule modal open)",
                    f" at {stage}" if stage else "",
                    len(got),
                )
                return
            if await self._restore_composer_text_js(page, content):
                try:
                    got = await self._read_editor_text(await self._find_composer_editor_dom(page))
                except LinkedInError:
                    got = ""
                if len(got) >= min_ok:
                    logger.info(
                        "Restored composer text via JS%s (%s chars)",
                        f" at {stage}" if stage else "",
                        len(got),
                    )
                    return

        try:
            editor = await self._composer_editor(page)
            got = await self._read_editor_text(editor)
        except LinkedInError:
            logger.warning(
                "Composer not visible%s — skipping ensure until modal closes",
                f" at {stage}" if stage else "",
            )
            return

        if await _text_ok(got):
            logger.info(
                "Composer text OK%s (%s chars)",
                f" at {stage}" if stage else "",
                len(got),
            )
            return

        logger.warning(
            "Composer text lost%s (got %s chars) — restoring",
            f" at {stage}" if stage else "",
            len(got),
        )
        await self._fill_post_content(page, content)

    async def _fill_post_content(self, page: Page, content: str) -> None:
        """Insert caption into LinkedIn Quill/contenteditable — verify it stuck."""
        content = (content or "").strip()
        if not content:
            raise LinkedInError("Post content is empty.", "Cannot schedule/post without text.")

        editor = await self._composer_editor(page)
        await editor.scroll_into_view_if_needed()
        await editor.click(timeout=5000)
        await page.wait_for_timeout(200)

        # Clear existing text (editor-scoped — page.keyboard can hit wrong field during schedule flow)
        await editor.press("Control+a")
        await editor.press("Backspace")
        await page.wait_for_timeout(150)

        inserted = False
        # 1) execCommand insertText — works with Quill/contenteditable
        try:
            ok = await editor.evaluate(
                """(el, text) => {
                    el.focus();
                    try {
                      document.execCommand('selectAll', false, null);
                      const ok = document.execCommand('insertText', false, text);
                      return !!ok || ((el.innerText || '').trim().length > 20);
                    } catch (e) {
                      return false;
                    }
                }""",
                content,
            )
            inserted = bool(ok)
        except Exception as exc:
            logger.debug("execCommand insertText failed: %s", exc)

        # 2) Clipboard paste (fast + reliable for long posts)
        if not inserted or len(await self._read_editor_text(editor)) < min(40, len(content) // 4):
            try:
                await editor.click()
                await editor.press("Control+a")
                await editor.press("Backspace")
                await page.evaluate(
                    """async (text) => {
                        await navigator.clipboard.writeText(text);
                    }""",
                    content,
                )
                await editor.press("Control+v")
                await page.wait_for_timeout(400)
                inserted = True
            except Exception as exc:
                logger.debug("Clipboard paste failed: %s", exc)

        # 3) Slow keyboard fallback
        if len(await self._read_editor_text(editor)) < min(40, len(content) // 4):
            await editor.click()
            await editor.press("Control+a")
            await editor.press("Backspace")
            await editor.press_sequentially(content, delay=5)
            await page.wait_for_timeout(300)

        final = await self._read_editor_text(editor)
        # Require a meaningful chunk of the caption (LinkedIn may normalize newlines)
        probe = re.sub(r"\s+", " ", content[:80]).strip().lower()
        got = re.sub(r"\s+", " ", final[:120]).strip().lower()
        if len(final) < 40 or (probe and probe[:30] not in got and got[:30] not in probe):
            await self._take_screenshot("post_content_not_filled")
            raise LinkedInError(
                f"Post text did not stick in composer (got {len(final)} chars).",
                "Could not add post text in LinkedIn composer. Check logs/screenshots/.",
            )
        logger.info("Filled post content (%s chars)", len(final))

    async def _open_text_first_image_composer(self, page: Page, image_path: str, content: str) -> None:
        """Open composer, type caption first, then attach image (text survives better than image-first)."""
        path = Path(image_path)
        if not path.exists():
            raise LinkedInError(f"Image not found: {image_path}")

        await self._open_post_composer(page)
        await self._fill_post_content(page, content)

        composer = await self._composer_root(page)
        attached = await self._set_files_on_input(page, path)
        if not attached:
            attached = await self._attach_via_role_button(page, path)
        if not attached:
            scoped = [s for s in LINKEDIN_SELECTORS["image_button_selectors"] if "share-creation-state" in s]
            if await self._click_first_in_scope(page, scoped, "media button"):
                await page.wait_for_timeout(1000)
                attached = await self._set_files_on_input(page, path)
        if not attached:
            media_btn = composer.get_by_role(
                "button", name=re.compile(r"add media|photo|image", re.I)
            ).first
            if await media_btn.count():
                await media_btn.click(timeout=3000)
                await page.wait_for_timeout(1000)
                attached = await self._set_files_on_input(page, path)

        if not attached:
            await self._take_screenshot("text_first_image_upload_failed")
            raise LinkedInError(
                "Could not attach image after entering text.",
                "Image upload failed in LinkedIn composer.",
            )

        await page.wait_for_timeout(2000)
        await self._advance_past_image_editor(page)
        await self._wait_for_image_preview(page, timeout_ms=10000)

        # Re-fill if LinkedIn cleared the caption after image attach
        editor = await self._composer_editor(page)
        if len(await self._read_editor_text(editor)) < min(40, len(content) // 4):
            logger.warning("Caption lost after image attach — re-filling")
            await self._fill_post_content(page, content)
        else:
            logger.info("Caption preserved after image attach (%s chars)", len(await self._read_editor_text(editor)))

    async def delete_all_scheduled_posts(self, page: Page) -> int:
        """Delete every post in LinkedIn Scheduled posts list."""
        await self._open_scheduled_posts_list(page)
        deleted = 0
        for _ in range(50):
            dialog = page.locator('div[role="dialog"]').filter(
                has_text=re.compile(r"Scheduled posts", re.I)
            ).first
            menus = dialog.locator(
                'button[aria-label*="Actions menu for scheduled" i], '
                'button.artdeco-dropdown__trigger'
            )
            count = await menus.count()
            if count == 0:
                body = await dialog.inner_text(timeout=2000) if await dialog.count() else ""
                if "Posting" not in body and "at 10:" not in body and "at 11:" not in body:
                    break
                load = dialog.locator("button.scaffold-finite-scroll__load-button").first
                if await load.count() and await load.is_visible(timeout=800):
                    await load.click(force=True)
                    await page.wait_for_timeout(1200)
                    continue
                break
            try:
                await menus.first.click(force=True, timeout=4000)
                await page.wait_for_timeout(600)
                delete_item = page.get_by_text("Delete post", exact=True).first
                if await delete_item.count() == 0:
                    delete_item = page.get_by_role("menuitem", name=re.compile(r"Delete post", re.I)).first
                await delete_item.click(timeout=4000)
                await page.wait_for_timeout(600)
                confirm = page.get_by_role("button", name=re.compile(r"^Delete$", re.I)).last
                if await confirm.count() and await confirm.is_visible(timeout=2000):
                    await confirm.click(timeout=4000)
                deleted += 1
                logger.info("Deleted scheduled post #%s", deleted)
                await page.wait_for_timeout(1500)
            except Exception as exc:
                logger.warning("Delete scheduled failed: %s", exc)
                await page.keyboard.press("Escape")
                break
        return deleted

    async def _dismiss_blocking_modals(self, page: Page) -> None:
        """Close upsell/onboarding overlays — never close the post composer."""
        dismiss_selectors = [
            'button[data-test-modal-close-btn]',
            'button[aria-label="Dismiss"]',
            'button[aria-label="Close"]',
            '.artdeco-modal__dismiss',
        ]
        for selector in dismiss_selectors:
            try:
                buttons = page.locator(selector)
                count = await buttons.count()
                for i in range(count):
                    btn = buttons.nth(i)
                    if not await btn.is_visible(timeout=300):
                        continue
                    in_composer = await btn.evaluate(
                        """el => !!el.closest('.share-creation-state, .share-box-modal')
                            || (location.pathname || '').includes('/sharing/compose')"""
                    )
                    if in_composer:
                        continue
                    await btn.click(timeout=2000)
                    await page.wait_for_timeout(500)
            except Exception:
                continue

    async def _composer_root(self, page: Page, timeout_ms: int = 8000):
        """Return the topmost visible post composer (edit modal), not the feed share box."""
        deadline = time.monotonic() + timeout_ms / 1000
        while time.monotonic() < deadline:
            try:
                editor = page.locator(".tiptap.ProseMirror[contenteditable='true']").first
                if await editor.count() and await editor.is_visible(timeout=300):
                    root = editor.locator(
                        "xpath=ancestor::*[.//button[normalize-space()='Post' or normalize-space()='Schedule']][1]"
                    )
                    if await root.count() and await root.is_visible(timeout=300):
                        return root
            except Exception:
                pass
            selectors = (
                'div[role="dialog"] .share-creation-state',
                'div[role="dialog"]',
                '.share-creation-state',
                '.share-box-modal',
            )
            for selector in selectors:
                locs = page.locator(selector)
                try:
                    n = await locs.count()
                except Exception:
                    continue
                for i in range(n - 1, -1, -1):
                    loc = locs.nth(i)
                    try:
                        if not await loc.is_visible(timeout=300):
                            continue
                        ed = loc.locator(
                            'div[role="textbox"][contenteditable="true"], '
                            '.ql-editor[contenteditable="true"], '
                            ".tiptap.ProseMirror[contenteditable='true']"
                        ).first
                        if await ed.count() and await ed.is_visible(timeout=300):
                            return loc
                    except Exception:
                        continue
            await page.wait_for_timeout(250)
        raise LinkedInError(
            "LinkedIn composer modal is not open.",
            "Post composer closed before caption could be saved.",
        )

    async def _attach_via_feed_photo_button(self, page: Page, path: Path) -> bool:
        """Click the feed share-box Photo button — primary path for image posts."""
        # Hidden file input on the feed share box (no file chooser dialog)
        feed_file_inputs = page.locator(
            '.share-box-feed-entry input[type="file"], '
            '.share-box-feed-entry__container input[type="file"]'
        )
        if await feed_file_inputs.count() > 0:
            try:
                await feed_file_inputs.first.set_input_files(str(path.resolve()), timeout=5000)
                logger.info("Attached image via feed share-box file input")
                return True
            except Exception as exc:
                logger.debug("Feed file input attach failed: %s", exc)

        share_box_selectors = (
            ".share-box-feed-entry",
            ".share-box-feed-entry__container",
            ".share-box",
        )
        for box_sel in share_box_selectors:
            share_box = page.locator(box_sel).first
            if await share_box.count() == 0:
                continue
            try:
                btn = share_box.get_by_role("button", name=re.compile(r"^Photo$", re.I)).first
                if await btn.count() == 0:
                    btn = share_box.get_by_text("Photo", exact=True).first
                if await btn.count() == 0:
                    continue
                await btn.wait_for(state="visible", timeout=3000)
                await btn.scroll_into_view_if_needed()
                try:
                    async with page.expect_file_chooser(timeout=5000) as fc_info:
                        try:
                            await btn.click(timeout=3000)
                        except Exception:
                            await btn.evaluate("el => el.click()")
                    chooser = await fc_info.value
                    await chooser.set_files(str(path.resolve()))
                    logger.info("Attached image via feed Photo role button (%s)", box_sel)
                    return True
                except Exception:
                    try:
                        await btn.click(timeout=3000)
                    except Exception:
                        await btn.evaluate("el => el.click()")
                    await page.wait_for_timeout(800)
                    if await self._set_files_on_input(page, path):
                        logger.info("Attached image after feed Photo click (%s)", box_sel)
                        return True
            except Exception as exc:
                logger.debug("Feed Photo via %s failed: %s", box_sel, exc)

        for selector in LINKEDIN_SELECTORS["feed_photo_selectors"]:
            try:
                btn = page.locator(selector).first
                if await btn.count() == 0:
                    continue
                await btn.wait_for(state="visible", timeout=3000)
                await btn.scroll_into_view_if_needed()
                try:
                    async with page.expect_file_chooser(timeout=5000) as fc_info:
                        try:
                            await btn.click(timeout=3000)
                        except Exception:
                            await btn.evaluate("el => el.click()")
                    chooser = await fc_info.value
                    await chooser.set_files(str(path.resolve()))
                    logger.info("Attached image via feed Photo selector: %s", selector)
                    return True
                except Exception:
                    try:
                        await btn.click(timeout=3000)
                    except Exception:
                        await btn.evaluate("el => el.click()")
                    await page.wait_for_timeout(800)
                    if await self._set_files_on_input(page, path):
                        logger.info("Attached image after Photo selector click: %s", selector)
                        return True
            except Exception:
                continue
        return False

    async def _open_image_composer(self, page: Page, image_path: str) -> None:
        """Open composer with an image — feed Photo button first, modal fallback second."""
        path = Path(image_path)
        if not path.exists():
            raise LinkedInError(f"Image not found: {image_path}")

        await self._prepare_feed_page(page)

        if await self._attach_via_feed_photo_button(page, path):
            await page.wait_for_timeout(2000)
            await self._advance_past_image_editor(page)
            try:
                await self._wait_for_composer_modal(page, timeout_ms=25000)
            except LinkedInError:
                if await self._wait_for_image_preview(page, timeout_ms=10000):
                    logger.info("Image attached from feed; composer modal not required yet")
                else:
                    raise
            return

        logger.info("Feed Photo button unavailable — opening text composer and attaching media")
        if not await self._is_composer_modal_open(page):
            start_selectors = LINKEDIN_SELECTORS["start_post_selectors"]
            clicked = await self._try_click_first_visible(page, start_selectors, "start post")
            if not clicked:
                await self._take_screenshot("start_post_not_found")
                raise LinkedInError(
                    "Could not find Start a post or Photo button.",
                    "Could not open LinkedIn post composer for image upload.",
                )
            await page.wait_for_timeout(1500)
            await self._wait_for_composer_modal(page)

        await self._upload_image_in_modal(page, path)

    async def _upload_image_in_modal(self, page: Page, path: Path) -> None:
        """Attach image when the post composer modal is already open."""
        # Do NOT dismiss modals here — Close/Dismiss buttons can shut the composer.
        composer = await self._composer_root(page)
        await page.wait_for_timeout(500)

        attached = await self._set_files_on_input(page, path)
        if not attached:
            attached = await self._attach_via_file_chooser(page, path)
        if not attached:
            attached = await self._attach_via_role_button(page, path)
        if not attached:
            # Scope media buttons to the open composer
            scoped_selectors = [
                s for s in LINKEDIN_SELECTORS["image_button_selectors"]
                if s.startswith(".share-creation-state")
            ]
            clicked = await self._click_first_in_scope(page, scoped_selectors, "media button")
            if not clicked:
                try:
                    media_btn = composer.get_by_role(
                        "button", name=re.compile(r"add media|photo|image", re.I)
                    ).first
                    if await media_btn.count() > 0:
                        await media_btn.click(timeout=3000)
                        clicked = True
                except Exception:
                    pass
            if clicked:
                await page.wait_for_timeout(1000)
                attached = await self._set_files_on_input(page, path)

        if not attached:
            await self._take_screenshot("image_upload_not_found")
            raise LinkedInError(
                "Could not find image upload control on LinkedIn.",
                "Could not attach image in LinkedIn composer. Check logs/screenshots/.",
            )

        await page.wait_for_timeout(2000)
        await self._advance_past_image_editor(page)

        if not await self._wait_for_image_preview(page):
            logger.warning("Image preview not detected; continuing after upload attempt")
            await page.wait_for_timeout(2000)

        await page.wait_for_timeout(1000)

    async def _click_first_in_scope(self, page: Page, selectors: list[str], label: str) -> bool:
        for selector in selectors:
            try:
                locator = page.locator(selector).first
                if await locator.count() == 0:
                    continue
                await locator.wait_for(state="visible", timeout=2000)
                await locator.scroll_into_view_if_needed()
                try:
                    await locator.click(timeout=3000)
                except Exception:
                    await locator.evaluate("el => el.click()")
                logger.info("Clicked %s via selector: %s", label, selector)
                return True
            except Exception:
                continue
        return False

    async def _set_files_on_input(self, page: Page, path: Path) -> bool:
        """Attach image via hidden file inputs inside the composer."""
        for selector in LINKEDIN_SELECTORS["file_input_selectors"]:
            try:
                locator = page.locator(selector)
                count = await locator.count()
                if count == 0:
                    continue
                for i in range(count):
                    candidate = locator.nth(i)
                    try:
                        await candidate.set_input_files(str(path.resolve()), timeout=5000)
                        logger.info("Attached image via file input: %s (index %s)", selector, i)
                        return True
                    except Exception:
                        continue
            except Exception:
                continue
        return False

    async def _attach_via_file_chooser(self, page: Page, path: Path) -> bool:
        """Click media button and intercept the native file chooser."""
        for selector in LINKEDIN_SELECTORS["image_button_selectors"]:
            try:
                btn = page.locator(selector).first
                if await btn.count() == 0:
                    continue
                await btn.wait_for(state="visible", timeout=2000)
                await btn.scroll_into_view_if_needed()
                async with page.expect_file_chooser(timeout=5000) as fc_info:
                    try:
                        await btn.click(timeout=3000)
                    except Exception:
                        await btn.evaluate("el => el.click()")
                chooser = await fc_info.value
                await chooser.set_files(str(path.resolve()))
                logger.info("Attached image via file chooser: %s", selector)
                return True
            except Exception:
                continue
        return False

    async def _image_editor_heading(self, page: Page):
        return page.get_by_role("heading", name=re.compile(r"^Editor$", re.I)).first

    async def _is_image_editor_open(self, page: Page) -> bool:
        heading = await self._image_editor_heading(page)
        try:
            return bool(await heading.count() and await heading.is_visible(timeout=400))
        except Exception:
            return False

    async def _advance_past_image_editor(self, page: Page) -> None:
        """LinkedIn opens a crop/edit overlay after image upload — click Next, never Close."""
        await page.wait_for_timeout(800)
        heading = await self._image_editor_heading(page)
        editor_open = False
        try:
            editor_open = await heading.count() > 0 and await heading.is_visible(timeout=2500)
        except Exception:
            editor_open = False

        next_candidates = [
            page.get_by_role("button", name=re.compile(r"^Next$", re.I)).last,
            page.locator('div[role="dialog"] button:has-text("Next")').last,
        ]
        if editor_open:
            for btn in next_candidates:
                try:
                    if await btn.count() == 0 or not await btn.is_visible(timeout=1500):
                        continue
                    for _ in range(24):
                        if await btn.is_enabled():
                            break
                        await page.wait_for_timeout(250)
                    await btn.click(timeout=5000)
                    logger.info("Clicked image Editor Next (not Close)")
                    try:
                        await heading.wait_for(state="hidden", timeout=15000)
                    except Exception:
                        pass
                    await page.wait_for_timeout(1000)
                    return
                except Exception as exc:
                    logger.debug("Image Editor Next click failed: %s", exc)

        for selector in LINKEDIN_SELECTORS["image_editor_next_selectors"]:
            try:
                btn = page.locator(selector).last
                if await btn.count() == 0:
                    continue
                await btn.wait_for(state="visible", timeout=4000)
                if not await btn.is_enabled():
                    continue
                label = (await btn.get_attribute("aria-label") or await btn.inner_text() or "").strip().lower()
                if label in {"close", "dismiss", "back", "cancel"}:
                    continue
                try:
                    await btn.click(timeout=3000)
                except Exception:
                    await btn.evaluate("el => el.click()")
                logger.info("Advanced past image editor via: %s", selector)
                await page.wait_for_timeout(1500)
                return
            except Exception:
                continue

    async def _wait_for_image_preview(self, page: Page, timeout_ms: int = 20000) -> bool:
        """Wait until LinkedIn shows the uploaded image preview in the composer."""
        elapsed = 0
        step = 500
        while elapsed < timeout_ms:
            for selector in LINKEDIN_SELECTORS["image_preview_selectors"]:
                try:
                    loc = page.locator(selector).first
                    if await loc.count() > 0 and await loc.is_visible(timeout=300):
                        logger.info("Image preview visible: %s", selector)
                        return True
                except Exception:
                    continue
            await page.wait_for_timeout(step)
            elapsed += step
        return False

    async def _attach_via_role_button(self, page: Page, path: Path) -> bool:
        """Use accessibility role/name — stable when CSS classes change."""
        patterns = [
            re.compile(r"^Photo$", re.I),
            re.compile(r"add media", re.I),
            re.compile(r"add (a )?photo", re.I),
            re.compile(r"add (an )?image", re.I),
        ]
        scopes = [page.locator(".share-box-feed-entry").first]
        try:
            scopes.insert(0, await self._composer_root(page))
        except LinkedInError:
            pass

        for scope in scopes:
            for pattern in patterns:
                try:
                    btn = scope.get_by_role("button", name=pattern).first
                    if await btn.count() == 0:
                        continue
                    await btn.wait_for(state="visible", timeout=2000)
                    async with page.expect_file_chooser(timeout=5000) as fc_info:
                        try:
                            await btn.click(timeout=3000)
                        except Exception:
                            await btn.evaluate("el => el.click()")
                    chooser = await fc_info.value
                    await chooser.set_files(str(path.resolve()))
                    logger.info("Attached image via role button: %s", pattern.pattern)
                    return True
                except Exception:
                    continue
        return False

    async def _upload_image(self, page: Page, image_path: str) -> None:
        """Legacy entry — delegates to feed Photo flow or modal attach."""
        await self._open_image_composer(page, image_path)

    async def _click_post_button(self, page: Page) -> None:
        post_selectors = LINKEDIN_SELECTORS["post_button_selectors"]
        post_btn = await self._wait_for_first_visible(page, post_selectors, timeout_ms=15000)

        for _ in range(30):
            if await post_btn.is_enabled():
                break
            await page.wait_for_timeout(500)

        try:
            await post_btn.click(timeout=5000)
        except Exception:
            await post_btn.evaluate("el => el.click()")

        # Wait for composer modal to close
        try:
            modal = page.locator(LINKEDIN_SELECTORS["composer_modal"]).first
            await modal.wait_for(state="hidden", timeout=15000)
        except Exception:
            await page.wait_for_timeout(5000)

    async def _capture_post_url(self, page: Page) -> str | None:
        """Attempt to capture the URL of the newly published post."""
        try:
            activity_link = page.locator('a[href*="/feed/update/"], a[href*="activity"]').first
            if await activity_link.count() > 0:
                href = await activity_link.get_attribute("href")
                if href:
                    if href.startswith("http"):
                        return href
                    return f"https://www.linkedin.com{href}"
        except Exception as exc:
            logger.debug("Could not capture post URL: %s", exc)
        return None

    async def publish_text_post(self, content: str) -> str | None:
        """Publish a text-only post to LinkedIn."""
        async with self._lock:
            try:
                await self._ensure_browser()
                page = await self.get_page()
                await self._open_post_composer(page)
                await self._fill_post_content(page, content)
                await self._click_post_button(page)
                url = await self._capture_post_url(page)
                logger.info("Text post published successfully")
                return url
            except (LinkedInError, LinkedInNotLoggedInError, LinkedInChallengeError):
                raise
            except Exception as exc:
                await self._take_screenshot("publish_text_error")
                logger.exception("Failed to publish text post")
                raise LinkedInError(str(exc), "Failed to publish post to LinkedIn. Please try again.") from exc

    async def publish_image_post(self, content: str, image_path: str) -> str | None:
        """Publish a post with an image to LinkedIn."""
        async with self._lock:
            try:
                await self._ensure_browser()
                page = await self.get_page()
                await self._open_image_composer(page, image_path)
                await self._fill_post_content(page, content)
                await self._click_post_button(page)
                url = await self._capture_post_url(page)
                logger.info("Image post published successfully")
                return url
            except (LinkedInError, LinkedInNotLoggedInError, LinkedInChallengeError):
                raise
            except Exception as exc:
                await self._take_screenshot("publish_image_error")
                logger.exception("Failed to publish image post")
                raise LinkedInError(str(exc), "Failed to publish post to LinkedIn. Please try again.") from exc

    async def _open_schedule_panel(self, page: Page) -> None:
        """Open LinkedIn's native Schedule-for-later UI from the composer."""
        # Image Editor overlay (Next/Back) must be finished first — never click its Close.
        if await self._is_image_editor_open(page):
            logger.info("Image Editor still open before schedule — clicking Next")
            await self._advance_past_image_editor(page)

        # New compose page: clock control is the sibling before the Post button (badge = queued count)
        try:
            post_btn = page.get_by_role("button", name=re.compile(r"^Post$")).last
            if await post_btn.count() and await post_btn.is_visible(timeout=2000):
                clock = post_btn.locator("xpath=preceding-sibling::*[1]")
                if await clock.count() and await clock.is_visible(timeout=1500):
                    await clock.click(timeout=4000)
                    await page.wait_for_timeout(1200)
                    logger.info("Opened schedule panel via Post preceding sibling")
                    return
        except Exception as exc:
            logger.debug("Compose-page clock sibling click failed: %s", exc)

        # Often a clock icon / Schedule control next to the Post button
        for selector in LINKEDIN_SELECTORS["schedule_open_selectors"]:
            try:
                loc = page.locator(selector).first
                if await loc.count() == 0:
                    continue
                if not await loc.is_visible(timeout=1500):
                    continue
                await loc.click(timeout=4000)
                await page.wait_for_timeout(1200)
                logger.info("Opened schedule panel via %s", selector)
                return
            except Exception:
                continue

        # Fallback: dropdown caret beside Post, then Schedule menu item
        try:
            caret = page.locator(
                '.share-creation-state button.share-actions__primary-action + button,'
                '.share-creation-state .share-actions button[aria-label*="More"],'
                '.share-creation-state button[aria-label*="Open schedule"]'
            ).first
            if await caret.count() > 0 and await caret.is_visible(timeout=2000):
                await caret.click(timeout=3000)
                await page.wait_for_timeout(800)
                item = page.get_by_role("menuitem", name=re.compile(r"schedule", re.I)).first
                if await item.count() == 0:
                    item = page.locator('[role="menuitem"]:has-text("Schedule"), button:has-text("Schedule for later")').first
                await item.click(timeout=4000)
                await page.wait_for_timeout(1200)
                logger.info("Opened schedule panel via Post dropdown")
                return
        except Exception as exc:
            logger.debug("Schedule dropdown fallback failed: %s", exc)

        await self._take_screenshot("schedule_panel_not_found")
        raise LinkedInError(
            "Could not open LinkedIn Schedule UI.",
            "LinkedIn Schedule control not found. Update selectors or schedule manually.",
        )

    async def _schedule_dialog(self, page: Page):
        """Prefer the Schedule post dialog; new compose UI may use a panel without role=dialog."""
        candidates = [
            page.locator('div[role="dialog"]').filter(has_text=re.compile(r"Schedule post", re.I)),
            page.locator('div[role="dialog"]').filter(has_text=re.compile(r"Schedule", re.I)),
            page.get_by_role("dialog").filter(has_text=re.compile(r"Date|Time", re.I)),
            page.locator('div[role="dialog"]'),
        ]
        for cand in candidates:
            try:
                loc = cand.first
                if await loc.count() and await loc.is_visible(timeout=800):
                    return loc
            except Exception:
                continue
        return page.locator("body")

    async def _first_visible_locator(self, locators, timeout_ms: int = 800):
        for loc in locators:
            try:
                el = loc.first
                if await el.count() == 0:
                    continue
                if await el.is_visible(timeout=timeout_ms):
                    return el
            except Exception:
                continue
        return None

    async def _type_into_control(self, loc, value: str) -> bool:
        """Clear + type into input/combobox (LinkedIn often rejects fill())."""
        try:
            await loc.click(timeout=3000)
            await loc.press("Control+a")
            await loc.press("Backspace")
            try:
                await loc.fill(value, timeout=2000)
            except Exception:
                await loc.press_sequentially(value, delay=40)
            # Do not Tab — focus can jump to the composer and the next keystroke clears caption
            try:
                await loc.evaluate("el => el.blur()")
            except Exception:
                pass
            return True
        except Exception as exc:
            logger.debug("type_into_control failed for %r: %s", value, exc)
            return False

    async def _fill_labeled_input(self, page: Page, label: str, value: str) -> bool:
        """Fill an input/combobox by accessible label (LinkedIn Schedule post modal)."""
        dialog = await self._schedule_dialog(page)
        candidates = [
            dialog.get_by_label(re.compile(rf"^{label}$", re.I)),
            dialog.get_by_role("textbox", name=re.compile(rf"^{label}$", re.I)),
            dialog.get_by_role("combobox", name=re.compile(rf"^{label}$", re.I)),
            dialog.locator(
                f'label:has-text("{label}") + input, '
                f'label:has-text("{label}") input, '
                f'input[aria-label="{label}"], '
                f'[role="combobox"][aria-label="{label}"]'
            ),
            page.get_by_label(re.compile(rf"^{label}$", re.I)),
        ]
        for cand in candidates:
            try:
                loc = cand.first
                if await loc.count() == 0:
                    continue
                if not await loc.is_visible(timeout=1500):
                    continue
                if await self._type_into_control(loc, value):
                    await page.wait_for_timeout(400)
                    logger.info("Filled schedule field %s=%s", label, value)
                    return True
            except Exception as exc:
                logger.debug("Labeled fill failed for %s: %s", label, exc)
                continue
        return False

    async def _fill_time_field(self, page: Page, when: datetime) -> bool:
        """Set schedule time — LinkedIn uses text input or time listbox."""
        time_str = when.strftime("%I:%M %p").lstrip("0")
        alt_times = [
            time_str,
            when.strftime("%I:%M %p"),  # 10:00 AM with leading space stripped only on hour
            when.strftime("%H:%M"),  # 10:00
            f"{when.hour % 12 or 12}:00 {'AM' if when.hour < 12 else 'PM'}",
        ]
        # unique preserve order
        seen: set[str] = set()
        variants = []
        for t in alt_times:
            t = t.strip()
            if t and t not in seen:
                seen.add(t)
                variants.append(t)

        for value in variants:
            if await self._fill_labeled_input(page, "Time", value):
                return True

        dialog = await self._schedule_dialog(page)
        selectors = (
            'input[aria-label="Time"]',
            'input[aria-label*="Time" i]',
            'input[name="time"]',
            'input[placeholder*="Time" i]',
            '[role="combobox"][aria-label*="Time" i]',
            'input[type="time"]',
        )
        for selector in selectors:
            for value in variants:
                try:
                    loc = dialog.locator(selector).first
                    if await loc.count() == 0 or not await loc.is_visible(timeout=800):
                        continue
                    if await self._type_into_control(loc, value):
                        # If a listbox opens, click matching option
                        try:
                            opt = page.get_by_role(
                                "option", name=re.compile(re.escape(value), re.I)
                            ).first
                            if await opt.count() and await opt.is_visible(timeout=800):
                                await opt.click(timeout=2000)
                        except Exception:
                            pass
                        logger.info("Filled time via %s = %s", selector, value)
                        return True
                except Exception:
                    continue

        # Open time dropdown and pick closest :00 option
        try:
            trigger = dialog.locator(
                'button[aria-label*="Time" i], '
                '[aria-label="Time"], '
                'label:has-text("Time")'
            ).first
            if await trigger.count() and await trigger.is_visible(timeout=1000):
                await trigger.click(timeout=2000)
                await page.wait_for_timeout(500)
                for value in variants:
                    opt = page.get_by_role(
                        "option", name=re.compile(rf"^{re.escape(value)}$", re.I)
                    ).first
                    if await opt.count() == 0:
                        opt = page.locator(
                            f'[role="option"]:has-text("{value}"), '
                            f'li:has-text("{value}")'
                        ).first
                    if await opt.count() and await opt.is_visible(timeout=800):
                        await opt.click(timeout=2000)
                        logger.info("Selected time option %s", value)
                        return True
        except Exception as exc:
            logger.debug("Time dropdown select failed: %s", exc)

        return False

    async def _input_after_label(self, page: Page, label: str):
        """Find the input tied to Date* / Time* labels on the new compose schedule panel."""
        return await self._first_visible_locator(
            [
                page.get_by_label(re.compile(rf"^{re.escape(label)}", re.I)),
                page.locator(f'label:has-text("{label}")').locator("xpath=following::input[1]"),
                page.locator(f'label:has-text("{label}*")').locator("xpath=following::input[1]"),
            ],
            timeout_ms=800,
        )

    async def _pick_schedule_date(self, page: Page, when: datetime) -> bool:
        """Set date via Date* text field, then calendar fallback."""
        date_str = f"{when.month}/{when.day}/{when.year}"
        day_label = when.strftime("%A, %B ") + f"{when.day}, {when.year}"

        date_input = await self._input_after_label(page, "Date")
        if date_input is None:
            date_input = await self._first_visible_locator(
                [
                    page.locator('input[value*="/2026"]'),
                    page.locator('#share-post__scheduled-date'),
                    page.locator('input[name="artdeco-date"]'),
                    page.locator('input[aria-label="Date"]'),
                ],
                timeout_ms=600,
            )
        if date_input is not None and await self._type_into_control(date_input, date_str):
            logger.info("Typed schedule date %s", date_str)
            return True

        cal_btn = await self._first_visible_locator(
            [page.get_by_role("button", name=re.compile(r"Embedded calendar", re.I))],
            timeout_ms=500,
        )
        if cal_btn is not None:
            try:
                await cal_btn.click(timeout=2500)
                await page.wait_for_timeout(400)
            except Exception:
                pass

        dialog = await self._schedule_dialog(page)
        for root in (dialog, page):
            for pattern in (
                re.compile(re.escape(day_label), re.I),
                re.compile(rf"{when.strftime('%B')} {when.day}, {when.year}", re.I),
            ):
                try:
                    day_btn = root.get_by_role("button", name=pattern).first
                    if await day_btn.count() and await day_btn.is_visible(timeout=800):
                        await day_btn.click(timeout=3000)
                        logger.info("Picked schedule date via calendar: %s", day_label)
                        return True
                except Exception:
                    continue

        return await self._fill_labeled_input(page, "Date", date_str)

    async def _pick_schedule_time(self, page: Page, when: datetime) -> bool:
        """Set time — never wait on missing old selectors (new compose UI changed)."""
        minute = when.minute - (when.minute % 15)
        hour = when.hour
        time_str = f"{hour % 12 or 12}:{minute:02d} {'AM' if hour < 12 else 'PM'}"
        logger.info("Setting LinkedIn schedule time to %s", time_str)

        async def _click_time_option() -> bool:
            try:
                opt = page.get_by_role("option", name=re.compile(rf"^{re.escape(time_str)}$", re.I)).first
                if await opt.count() == 0:
                    opt = page.locator(
                        f'[role="option"]:text-is("{time_str}"), '
                        f'li:text-is("{time_str}"), '
                        f'button:text-is("{time_str}")'
                    ).first
                if await opt.count() and await opt.is_visible(timeout=800):
                    await opt.click(timeout=3000)
                    logger.info("Selected time option %s", time_str)
                    return True
            except Exception:
                pass
            return False

        time_input = await self._input_after_label(page, "Time")
        if time_input is None:
            time_input = await self._first_visible_locator(
                [
                    page.locator('input[value*="AM"], input[value*="PM"]'),
                    page.locator("#share-post__scheduled-time"),
                    page.get_by_role("combobox", name=re.compile(r"^Time", re.I)),
                    page.get_by_label(re.compile(r"^Time", re.I)),
                    page.locator('input[name="timepicker"]'),
                    page.locator('input[aria-label="Time"]'),
                    page.locator('input[type="time"]'),
                ],
                timeout_ms=600,
            )

        if time_input is not None:
            try:
                if await self._type_into_control(time_input, time_str):
                    await page.wait_for_timeout(400)
                    await _click_time_option()
                    logger.info("Typed schedule time: %s", time_str)
                    return True
            except Exception as exc:
                logger.debug("Time type failed: %s", exc)

        picker = await self._first_visible_locator(
            [
                page.get_by_role("button", name=re.compile(r"Open time picker", re.I)),
                page.locator('button[aria-label="Open time picker"]'),
                page.locator('button[aria-label="Expand timepicker"]'),
            ],
            timeout_ms=400,
        )
        if picker is not None:
            try:
                await picker.click(timeout=2500)
                await page.wait_for_timeout(500)
                if await _click_time_option():
                    return True
            except Exception as exc:
                logger.debug("Open time picker failed: %s", exc)

        # Expand clock / time list if present
        expand = await self._first_visible_locator(
            [
                page.locator('button[aria-label="Expand timepicker"]'),
                page.locator("button.timepicker__clock-btn"),
                page.locator('button[aria-label*="Expand time" i]'),
            ],
            timeout_ms=400,
        )
        if expand is not None:
            try:
                await expand.click(timeout=2500)
                await page.wait_for_timeout(500)
                if await _click_time_option():
                    return True
            except Exception as exc:
                logger.debug("Time expand click failed: %s", exc)

        if time_input is not None:
            try:
                await time_input.click(timeout=2500)
                await page.wait_for_timeout(400)
                if await _click_time_option():
                    return True
            except Exception as exc:
                logger.debug("Time input click failed: %s", exc)
            try:
                if await self._type_into_control(time_input, time_str):
                    await page.wait_for_timeout(400)
                    if await _click_time_option():
                        return True
                    logger.info("Typed schedule time: %s", time_str)
                    return True
            except Exception as exc:
                logger.debug("Time type failed: %s", exc)

        # Click the Time label, then pick a slot
        try:
            label = page.get_by_text(re.compile(r"^Time$", re.I)).first
            if await label.count() and await label.is_visible(timeout=600):
                await label.click(timeout=2000)
                await page.wait_for_timeout(400)
                if await _click_time_option():
                    return True
        except Exception:
            pass

        return await self._fill_time_field(page, when)

    async def _dump_schedule_controls(self, page: Page) -> None:
        try:
            dump = await page.evaluate(
                """() => Array.from(document.querySelectorAll(
                    'input,select,button,textarea,label,[role="combobox"],[role="listbox"],[role="option"],[role="dialog"]'
                )).slice(0, 140).map(n => ({
                    tag: n.tagName,
                    type: n.getAttribute('type'),
                    role: n.getAttribute('role'),
                    aria: n.getAttribute('aria-label'),
                    name: n.getAttribute('name'),
                    id: n.id || '',
                    ph: n.getAttribute('placeholder'),
                    value: n.value || '',
                    text: (n.innerText || n.textContent || '').trim().slice(0, 80),
                }))"""
            )
            out = Path("logs/schedule_dialog_dump.txt")
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text("\n".join(str(x) for x in dump), encoding="utf-8")
            logger.info("Wrote schedule controls dump (%s nodes)", len(dump))
        except Exception as exc:
            logger.debug("Schedule dump failed: %s", exc)
        await self._take_screenshot("schedule_datetime_panel")

    async def _set_schedule_datetime(self, page: Page, when: datetime) -> None:
        """Fill LinkedIn Schedule post modal — Date like 8/10/2026, Time like 10:00 AM."""
        try:
            await page.get_by_text(re.compile(r"Schedule post|Schedule", re.I)).first.wait_for(
                state="visible", timeout=8000
            )
        except Exception:
            pass
        await page.wait_for_timeout(600)
        await self._dump_schedule_controls(page)

        filled_date = await self._pick_schedule_date(page, when)
        filled_time = await self._pick_schedule_time(page, when)

        if not filled_date or not filled_time:
            await self._dump_schedule_controls(page)
            raise LinkedInError(
                f"Could not set schedule datetime (date={filled_date}, time={filled_time}).",
                "LinkedIn schedule date/time fields not found. Check logs/screenshots/.",
            )
        await self._dismiss_datetime_overlays(page)

    async def _dismiss_datetime_overlays(self, page: Page) -> None:
        """Close the time dropdown so Confirm is visible and clickable."""
        try:
            opt = page.get_by_role("option").filter(
                has_text=re.compile(r"\d{1,2}:\d{2}\s*[AP]M", re.I)
            ).first
            if await opt.count() and await opt.is_visible(timeout=400):
                await opt.click(timeout=2000)
                await page.wait_for_timeout(300)
        except Exception:
            pass
        for loc in (
            page.get_by_text(re.compile(r"Post will appear on", re.I)),
            page.get_by_text(re.compile(r"Posting at", re.I)),
            page.locator("label").filter(has_text=re.compile(r"^Date", re.I)),
        ):
            try:
                el = loc.first
                if await el.count() and await el.is_visible(timeout=400):
                    await el.click(timeout=1500)
                    await page.wait_for_timeout(400)
                    break
            except Exception:
                continue

    async def _click_schedule_confirm_button(self, page: Page) -> bool:
        await self._dismiss_datetime_overlays(page)
        locators = [
            page.get_by_role("button", name=re.compile(r"^Confirm$", re.I)),
            page.locator("button").filter(has_text=re.compile(r"^Confirm$", re.I)),
        ]
        for loc in locators:
            try:
                n = await loc.count()
            except Exception:
                continue
            for i in range(n):
                btn = loc.nth(i)
                try:
                    label = re.sub(r"\s+", " ", (await btn.inner_text() or "").strip())
                    if label.lower() != "confirm":
                        continue
                    for _ in range(20):
                        if await btn.is_enabled():
                            break
                        await page.wait_for_timeout(150)
                    try:
                        await btn.click(timeout=4000)
                    except Exception:
                        await btn.click(timeout=4000, force=True)
                    await page.wait_for_timeout(1200)
                    logger.info("Clicked schedule Confirm")
                    try:
                        await btn.wait_for(state="hidden", timeout=8000)
                    except Exception:
                        pass
                    return True
                except Exception as exc:
                    logger.debug("Confirm candidate failed: %s", exc)
        return False

    def _is_exact_schedule_label(self, text: str) -> bool:
        label = re.sub(r"\s+", " ", (text or "").strip()).lower()
        return label == "schedule"

    async def _wait_post_scheduled_toast(self, page: Page, timeout_ms: int = 8000) -> bool:
        toast = page.get_by_text(re.compile(r"Post scheduled", re.I)).first
        try:
            await toast.wait_for(state="visible", timeout=timeout_ms)
            logger.info("Saw Post scheduled toast")
            return True
        except Exception:
            return False

    async def _wait_datetime_panel_closed(self, page: Page) -> None:
        try:
            confirm = page.get_by_role("button", name=re.compile(r"^Confirm$", re.I)).first
            await confirm.wait_for(state="hidden", timeout=8000)
        except Exception:
            pass
        try:
            date_star = page.get_by_text(re.compile(r"^Date\*", re.I)).first
            await date_star.wait_for(state="hidden", timeout=5000)
        except Exception:
            pass
        try:
            await page.get_by_text(re.compile(r"Posting at .+\d{1,2}:\d{2}", re.I)).first.wait_for(
                state="visible", timeout=8000
            )
            logger.info("Composer shows Posting at datetime")
        except Exception:
            pass
        await page.wait_for_timeout(800)

    def _schedule_submit_label_ok(self, text: str, aria: str = "") -> bool:
        label = re.sub(r"\s+", " ", (text or "").strip()).lower()
        aria_l = re.sub(r"\s+", " ", (aria or "").strip()).lower()
        if "schedule post" in label or label.startswith("scheduled"):
            return False
        if "schedule post" in aria_l or aria_l.startswith("scheduled"):
            return False
        return label in ("", "schedule", "c") or aria_l == "schedule" or label == "schedule"

    async def _click_final_schedule_submit(self, page: Page) -> bool:
        """Click the composer footer Schedule button — never 'Schedule post' or 'Scheduled (n)'."""
        await self._wait_datetime_panel_closed(page)
        locators = [
            page.get_by_role("button", name=re.compile(r"^Schedule$", re.I)),
            page.locator("button.artdeco-button--primary").filter(
                has_text=re.compile(r"^Schedule$", re.I)
            ),
            page.locator("button").filter(has_text=re.compile(r"^Schedule$", re.I)),
        ]
        for loc in locators:
            try:
                n = await loc.count()
            except Exception:
                continue
            for i in range(n - 1, -1, -1):
                btn = loc.nth(i)
                try:
                    if not await btn.is_visible(timeout=800):
                        continue
                    aria = await btn.get_attribute("aria-label") or ""
                    if not self._schedule_submit_label_ok(await btn.inner_text(), aria):
                        continue
                    await btn.click(timeout=5000)
                    await page.wait_for_timeout(1200)
                    logger.info("Clicked final Schedule submit")
                    return True
                except Exception as exc:
                    logger.debug("Final Schedule candidate failed: %s", exc)
        # Clock (badge) then the primary action to its right
        try:
            posting = page.get_by_text(re.compile(r"Posting at", re.I)).first
            if await posting.count() and await posting.is_visible(timeout=1000):
                clock = page.locator("xpath=//button[.//*[@aria-hidden='true']][contains(@class,'')]")
                # Prefer: any visible primary next to the numbered badge clock
                badge_clock = page.locator("button").filter(has_text=re.compile(r"^\d+$")).last
                if await badge_clock.count() and await badge_clock.is_visible(timeout=800):
                    sibling = badge_clock.locator("xpath=following-sibling::*[1]")
                    if await sibling.count() and await sibling.is_visible(timeout=800):
                        await sibling.click(timeout=5000)
                        await page.wait_for_timeout(1200)
                        logger.info("Clicked clock following-sibling primary action")
                        return True
        except Exception as exc:
            logger.debug("Clock sibling submit failed: %s", exc)
        try:
            return await self._click_composer_schedule_button(page)
        except Exception as exc:
            logger.debug("Composer Schedule fallback failed: %s", exc)
            return False

    async def _submit_scheduled_post(self, page: Page) -> None:
        """After date/time Confirm, LinkedIn still requires the blue Schedule click."""
        if await self._wait_post_scheduled_toast(page, timeout_ms=1500):
            return
        await self._wait_datetime_panel_closed(page)
        await self._dump_schedule_controls(page)
        if not await self._click_final_schedule_submit(page):
            await self._dump_schedule_controls(page)
            await self._take_screenshot("schedule_submit_missing")
            raise LinkedInError(
                "Date/time was set, but the final Schedule button was not clicked.",
                "LinkedIn did not queue the post. Confirm only saves the time; Schedule submits it.",
            )
        if await self._wait_post_scheduled_toast(page, timeout_ms=10000):
            return
        try:
            if "/sharing/compose" not in (page.url or "") and not await self._is_composer_modal_open(page):
                logger.info("Composer closed after Schedule submit")
                return
        except Exception:
            pass
        await self._take_screenshot("schedule_submit_no_toast")
        raise LinkedInError(
            "Schedule was clicked but LinkedIn did not confirm the post was queued.",
            "No 'Post scheduled' toast. Check logs/screenshots/.",
        )

    async def _confirm_schedule(self, page: Page, content: str | None = None) -> None:
        """Confirm the date/time panel, then submit with Schedule."""
        if await self._click_schedule_confirm_button(page):
            await self._submit_scheduled_post(page)
            return

        clicked = False
        for pattern in (r"^Next$", r"^Done$"):
            try:
                btn = page.get_by_role("button", name=re.compile(pattern, re.I)).last
                if await btn.count() == 0 or not await btn.is_visible(timeout=1500):
                    continue
                label = (await btn.inner_text() or "").strip().lower()
                if any(x in label for x in ("close", "dismiss", "back", "cancel", "schedule post")):
                    continue
                await btn.click(timeout=5000)
                await page.wait_for_timeout(1500)
                clicked = True
                logger.info("Clicked schedule modal button matching %s", pattern)
                break
            except Exception:
                continue

        if not clicked:
            await self._take_screenshot("schedule_confirm_failed")
            raise LinkedInError(
                "Could not confirm LinkedIn schedule.",
                "Confirm button not clicked. Check logs/screenshots/.",
            )

        await self._submit_scheduled_post(page)

    async def schedule_image_post(self, content: str, image_path: str, when: datetime) -> None:
        """Schedule a post with image on LinkedIn's native scheduler via Playwright."""
        async with self._lock:
            try:
                await self._ensure_browser()
                page = await self.get_page()
                await self._open_text_first_image_composer(page, image_path, content)
                await self._ensure_composer_content(page, content, stage="before schedule panel")
                await self._open_schedule_panel(page)
                await self._set_schedule_datetime(page, when)
                await self._confirm_schedule(page, content)
                logger.info("Image post scheduled on LinkedIn for %s", when.isoformat())
            except (LinkedInError, LinkedInNotLoggedInError, LinkedInChallengeError):
                raise
            except Exception as exc:
                await self._take_screenshot("schedule_image_error")
                logger.exception("Failed to schedule image post")
                raise LinkedInError(str(exc), "Failed to schedule post on LinkedIn.") from exc

    async def schedule_text_post(self, content: str, when: datetime) -> None:
        """Schedule a text-only post on LinkedIn's native scheduler via Playwright."""
        async with self._lock:
            try:
                await self._ensure_browser()
                page = await self.get_page()
                await self._open_post_composer(page)
                await self._fill_post_content(page, content)
                await self._open_schedule_panel(page)
                await self._set_schedule_datetime(page, when)
                await self._confirm_schedule(page, content)
                logger.info("Text post scheduled on LinkedIn for %s", when.isoformat())
            except (LinkedInError, LinkedInNotLoggedInError, LinkedInChallengeError):
                raise
            except Exception as exc:
                await self._take_screenshot("schedule_text_error")
                logger.exception("Failed to schedule text post")
                raise LinkedInError(str(exc), "Failed to schedule post on LinkedIn.") from exc

    async def _open_scheduled_posts_list(self, page: Page) -> None:
        """Open LinkedIn 'View all scheduled posts' from the composer clock UI."""
        await self._prepare_feed_page(page)
        if not await self._is_composer_modal_open(page):
            clicked = await self._try_click_first_visible(
                page, LINKEDIN_SELECTORS["start_post_selectors"], "start post"
            )
            if not clicked:
                raise LinkedInError(
                    "Could not open Start a post.",
                    "Could not open LinkedIn composer to reach scheduled posts.",
                )
            await page.wait_for_timeout(1200)
            await self._wait_for_composer_modal(page)

        # Open schedule / clock panel (same control as scheduling)
        opened = False
        try:
            await self._open_schedule_panel(page)
            opened = True
        except Exception as exc:
            logger.debug("Schedule panel for list via clock failed: %s", exc)
        if not opened:
            for selector in LINKEDIN_SELECTORS["schedule_open_selectors"]:
                try:
                    btn = page.locator(selector).first
                    if await btn.count() and await btn.is_visible(timeout=1000):
                        await btn.click(timeout=4000)
                        await page.wait_for_timeout(1000)
                        opened = True
                        break
                except Exception:
                    continue
        if not opened:
            try:
                clock = page.get_by_role(
                    "button", name=re.compile(r"schedule|clock", re.I)
                ).first
                if await clock.count() and await clock.is_visible(timeout=1500):
                    await clock.click(timeout=4000)
                    await page.wait_for_timeout(1000)
                    opened = True
            except Exception:
                pass
        if not opened:
            await self._take_screenshot("scheduled_list_clock_missing")
            raise LinkedInError(
                "Could not open schedule clock.",
                "LinkedIn schedule control not found for viewing scheduled posts.",
            )

        # New compose UI: "Scheduled (n)" tab. Older UI: "View all scheduled posts".
        view_all = page.get_by_role("button", name=re.compile(r"^Scheduled\s*\(", re.I)).first
        if await view_all.count() == 0:
            view_all = page.get_by_role(
                "button", name=re.compile(r"View all scheduled posts", re.I)
            ).first
        if await view_all.count() == 0:
            view_all = page.get_by_text(re.compile(r"View all scheduled posts", re.I)).first
        try:
            await view_all.click(timeout=5000)
        except Exception:
            await self._take_screenshot("scheduled_list_link_missing")
            raise LinkedInError(
                "Could not open scheduled posts list.",
                "Click 'Scheduled' / 'View all scheduled posts' failed. Check logs/screenshots/.",
            )
        await page.wait_for_timeout(2000)
        logger.info("Opened LinkedIn scheduled posts list")

    async def _reject_discard_dialog(self, page: Page) -> None:
        """If LinkedIn prompts to discard unsaved edits, choose keep/save — never Discard."""
        try:
            dlg = page.locator('div[role="dialog"]').filter(
                has_text=re.compile(r"Discard|discard|unsaved|lose your changes", re.I)
            ).first
            if not await dlg.count() or not await dlg.is_visible(timeout=800):
                return
            for pattern in (
                r"Keep editing",
                r"Continue editing",
                r"^Save$",
                r"^Cancel$",
                r"Go back",
            ):
                btn = dlg.get_by_role("button", name=re.compile(pattern, re.I)).first
                if await btn.count() and await btn.is_visible(timeout=500):
                    await btn.click(timeout=3000)
                    logger.info("Kept edits (rejected discard dialog via %s)", pattern)
                    return
        except Exception as exc:
            logger.debug("Discard dialog handling skipped: %s", exc)

    async def _click_composer_schedule_button(self, page: Page) -> bool:
        """Click the blue Schedule button in the post composer footer (edit or create)."""
        composer = await self._composer_root(page)
        dialog = page.locator('div[role="dialog"]').filter(
            has=composer.locator('div[role="textbox"][contenteditable="true"]')
        ).last
        roots = [composer, dialog] if await dialog.count() else [composer]
        candidates: list = []
        for root in roots:
            candidates.extend([
                root.locator("button.share-actions__primary-action").filter(
                    has_text=re.compile(r"^Schedule$", re.I)
                ),
                root.locator(".share-box-footer__primary-btn").filter(
                    has_text=re.compile(r"^Schedule$", re.I)
                ),
                root.locator("button.artdeco-button--primary").filter(
                    has_text=re.compile(r"^Schedule$", re.I)
                ),
                root.get_by_role("button", name=re.compile(r"^Schedule$", re.I)),
                root.locator('button:has-text("Schedule")'),
            ])
        candidates.append(
            page.locator(
                'div[role="dialog"] button.artdeco-button--primary:has-text("Schedule")'
            )
        )
        for loc in candidates:
            try:
                btn = loc.first
                if await btn.count() and await btn.is_visible(timeout=1500):
                    aria = await btn.get_attribute("aria-label") or ""
                    if not self._schedule_submit_label_ok(await btn.inner_text(), aria):
                        continue
                    await btn.scroll_into_view_if_needed()
                    await btn.click(timeout=5000)
                    await page.wait_for_timeout(1500)
                    logger.info("Clicked composer Schedule button")
                    return True
            except Exception as exc:
                logger.debug("Schedule button candidate failed: %s", exc)
                continue
        return False

    async def _commit_composer_text(self, page: Page) -> None:
        """Blur editor so LinkedIn persists caption before Schedule click."""
        try:
            composer = await self._composer_root(page)
            editor = await self._composer_editor(page)
            await editor.evaluate("el => { el.focus(); el.blur(); }")
            await page.wait_for_timeout(300)
            sched_line = composer.get_by_text(
                re.compile(r"Posting .+ at \d{1,2}:\d{2} [AP]M", re.I)
            ).first
            if await sched_line.count() and await sched_line.is_visible(timeout=1000):
                await sched_line.click(timeout=2000)
                await page.wait_for_timeout(500)
        except Exception as exc:
            logger.debug("commit composer text skipped: %s", exc)

    async def _save_edited_scheduled_post(self, page: Page, content: str | None = None) -> None:
        """After Edit post + text fill, click the blue Schedule footer button — keep caption."""
        if content:
            await self._ensure_composer_content(page, content, stage="before edit save")
        await self._commit_composer_text(page)
        if content:
            editor = await self._composer_editor(page)
            got = len(await self._read_editor_text(editor))
            if got < 40:
                logger.warning("Caption lost after commit blur — re-filling")
                await self._ensure_composer_content(page, content, stage="after commit blur")
                await self._commit_composer_text(page)
            else:
                logger.info("Caption committed in editor (%s chars)", got)

        async def _saved_toast() -> bool:
            try:
                toast = page.get_by_text(
                    re.compile(
                        r"Post scheduled|Changes saved|Post updated|Your edits have been saved",
                        re.I,
                    )
                ).first
                return bool(await toast.count() and await toast.is_visible(timeout=5000))
            except Exception:
                return False

        if not await self._click_composer_schedule_button(page):
            composer = await self._composer_root(page)
            footer = composer.locator(
                '.share-box-footer, .share-actions, .share-creation-state__footer'
            ).first
            for label in ("Save", "Done", "Update"):
                btn = footer.get_by_role("button", name=re.compile(rf"^{label}$", re.I)).first
                if await btn.count() and await btn.is_visible(timeout=1000):
                    await btn.click(timeout=5000)
                    await page.wait_for_timeout(1500)
                    logger.info("Edit saved via composer %s", label)
                    return
            await self._take_screenshot("edit_scheduled_save_failed")
            raise LinkedInError(
                "Could not save edited scheduled post.",
                "Schedule button not found in edit composer. Check logs/screenshots/.",
            )

        await self._reject_discard_dialog(page)
        await page.wait_for_timeout(1000)

        # Only if a separate "Schedule post" picker opens — not the main edit composer
        try:
            dialog = page.locator('div[role="dialog"]').filter(
                has_text=re.compile(r"^Schedule post$", re.I)
            ).first
            if await dialog.count() and await dialog.is_visible(timeout=1500):
                logger.info("Separate Schedule post modal — confirming without changing datetime")
                if content:
                    await self._ensure_composer_content(
                        page, content, stage="before edit schedule confirm"
                    )
                await self._confirm_schedule(page, content)
        except Exception as exc:
            logger.debug("Edit schedule confirm skipped: %s", exc)

        if await _saved_toast():
            logger.info("Edit saved via Schedule")
            return

        try:
            if not await self._is_composer_modal_open(page):
                logger.info("Edit composer closed after Schedule — saved")
                return
        except Exception:
            pass

        await self._take_screenshot("edit_scheduled_save_failed")
        raise LinkedInError(
            "Could not save edited scheduled post.",
            "Schedule click did not complete. Check logs/screenshots/.",
        )

    async def update_scheduled_post_text(self, content: str, when: datetime) -> None:
        """Open a LinkedIn scheduled post matching `when` and set its caption text."""
        async with self._lock:
            try:
                await self._ensure_browser()
                page = await self.get_page()
                await self._open_scheduled_posts_list(page)

                # LinkedIn formats seen:
                #   "Monday, Aug 10 at 10:00 AM"
                #   "Posting Tue, Aug 18 at 10:00 AM"
                time_str = f"{when.hour % 12 or 12}:{when.minute:02d} {'AM' if when.hour < 12 else 'PM'}"
                labels = [
                    f"Posting {when.strftime('%a')}, {when.strftime('%b')} {when.day} at {time_str}",
                    f"{when.strftime('%a')}, {when.strftime('%b')} {when.day} at {time_str}",
                    f"{when.strftime('%A')}, {when.strftime('%b')} {when.day} at {time_str}",
                    f"Posting {when.strftime('%A')}, {when.strftime('%b')} {when.day} at {time_str}",
                ]
                label_full = labels[0]
                logger.info("Looking for scheduled heading near: %s", labels[:2])

                # Start from top of list
                for _ in range(8):
                    try:
                        await page.mouse.wheel(0, -900)
                        await page.wait_for_timeout(200)
                    except Exception:
                        break

                heading = None
                matched_label = None
                for _scroll in range(12):
                    for label in labels:
                        loc = page.get_by_text(label, exact=True).first
                        try:
                            if await loc.count() and await loc.is_visible(timeout=600):
                                heading = loc
                                matched_label = label
                                break
                        except Exception:
                            continue
                    if heading is not None:
                        break
                    try:
                        await page.mouse.wheel(0, 500)
                        await page.wait_for_timeout(350)
                    except Exception:
                        break

                if heading is None:
                    await self._take_screenshot("scheduled_post_not_matched")
                    raise LinkedInError(
                        f"No scheduled post found for {label_full}.",
                        "Could not find that scheduled post in LinkedIn's list.",
                    )
                label_full = matched_label or label_full
                logger.info("Matched scheduled heading: %s", label_full)

                # Row container: climb to a parent that also has the More menu
                card = heading.locator(
                    "xpath=ancestor::*[.//button][1]"
                ).first
                try:
                    await card.scroll_into_view_if_needed()
                except Exception:
                    pass

                more = card.locator(
                    'button[aria-label*="More" i], '
                    'button[aria-label*="Open control" i], '
                    'button[aria-label*="Overflow" i], '
                    'button.artdeco-dropdown__trigger'
                ).first
                if await more.count() == 0 or not await more.is_visible(timeout=1500):
                    # Sibling/nearby more button relative to heading
                    more = heading.locator(
                        "xpath=following::button[contains(@aria-label,'More') or contains(@aria-label,'control') or contains(@aria-label,'Overflow')][1]"
                    ).first
                await more.click(timeout=5000)
                await page.wait_for_timeout(700)

                edit = page.get_by_role("menuitem", name=re.compile(r"Edit post", re.I)).first
                if await edit.count() == 0:
                    edit = page.get_by_text(re.compile(r"Edit post", re.I)).first
                await edit.click(timeout=5000)
                await page.wait_for_timeout(1500)
                await self._wait_for_composer_modal(page, timeout_ms=15000)

                await self._fill_post_content(page, content)
                await self._ensure_composer_content(page, content, stage="after edit fill")
                await self._save_edited_scheduled_post(page, content)
                # Verify caption appears on the scheduled card (not image-only)
                probe = re.sub(r"\s+", " ", content.strip())[:48]
                await page.wait_for_timeout(1000)
                try:
                    # Return to scheduled list if needed
                    if not await page.get_by_text(re.compile(r"^Scheduled posts$", re.I)).first.is_visible(timeout=2000):
                        await self._open_scheduled_posts_list(page)
                    body = await page.locator('div[role="dialog"]').filter(
                        has_text=re.compile(r"Scheduled posts", re.I)
                    ).first.inner_text(timeout=5000)
                    if probe and probe[:24].lower() not in re.sub(r"\s+", " ", body).lower():
                        logger.warning(
                            "Scheduled list may still lack caption for %s (probe=%r)",
                            label_full,
                            probe[:24],
                        )
                        await self._take_screenshot("scheduled_text_verify_miss")
                        raise LinkedInError(
                            f"Caption did not appear on scheduled card for {label_full}.",
                            "Text edit did not save on LinkedIn. Check the scheduled post manually.",
                        )
                except LinkedInError:
                    raise
                except Exception as exc:
                    logger.warning("Post-edit verify skipped: %s", exc)
                logger.info("Updated scheduled post text for %s", when.isoformat())
            except (LinkedInError, LinkedInNotLoggedInError, LinkedInChallengeError):
                raise
            except Exception as exc:
                await self._take_screenshot("update_scheduled_text_error")
                logger.exception("Failed to update scheduled post text")
                raise LinkedInError(str(exc), "Failed to edit scheduled LinkedIn post text.") from exc


# Singleton instance
linkedin_service = LinkedInService()
