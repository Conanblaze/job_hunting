"""
Job scrapers – modular Playwright-based scrapers per platform.

Architecture
────────────
BaseJobScraper          abstract base; all scrapers inherit from it
LinkedInScraper         LinkedIn job search (no login, public listings)
IndeedScraper           Indeed public search
NaukriScraper           Naukri.com public search

Each scraper returns a list[ScrapedJob] which the calling service
then upserts into the DB via JobRepository.
"""
from __future__ import annotations

import hashlib
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime

from playwright.async_api import Browser, Page, async_playwright

from app.core.config import settings
from app.core.logging import get_logger
from app.models.models import JobPlatform

logger = get_logger(__name__)


@dataclass
class ScrapedJob:
    """Normalised job data before DB insertion."""
    external_id: str
    platform: JobPlatform
    title: str
    company: str
    location: str
    is_remote: bool
    description: str
    requirements: str
    apply_url: str
    salary_range: str | None = None
    posted_at: datetime | None = None


# ─────────────────────────────────────────────────────────────
# Base Scraper
# ─────────────────────────────────────────────────────────────
class BaseJobScraper(ABC):
    platform: JobPlatform

    def __init__(self, keywords: list[str], location: str, max_jobs: int = 20):
        self.keywords = keywords
        self.location = location
        self.max_jobs = max_jobs

    async def scrape(self) -> list[ScrapedJob]:
        async with async_playwright() as pw:
            browser = await pw.chromium.launch(
                headless=settings.HEADLESS_BROWSER,
                args=["--no-sandbox", "--disable-blink-features=AutomationControlled"],
            )
            context = await browser.new_context(
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/124.0.0.0 Safari/537.36"
                ),
                locale="en-US",
            )
            page = await context.new_page()
            try:
                jobs = await self._do_scrape(page)
                logger.info("[%s] Scraped %d jobs", self.platform.value, len(jobs))
                return jobs[: self.max_jobs]
            except Exception as e:
                logger.error("[%s] Scraping failed: %s", self.platform.value, e)
                return []
            finally:
                await browser.close()

    @abstractmethod
    async def _do_scrape(self, page: Page) -> list[ScrapedJob]:
        ...

    @staticmethod
    def _make_id(platform: str, url: str) -> str:
        return hashlib.sha256(f"{platform}:{url}".encode()).hexdigest()[:32]


# ─────────────────────────────────────────────────────────────
# LinkedIn Scraper
# ─────────────────────────────────────────────────────────────
class LinkedInScraper(BaseJobScraper):
    platform = JobPlatform.LINKEDIN

    async def _do_scrape(self, page: Page) -> list[ScrapedJob]:
        jobs: list[ScrapedJob] = []

        for keyword in self.keywords:
            query = keyword.replace(" ", "%20")
            loc = self.location.replace(" ", "%20")
            url = (
                f"https://www.linkedin.com/jobs/search/"
                f"?keywords={query}&location={loc}&f_TPR=r86400&sortBy=DD"
            )
            await page.goto(url, wait_until="domcontentloaded", timeout=30_000)
            await page.wait_for_timeout(2000)

            # Scroll to load more listings
            for _ in range(3):
                await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                await page.wait_for_timeout(1500)

            cards = await page.query_selector_all("div.job-search-card")
            logger.info("[LinkedIn] Keyword '%s' → %d cards", keyword, len(cards))

            for card in cards:
                if len(jobs) >= self.max_jobs:
                    break
                try:
                    title_el = await card.query_selector("h3.base-search-card__title")
                    company_el = await card.query_selector("h4.base-search-card__subtitle")
                    location_el = await card.query_selector("span.job-search-card__location")
                    link_el = await card.query_selector("a.base-card__full-link")

                    title = (await title_el.inner_text()).strip() if title_el else "N/A"
                    company = (await company_el.inner_text()).strip() if company_el else "N/A"
                    location = (await location_el.inner_text()).strip() if location_el else ""
                    apply_url = await link_el.get_attribute("href") if link_el else ""
                    if not apply_url:
                        continue

                    # Visit job page for description
                    description, requirements = await self._fetch_job_detail(page, apply_url)

                    jobs.append(ScrapedJob(
                        external_id=self._make_id("linkedin", apply_url),
                        platform=JobPlatform.LINKEDIN,
                        title=title,
                        company=company,
                        location=location,
                        is_remote="remote" in location.lower(),
                        description=description,
                        requirements=requirements,
                        apply_url=apply_url,
                    ))
                except Exception as e:
                    logger.debug("Card parse error: %s", e)

        return jobs

    async def _fetch_job_detail(self, page: Page, url: str) -> tuple[str, str]:
        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=20_000)
            await page.wait_for_timeout(1500)
            # Expand description if "see more" button exists
            see_more = await page.query_selector("button.show-more-less-html__button")
            if see_more:
                await see_more.click()
                await page.wait_for_timeout(500)
            desc_el = await page.query_selector("div.description__text")
            description = (await desc_el.inner_text()).strip() if desc_el else ""
            return description, ""
        except Exception:
            return "", ""


# ─────────────────────────────────────────────────────────────
# Indeed Scraper
# ─────────────────────────────────────────────────────────────
class IndeedScraper(BaseJobScraper):
    platform = JobPlatform.INDEED

    async def _do_scrape(self, page: Page) -> list[ScrapedJob]:
        jobs: list[ScrapedJob] = []

        for keyword in self.keywords:
            q = keyword.replace(" ", "+")
            loc = self.location.replace(" ", "+")
            url = f"https://in.indeed.com/jobs?q={q}&l={loc}&sort=date"
            await page.goto(url, wait_until="domcontentloaded", timeout=30_000)
            await page.wait_for_timeout(2000)

            cards = await page.query_selector_all("div.job_seen_beacon")
            logger.info("[Indeed] Keyword '%s' → %d cards", keyword, len(cards))

            for card in cards:
                if len(jobs) >= self.max_jobs:
                    break
                try:
                    title_el = await card.query_selector("h2.jobTitle a")
                    company_el = await card.query_selector("span[data-testid='company-name']")
                    location_el = await card.query_selector("div[data-testid='text-location']")
                    salary_el = await card.query_selector("div[data-testid='attribute_snippet_testid']")

                    title = (await title_el.inner_text()).strip() if title_el else "N/A"
                    company = (await company_el.inner_text()).strip() if company_el else "N/A"
                    location = (await location_el.inner_text()).strip() if location_el else ""
                    salary = (await salary_el.inner_text()).strip() if salary_el else None
                    href = await title_el.get_attribute("href") if title_el else ""
                    apply_url = f"https://in.indeed.com{href}" if href else ""
                    if not apply_url:
                        continue

                    description = await self._fetch_job_detail(page, apply_url)

                    jobs.append(ScrapedJob(
                        external_id=self._make_id("indeed", apply_url),
                        platform=JobPlatform.INDEED,
                        title=title,
                        company=company,
                        location=location,
                        is_remote="remote" in location.lower(),
                        description=description,
                        requirements="",
                        apply_url=apply_url,
                        salary_range=salary,
                    ))
                except Exception as e:
                    logger.debug("Card parse error: %s", e)

        return jobs

    async def _fetch_job_detail(self, page: Page, url: str) -> str:
        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=20_000)
            await page.wait_for_timeout(1000)
            desc_el = await page.query_selector("div#jobDescriptionText")
            return (await desc_el.inner_text()).strip() if desc_el else ""
        except Exception:
            return ""


# ─────────────────────────────────────────────────────────────
# Naukri Scraper
# ─────────────────────────────────────────────────────────────
class NaukriScraper(BaseJobScraper):
    platform = JobPlatform.NAUKRI

    async def _do_scrape(self, page: Page) -> list[ScrapedJob]:
        jobs: list[ScrapedJob] = []

        for keyword in self.keywords:
            slug = re.sub(r"\s+", "-", keyword.lower())
            loc_slug = re.sub(r"\s+", "-", self.location.lower())
            url = f"https://www.naukri.com/{slug}-jobs-in-{loc_slug}"
            await page.goto(url, wait_until="domcontentloaded", timeout=30_000)
            await page.wait_for_timeout(2500)

            cards = await page.query_selector_all("article.jobTuple")
            logger.info("[Naukri] Keyword '%s' → %d cards", keyword, len(cards))

            for card in cards:
                if len(jobs) >= self.max_jobs:
                    break
                try:
                    title_el = await card.query_selector("a.title")
                    company_el = await card.query_selector("a.subTitle")
                    location_el = await card.query_selector("li.location span")
                    salary_el = await card.query_selector("li.salary span")

                    title = (await title_el.inner_text()).strip() if title_el else "N/A"
                    company = (await company_el.inner_text()).strip() if company_el else "N/A"
                    location = (await location_el.inner_text()).strip() if location_el else ""
                    salary = (await salary_el.inner_text()).strip() if salary_el else None
                    apply_url = await title_el.get_attribute("href") if title_el else ""
                    if not apply_url:
                        continue

                    description = await self._fetch_job_detail(page, apply_url)

                    jobs.append(ScrapedJob(
                        external_id=self._make_id("naukri", apply_url),
                        platform=JobPlatform.NAUKRI,
                        title=title,
                        company=company,
                        location=location,
                        is_remote="remote" in location.lower(),
                        description=description,
                        requirements="",
                        apply_url=apply_url,
                        salary_range=salary,
                    ))
                except Exception as e:
                    logger.debug("Card parse error: %s", e)

        return jobs

    async def _fetch_job_detail(self, page: Page, url: str) -> str:
        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=20_000)
            await page.wait_for_timeout(1200)
            desc_el = await page.query_selector("div.dang-inner-html")
            return (await desc_el.inner_text()).strip() if desc_el else ""
        except Exception:
            return ""


# ─────────────────────────────────────────────────────────────
# Factory
# ─────────────────────────────────────────────────────────────
def get_scraper(platform: JobPlatform, keywords: list[str], location: str, max_jobs: int) -> BaseJobScraper:
    mapping = {
        JobPlatform.LINKEDIN: LinkedInScraper,
        JobPlatform.INDEED: IndeedScraper,
        JobPlatform.NAUKRI: NaukriScraper,
    }
    cls = mapping.get(platform)
    if not cls:
        raise ValueError(f"No scraper for platform: {platform}")
    return cls(keywords=keywords, location=location, max_jobs=max_jobs)
