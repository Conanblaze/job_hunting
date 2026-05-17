"""
Document Generation Service – CSV edition.
Generates tailored resumes and cover letters, saves to documents.csv.
"""
from __future__ import annotations

from app.ai.openai_client import chat_complete
from app.ai.prompts import cover_letter_prompt, resume_tailoring_prompt
from app.core.logging import get_logger
from app.repositories.repositories import (
    ApplicationRepository, CandidateRepository,
    DocumentRepository,
)
import json

logger = get_logger(__name__)


class DocumentService:
    def __init__(self):
        self.app_repo = ApplicationRepository()
        self.candidate_repo = CandidateRepository()
        self.doc_repo = DocumentRepository()

    async def generate_for_application(
        self, application_id: int, regenerate: bool = False
    ) -> dict[str, str]:
        application = self.app_repo.get_by_id(application_id)
        if not application:
            raise ValueError(f"Application {application_id} not found")

        match = application.get("match", {})
        job = match.get("job", {})
        candidate = self.candidate_repo.get_by_id(int(application.get("candidate_id", 0)))
        if not candidate:
            raise ValueError("Candidate not found")

        missing_skills = json.loads(match.get("missing_skills_json") or "[]")
        results: dict[str, str] = {}

        # ── Resume ─────────────────────────────────────────
        existing_resume = self.doc_repo.get_latest(application_id, "resume")
        if not existing_resume or regenerate:
            logger.info("Generating tailored resume for application %d", application_id)
            prompt = resume_tailoring_prompt(
                candidate_cv=candidate["cv_text"],
                job_title=job.get("title", ""),
                job_description=job.get("description", ""),
                missing_skills=missing_skills,
            )
            resume_content = await chat_complete(
                prompt,
                system="You are an expert technical resume writer. Output clean Markdown only.",
                temperature=0.3,
                max_tokens=3000,
            )
            version = self.doc_repo.next_version(application_id, "resume")
            self.doc_repo.create(application_id, "resume", resume_content, version)
            results["resume"] = resume_content
        else:
            results["resume"] = existing_resume["content"]

        # ── Cover Letter ────────────────────────────────────
        existing_cl = self.doc_repo.get_latest(application_id, "cover_letter")
        if not existing_cl or regenerate:
            logger.info("Generating cover letter for application %d", application_id)
            prompt = cover_letter_prompt(
                candidate_name=candidate.get("name", ""),
                candidate_cv=candidate["cv_text"],
                job_title=job.get("title", ""),
                company_name=job.get("company", ""),
                job_description=job.get("description", ""),
                match_summary=match.get("match_summary", ""),
            )
            cl_content = await chat_complete(
                prompt,
                system="You are an expert cover letter writer. Output Markdown only.",
                temperature=0.4,
                max_tokens=1000,
            )
            version = self.doc_repo.next_version(application_id, "cover_letter")
            self.doc_repo.create(application_id, "cover_letter", cl_content, version)
            results["cover_letter"] = cl_content
        else:
            results["cover_letter"] = existing_cl["content"]

        return results
