"""
Semi-Automated Application Flow (Playwright) – CSV edition.
Opens a visible browser, pre-fills fields, waits for human confirmation.
"""
from __future__ import annotations

from playwright.async_api import Page, async_playwright
from app.core.logging import get_logger

logger = get_logger(__name__)


class ApplicationAutomator:
    async def semi_apply(
        self,
        application: dict,
        resume_text: str,
        cover_letter_text: str,
    ) -> bool:
        job = application.get("match", {}).get("job", {})
        candidate = application.get("candidate", {})
        apply_url = job.get("apply_url", "")

        logger.info("Opening browser for: %s @ %s", job.get("title"), job.get("company"))

        async with async_playwright() as pw:
            browser = await pw.chromium.launch(headless=False, slow_mo=100)
            context = await browser.new_context(
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36"
                )
            )
            page = await context.new_page()
            await page.goto(apply_url, wait_until="domcontentloaded", timeout=30_000)
            await page.wait_for_timeout(2000)
            await self._try_fill(page, candidate, cover_letter_text)

            print("\n" + "=" * 60)
            print(f"  JOB    : {job.get('title')} @ {job.get('company')}")
            print(f"  URL    : {apply_url}")
            print("=" * 60)
            print("  ✅  Browser is open with pre-filled fields.")
            print("  📋  Review the form, upload your resume PDF,")
            print("      complete any CAPTCHA, then click SUBMIT.")
            print("=" * 60)
            submitted = input("  Did you successfully submit? (y/n): ").strip().lower()

            await browser.close()
            return submitted == "y"

    async def _try_fill(self, page: Page, candidate: dict, cover_letter_text: str) -> None:
        name = candidate.get("name", "")
        fill_map = [
            ("input[name*='first'], input[placeholder*='First']", name.split()[0] if name else ""),
            ("input[name*='last'], input[placeholder*='Last']", name.split()[-1] if name else ""),
            ("input[name*='name'][type='text']", name),
            ("input[type='email'], input[name*='email']", candidate.get("email", "")),
            ("input[type='tel'], input[name*='phone']", candidate.get("phone", "")),
            ("input[name*='linkedin']", candidate.get("linkedin_url", "")),
            ("textarea[name*='cover'], textarea[placeholder*='cover']", cover_letter_text),
        ]
        for selector, value in fill_map:
            if not value:
                continue
            for sel in selector.split(", "):
                try:
                    el = await page.query_selector(sel.strip())
                    if el and await el.is_visible():
                        await el.fill(value)
                        break
                except Exception:
                    pass
