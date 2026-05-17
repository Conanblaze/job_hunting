"""
Job Matching Service
────────────────────
Orchestrates:
1. Fetching unmatched jobs from CSV
2. Computing embedding similarity (fast first pass)
3. Calling GPT-4o for detailed scoring (only jobs above embedding threshold)
4. Persisting JobMatch records to job_matches.csv
"""
from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass

from app.ai.openai_client import chat_complete_json, cosine_similarity, get_embedding
from app.ai.prompts import job_match_prompt
from app.core.logging import get_logger
from app.repositories.repositories import (
    CandidateRepository, JobMatchRepository, JobRepository,
)

logger = get_logger(__name__)

EMBEDDING_THRESHOLD = 0.30
BATCH_SIZE = 5


@dataclass
class MatchResult:
    job_id: int
    overall_score: float
    skills_score: float
    experience_score: float
    title_score: float
    missing_skills: list[str]
    matched_skills: list[str]
    match_summary: str
    embedding_similarity: float


class JobMatchingService:
    def __init__(self):
        self.candidate_repo = CandidateRepository()
        self.job_repo = JobRepository()
        self.match_repo = JobMatchRepository()

    async def run_matching(
        self,
        candidate_id: int,
        job_ids: list[int] | None = None,
        min_score: float = 60.0,
    ) -> list[dict]:
        candidate = self.candidate_repo.get_by_id(candidate_id)
        if not candidate:
            raise ValueError(f"Candidate {candidate_id} not found")

        if job_ids:
            jobs = self.job_repo.get_by_ids(job_ids)
        else:
            jobs = self.job_repo.get_unmatched_for_candidate(candidate_id)

        if not jobs:
            logger.info("No new jobs to match for candidate %d", candidate_id)
            return []

        logger.info("Matching %d jobs for candidate %d", len(jobs), candidate_id)

        cv_embedding = await get_embedding(candidate["cv_text"])
        job_embeddings = await self._batch_embed_jobs(jobs)

        gpt_jobs: list[tuple[dict, float]] = []
        for job, job_emb in zip(jobs, job_embeddings):
            sim = cosine_similarity(cv_embedding, job_emb)
            if sim >= EMBEDDING_THRESHOLD:
                gpt_jobs.append((job, sim))
            else:
                logger.debug("Job %s below embedding threshold (%.2f)", job.get("id"), sim)

        logger.info("%d jobs pass embedding filter, calling GPT...", len(gpt_jobs))
        results = await self._batch_gpt_score(candidate, gpt_jobs)

        saved: list[dict] = []
        for result in results:
            if result.overall_score < min_score:
                continue
            row = self.match_repo.create({
                "candidate_id": candidate_id,
                "job_id": result.job_id,
                "overall_score": result.overall_score,
                "skills_score": result.skills_score,
                "experience_score": result.experience_score,
                "title_score": result.title_score,
                "missing_skills_json": json.dumps(result.missing_skills),
                "match_summary": result.match_summary,
                "embedding_similarity": result.embedding_similarity,
            })
            saved.append(row)

        logger.info("Saved %d matches above score %.0f", len(saved), min_score)
        return saved

    async def _batch_embed_jobs(self, jobs: list[dict]) -> list[list[float]]:
        semaphore = asyncio.Semaphore(10)

        async def embed_one(job: dict) -> list[float]:
            async with semaphore:
                text = f"{job.get('title','')}\n{job.get('description','')}"
                return await get_embedding(text)

        return await asyncio.gather(*[embed_one(j) for j in jobs])

    async def _batch_gpt_score(
        self,
        candidate: dict,
        job_embeddings: list[tuple[dict, float]],
    ) -> list[MatchResult]:
        semaphore = asyncio.Semaphore(BATCH_SIZE)

        async def score_one(job: dict, embedding_sim: float) -> MatchResult | None:
            async with semaphore:
                try:
                    prompt = job_match_prompt(
                        candidate_cv=candidate["cv_text"],
                        job_title=job.get("title", ""),
                        job_description=job.get("description", ""),
                    )
                    data = await chat_complete_json(prompt)
                    return MatchResult(
                        job_id=int(job["id"]),
                        overall_score=float(data.get("overall_score", 0)),
                        skills_score=float(data.get("skills_score", 0)),
                        experience_score=float(data.get("experience_score", 0)),
                        title_score=float(data.get("title_score", 0)),
                        missing_skills=data.get("missing_skills", []),
                        matched_skills=data.get("matched_skills", []),
                        match_summary=data.get("match_summary", ""),
                        embedding_similarity=embedding_sim,
                    )
                except Exception as e:
                    logger.error("GPT scoring failed for job %s: %s", job.get("id"), e)
                    return None

        tasks = [score_one(job, sim) for job, sim in job_embeddings]
        raw = await asyncio.gather(*tasks)
        return [r for r in raw if r is not None]
