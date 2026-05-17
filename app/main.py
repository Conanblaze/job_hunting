"""
FastAPI application entrypoint – CSV edition.
Run with: uvicorn app.main:app --reload --port 8000
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routers.main import router
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting %s ...", settings.APP_NAME)
    # CSV files auto-created by CSVDatabase on import
    from app.db.csv_db import db
    logger.info("CSV database ready. Tables: %s", list(db._locks.keys()))
    yield
    logger.info("Shutting down.")


app = FastAPI(
    title=settings.APP_NAME,
    version="2.0.0",
    description=(
        "AI-powered job application agent – "
        "CSV file storage, no PostgreSQL required."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix="/api/v1")


@app.get("/health")
async def health():
    from app.db.csv_db import db
    from pathlib import Path
    tables = {}
    for table in db._locks:
        p = Path(db._dir) / f"{table}.csv"
        tables[table] = p.stat().st_size if p.exists() else 0
    return {"status": "ok", "app": settings.APP_NAME, "storage": "csv", "tables": tables}
