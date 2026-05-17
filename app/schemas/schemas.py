"""
Pydantic v2 schemas for API request/response validation.
Mirrors ORM models but decoupled so the API surface can evolve independently.
"""
from __future__ import annotations
import json
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, field_validator

from app.models.models import ApplicationStatus, DocumentType, JobPlatform


# ── Shared helpers ───────────────────────────────────────────
class _OrmBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ── Candidate ────────────────────────────────────────────────
class CandidateCreate(BaseModel):
    name: str
    email: EmailStr
    phone: str | None = None
    location: str | None = None
    linkedin_url: str | None = None
    github_url: str | None = None
    cv_text: str
    skills: list[str] = []
    experience_years: int | None = None
    target_roles: list[str] = []
    target_locations: list[str] = []

    @field_validator("skills", "target_roles", "target_locations", mode="before")
    @classmethod
    def parse_json_list(cls, v: Any) -> list:
        if isinstance(v, str):
            return json.loads(v)
        return v


class CandidateOut(_OrmBase):
    id: int
    name: str
    email: str
    phone: str | None
    location: str | None
    experience_years: int | None
    created_at: datetime


# ── Job ──────────────────────────────────────────────────────
class JobOut(_OrmBase):
    id: int
    external_id: str
    platform: JobPlatform
    title: str
    company: str
    location: str | None
    is_remote: bool
    salary_range: str | None
    description: str
    apply_url: str
    posted_at: datetime | None
    scraped_at: datetime
    is_active: bool


# ── Job Match ────────────────────────────────────────────────
class JobMatchOut(_OrmBase):
    id: int
    candidate_id: int
    job_id: int
    overall_score: float
    skills_score: float
    experience_score: float
    title_score: float
    missing_skills: list[str] = []
    match_summary: str | None
    embedding_similarity: float | None
    scored_at: datetime
    job: JobOut

    @field_validator("missing_skills", mode="before")
    @classmethod
    def parse_missing_skills(cls, v: Any) -> list[str]:
        if isinstance(v, str):
            return json.loads(v) if v else []
        return v or []


# ── Application ──────────────────────────────────────────────
class ApplicationCreate(BaseModel):
    match_id: int
    notes: str | None = None


class ApplicationStatusUpdate(BaseModel):
    status: ApplicationStatus
    notes: str | None = None


class ApplicationOut(_OrmBase):
    id: int
    candidate_id: int
    match_id: int
    status: ApplicationStatus
    notes: str | None
    applied_at: datetime | None
    last_updated: datetime


# ── Document ─────────────────────────────────────────────────
class DocumentOut(_OrmBase):
    id: int
    application_id: int
    doc_type: DocumentType
    content: str
    version: int
    created_at: datetime


# ── Scrape request ───────────────────────────────────────────
class ScrapeRequest(BaseModel):
    platforms: list[JobPlatform] = [JobPlatform.LINKEDIN, JobPlatform.INDEED, JobPlatform.NAUKRI]
    keywords: list[str] = [".NET Core", "C# Developer", "Backend Developer .NET"]
    location: str = "India"
    max_per_platform: int = 20


# ── Match request ────────────────────────────────────────────
class MatchRequest(BaseModel):
    candidate_id: int
    job_ids: list[int] | None = None   # None = match against all new jobs
    min_score: float = 60.0


# ── Generate docs request ────────────────────────────────────
class GenerateDocsRequest(BaseModel):
    application_id: int
    regenerate: bool = False


# ── Dashboard summary ────────────────────────────────────────
class DashboardSummary(BaseModel):
    total_jobs_scraped: int
    total_matches: int
    high_quality_matches: int     # score >= 75
    applications_pending: int
    applications_applied: int
    applications_interview: int
    top_matches: list[JobMatchOut]
