"""
Celery background tasks – CSV edition.
No database sessions needed; repos access CSV files directly.
"""
from __future__ import annotations

import asyncio

from celery import Celery
from celery.schedules import crontab

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

celery_app = Celery(
    "job_agent",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Kolkata",
    enable_utc=True,
    task_track_started=True,
    beat_schedule={
        "daily-job-pipeline": {
            "task": "app.tasks.tasks.daily_pipeline_task",
            "schedule": crontab(hour=7, minute=0),
            "kwargs": {
                "candidate_id": settings.DEFAULT_CANDIDATE_ID,
                "platforms": ["linkedin", "indeed", "naukri"],
                "keywords": [".NET Core Developer", "C# Backend Developer", "Senior .NET Engineer"],
                "location": "India",
            },
        }
    },
)


def _run_async(coro):
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@celery_app.task(bind=True, name="app.tasks.tasks.scrape_jobs_task", max_retries=3)
def scrape_jobs_task(self, platforms, keywords, location, max_per_platform=20):
    async def _run():
        from app.models.models import JobPlatform
        from app.repositories.repositories import JobRepository
        from app.scrapers.scrapers import get_scraper

        job_repo = JobRepository()
        total_new = 0
        for platform_str in platforms:
            try:
                platform = JobPlatform(platform_str)
                scraper = get_scraper(platform, keywords, location, max_per_platform)
                scraped = await scraper.scrape()
                for scraped_job in scraped:
                    job_data = {
                        "external_id": scraped_job.external_id,
                        "platform": scraped_job.platform.value,
                        "title": scraped_job.title,
                        "company": scraped_job.company,
                        "location": scraped_job.location,
                        "is_remote": scraped_job.is_remote,
                        "description": scraped_job.description,
                        "requirements": scraped_job.requirements,
                        "apply_url": scraped_job.apply_url,
                        "salary_range": scraped_job.salary_range or "",
                        "posted_at": str(scraped_job.posted_at) if scraped_job.posted_at else "",
                    }
                    _, is_new = job_repo.upsert(job_data)
                    if is_new:
                        total_new += 1
                logger.info("[%s] %d new jobs saved.", platform_str, total_new)
            except Exception as e:
                logger.error("Scraping failed for %s: %s", platform_str, e)
        return {"new_jobs": total_new}

    try:
        return _run_async(_run())
    except Exception as exc:
        raise self.retry(exc=exc, countdown=60)


@celery_app.task(bind=True, name="app.tasks.tasks.match_jobs_task", max_retries=2)
def match_jobs_task(self, candidate_id, min_score=60.0):
    async def _run():
        from app.services.matching_service import JobMatchingService
        service = JobMatchingService()
        matches = await service.run_matching(candidate_id, min_score=min_score)
        return {"matches_created": len(matches)}

    try:
        return _run_async(_run())
    except Exception as exc:
        raise self.retry(exc=exc, countdown=120)


@celery_app.task(name="app.tasks.tasks.daily_pipeline_task")
def daily_pipeline_task(candidate_id, platforms, keywords, location):
    from celery import chain
    pipeline = chain(
        scrape_jobs_task.s(platforms, keywords, location),
        match_jobs_task.si(candidate_id),
    )
    result = pipeline.apply_async()
    logger.info("Daily pipeline started. Chain ID: %s", result.id)
    return result.id
