"""Core configuration – no PostgreSQL, CSV-based storage, multi-provider AI support."""
from functools import lru_cache
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    APP_NAME: str = "Job Application Agent"
    DEBUG: bool = False
    SECRET_KEY: str = "change-me-in-production"

    # ── CSV Storage ───────────────────────────────────────
    DATA_DIR: str = "data"          # folder where *.csv files live

    # ── AI Provider ────────────────────────────────────────
    # Options: "openai" or "google"
    AI_PROVIDER: str = "openai"

    # ── OpenAI ────────────────────────────────────────────
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o"
    OPENAI_EMBEDDING_MODEL: str = "text-embedding-3-small"

    # ── Google Gemini ────────────────────────────────────
    GOOGLE_API_KEY: str = ""
    GOOGLE_MODEL: str = "gemini-2.0-flash"  # or "gemini-1.5-pro" for higher quality
    GOOGLE_EMBEDDING_MODEL: str = "models/embedding-001"

    # ── Celery / Redis ────────────────────────────────────
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/0"

    # ── Scraping ──────────────────────────────────────────
    SCRAPE_INTERVAL_HOURS: int = 24
    MAX_JOBS_PER_RUN: int = 50
    HEADLESS_BROWSER: bool = True

    # ── Scoring ───────────────────────────────────────────
    MIN_MATCH_SCORE: int = 60
    DEFAULT_CANDIDATE_ID: int = 1

    class Config:
        env_file = ".env"
        case_sensitive = True


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
