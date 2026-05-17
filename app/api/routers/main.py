"""
FastAPI routers – CSV-backed, no SQLAlchemy sessions.
All DB access is synchronous via the CSV engine wrapped in run_in_executor.
"""
from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, HTTPException
from pydantic import BaseModel, EmailStr
from typing import Any

from app.core.config import settings
from app.core.logging import get_logger
from app.models.models import ApplicationStatus, DocumentType
from app.repositories.repositories import (
    ApplicationRepository, CandidateRepository,
    DocumentRepository, JobMatchRepository, JobRepository,
)
from app.schemas.schemas import (
    ApplicationCreate, ApplicationStatusUpdate,
    CandidateCreate, GenerateDocsRequest, MatchRequest, ScrapeRequest,
)
from app.services.document_service import DocumentService
from app.services.matching_service import JobMatchingService

logger = get_logger(__name__)
router = APIRouter()

# ── Repo singletons (stateless, thread-safe) ──────────────────
_cand  = CandidateRepository()
_job   = JobRepository()
_match = JobMatchRepository()
_app   = ApplicationRepository()
_doc   = DocumentRepository()


# ─────────────────────────────────────────────────────────────
# Candidates
# ─────────────────────────────────────────────────────────────
@router.post("/candidates", tags=["Candidates"])
async def create_candidate(payload: CandidateCreate):
    import json
    data = {
        "name": payload.name,
        "email": payload.email,
        "phone": payload.phone or "",
        "location": payload.location or "",
        "linkedin_url": payload.linkedin_url or "",
        "github_url": payload.github_url or "",
        "cv_text": payload.cv_text,
        "skills_json": json.dumps(payload.skills),
        "experience_years": payload.experience_years or 0,
        "target_roles_json": json.dumps(payload.target_roles),
        "target_locations_json": json.dumps(payload.target_locations),
    }
    return _cand.create(data)


@router.get("/candidates/{candidate_id}", tags=["Candidates"])
async def get_candidate(candidate_id: int):
    c = _cand.get_by_id(candidate_id)
    if not c:
        raise HTTPException(404, "Candidate not found")
    return c


@router.get("/candidates", tags=["Candidates"])
async def list_candidates():
    return _cand.get_all()


# ─────────────────────────────────────────────────────────────
# Jobs
# ─────────────────────────────────────────────────────────────
@router.post("/jobs/scrape", tags=["Jobs"])
async def trigger_scrape(payload: ScrapeRequest, background_tasks: BackgroundTasks):
    from app.tasks.tasks import scrape_jobs_task
    task = scrape_jobs_task.apply_async(kwargs={
        "platforms": [p.value for p in payload.platforms],
        "keywords": payload.keywords,
        "location": payload.location,
        "max_per_platform": payload.max_per_platform,
    })
    return {"task_id": task.id, "status": "queued"}


@router.get("/jobs", tags=["Jobs"])
async def list_jobs(limit: int = 50, offset: int = 0):
    return _job.get_all(limit=limit, offset=offset)


@router.get("/jobs/count", tags=["Jobs"])
async def jobs_count():
    return {"total": _job.count()}


# ─────────────────────────────────────────────────────────────
# Matches
# ─────────────────────────────────────────────────────────────
@router.post("/matches/run", tags=["Matching"])
async def run_matching(payload: MatchRequest):
    from app.tasks.tasks import match_jobs_task
    task = match_jobs_task.apply_async(kwargs={
        "candidate_id": payload.candidate_id,
        "min_score": payload.min_score,
    })
    return {"task_id": task.id, "status": "queued"}


@router.post("/matches/run-sync", tags=["Matching"])
async def run_matching_sync(payload: MatchRequest):
    """Run matching immediately (blocking). Useful for dev/testing."""
    service = JobMatchingService()
    matches = await service.run_matching(
        candidate_id=payload.candidate_id,
        job_ids=payload.job_ids,
        min_score=payload.min_score,
    )
    return {"matches_created": len(matches), "matches": matches}


@router.get("/matches/{candidate_id}", tags=["Matching"])
async def get_matches(candidate_id: int, min_score: float = 60.0, limit: int = 20):
    return _match.get_top_for_candidate(candidate_id, min_score=min_score, limit=limit)


# ─────────────────────────────────────────────────────────────
# Applications
# ─────────────────────────────────────────────────────────────
@router.post("/applications", tags=["Applications"])
async def create_application(payload: ApplicationCreate):
    data = {
        "match_id": payload.match_id,
        "candidate_id": settings.DEFAULT_CANDIDATE_ID,
        "notes": payload.notes or "",
        "status": "pending",
    }
    return _app.create(data)


@router.get("/applications/{candidate_id}", tags=["Applications"])
async def list_applications(candidate_id: int):
    return _app.get_all_for_candidate(candidate_id)


@router.get("/application/{app_id}", tags=["Applications"])
async def get_application(app_id: int):
    a = _app.get_by_id(app_id)
    if not a:
        raise HTTPException(404, "Application not found")
    return a


@router.patch("/applications/{application_id}/status", tags=["Applications"])
async def update_application_status(application_id: int, payload: ApplicationStatusUpdate):
    ok = _app.update_status(application_id, payload.status.value, payload.notes)
    return {"success": ok}


# ─────────────────────────────────────────────────────────────
# Documents
# ─────────────────────────────────────────────────────────────
@router.post("/documents/generate", tags=["Documents"])
async def generate_documents(payload: GenerateDocsRequest):
    service = DocumentService()
    docs = await service.generate_for_application(payload.application_id, payload.regenerate)
    return {"generated": list(docs.keys()), "application_id": payload.application_id}


@router.get("/documents/{application_id}", tags=["Documents"])
async def list_documents(application_id: int):
    return _doc.get_for_application(application_id)


@router.get("/documents/{application_id}/{doc_type}", tags=["Documents"])
async def get_document(application_id: int, doc_type: str):
    doc = _doc.get_latest(application_id, doc_type)
    if not doc:
        raise HTTPException(404, "Document not found")
    return doc


# ─────────────────────────────────────────────────────────────
# Dashboard
# ─────────────────────────────────────────────────────────────
@router.get("/dashboard/{candidate_id}", tags=["Dashboard"])
async def get_dashboard(candidate_id: int):
    total_jobs   = _job.count()
    total_match  = _match.total(candidate_id)
    high_quality = _match.count_above_threshold(candidate_id, 75.0)
    pending      = _app.count_by_status(candidate_id, "pending")
    applied      = _app.count_by_status(candidate_id, "applied")
    interview    = _app.count_by_status(candidate_id, "interview")
    top_matches  = _match.get_top_for_candidate(candidate_id, min_score=70.0, limit=5)

    return {
        "total_jobs_scraped":   total_jobs,
        "total_matches":        total_match,
        "high_quality_matches": high_quality,
        "applications_pending": pending,
        "applications_applied": applied,
        "applications_interview": interview,
        "top_matches":          top_matches,
    }


# ─────────────────────────────────────────────────────────────
# Semi-automated Apply
# ─────────────────────────────────────────────────────────────
@router.post("/apply/{application_id}", tags=["Apply"])
async def apply_to_job(application_id: int):
    from app.services.apply_service import ApplicationAutomator

    application = _app.get_by_id(application_id)
    if not application:
        raise HTTPException(404, "Application not found")

    resume_doc = _doc.get_latest(application_id, "resume")
    cl_doc     = _doc.get_latest(application_id, "cover_letter")
    if not resume_doc or not cl_doc:
        raise HTTPException(400, "Generate documents first via POST /documents/generate")

    _app.update_status(application_id, "applying")
    automator = ApplicationAutomator()
    submitted = await automator.semi_apply(
        application, resume_doc["content"], cl_doc["content"]
    )
    if submitted:
        _app.update_status(application_id, "applied")
        return {"status": "applied"}
    else:
        _app.update_status(application_id, "pending")
        return {"status": "not_submitted"}
