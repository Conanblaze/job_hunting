"""
Repository layer – all data access via CSV files (pandas).
No SQLAlchemy, no PostgreSQL. One CSV file per table.

Each repository wraps the CSVDatabase singleton and provides
the same clean interface the services and routers expect.
"""
print("repositories.py loaded")

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

import pandas as pd

print("before csv_db import")
from app.db.csv_db import db
print("after csv_db import")

from app.core.logging import get_logger

logger = get_logger(__name__)

_NOW = lambda: datetime.utcnow().isoformat()


# ─────────────────────────────────────────────────────────────
# Candidate
# ─────────────────────────────────────────────────────────────
class CandidateRepository:

    def create(self, data: dict) -> dict:
        print("inside create")
        data.setdefault("created_at", _NOW())
        data.setdefault("updated_at", _NOW())
        print("before db.insert")
        result = db.insert("candidates", data)
        print("after db.insert")
        return result

    def get_by_id(self, candidate_id: int) -> dict | None:
        df = db.read("candidates")
        if df.empty:
            return None
        row = df[df["id"].astype(str) == str(candidate_id)]
        return row.iloc[0].to_dict() if not row.empty else None

    def get_all(self) -> list[dict]:
        df = db.read("candidates")
        return df.to_dict(orient="records")

    def update(self, candidate_id: int, values: dict) -> bool:
        df = db.read("candidates")
        mask = df["id"].astype(str) == str(candidate_id)
        values["updated_at"] = _NOW()
        updated = db.update("candidates", mask, values)
        return updated > 0


# ─────────────────────────────────────────────────────────────
# Job
# ─────────────────────────────────────────────────────────────
class JobRepository:

    def upsert(self, job_data: dict) -> tuple[dict, bool]:
        """Insert if external_id not seen before. Returns (row, is_new)."""
        df = db.read("jobs")
        existing = df[df["external_id"] == job_data["external_id"]] if not df.empty else pd.DataFrame()
        if not existing.empty:
            return existing.iloc[0].to_dict(), False
        job_data.setdefault("scraped_at", _NOW())
        job_data.setdefault("is_active", True)
        row = db.insert("jobs", job_data)
        return row, True

    def get_unmatched_for_candidate(self, candidate_id: int) -> list[dict]:
        """Jobs not yet scored against this candidate."""
        jobs_df = db.read("jobs")
        matches_df = db.read("job_matches")

        if jobs_df.empty:
            return []

        active = jobs_df[jobs_df["is_active"].astype(str).str.lower() == "true"]

        if matches_df.empty:
            return active.to_dict(orient="records")

        matched_ids = set(
            matches_df[matches_df["candidate_id"].astype(str) == str(candidate_id)]["job_id"]
            .astype(str).tolist()
        )
        unmatched = active[~active["id"].astype(str).isin(matched_ids)]
        return unmatched.to_dict(orient="records")

    def get_by_ids(self, job_ids: list[int]) -> list[dict]:
        df = db.read("jobs")
        if df.empty:
            return []
        rows = df[df["id"].astype(str).isin([str(i) for i in job_ids])]
        return rows.to_dict(orient="records")

    def get_all(self, limit: int = 50, offset: int = 0) -> list[dict]:
        df = db.read("jobs")
        if df.empty:
            return []
        active = df[df["is_active"].astype(str).str.lower() == "true"]
        page = active.iloc[offset: offset + limit]
        return page.to_dict(orient="records")

    def count(self) -> int:
        return db.count("jobs")


# ─────────────────────────────────────────────────────────────
# JobMatch
# ─────────────────────────────────────────────────────────────
class JobMatchRepository:

    def create(self, data: dict) -> dict:
        data.setdefault("scored_at", _NOW())
        return db.insert("job_matches", data)

    def get_top_for_candidate(
        self, candidate_id: int, min_score: float = 60.0, limit: int = 20
    ) -> list[dict]:
        matches_df = db.read("job_matches")
        jobs_df = db.read("jobs")

        if matches_df.empty or jobs_df.empty:
            return []

        filtered = matches_df[
            (matches_df["candidate_id"].astype(str) == str(candidate_id)) &
            (pd.to_numeric(matches_df["overall_score"], errors="coerce") >= min_score)
        ].copy()

        if filtered.empty:
            return []

        filtered["overall_score"] = pd.to_numeric(filtered["overall_score"], errors="coerce")
        filtered = filtered.sort_values("overall_score", ascending=False).head(limit)

        # Attach job details to each match row
        jobs_lookup = jobs_df.set_index(jobs_df["id"].astype(str)).to_dict(orient="index")
        results = []
        for _, row in filtered.iterrows():
            match = row.to_dict()
            job = jobs_lookup.get(str(match.get("job_id", "")), {})
            match["job"] = job
            results.append(match)
        return results

    def count_above_threshold(self, candidate_id: int, threshold: float = 75.0) -> int:
        df = db.read("job_matches")
        if df.empty:
            return 0
        mask = (
            (df["candidate_id"].astype(str) == str(candidate_id)) &
            (pd.to_numeric(df["overall_score"], errors="coerce") >= threshold)
        )
        return int(mask.sum())

    def total(self, candidate_id: int) -> int:
        df = db.read("job_matches")
        if df.empty:
            return 0
        mask = df["candidate_id"].astype(str) == str(candidate_id)
        return int(mask.sum())

    def get_by_id(self, match_id: int) -> dict | None:
        df = db.read("job_matches")
        if df.empty:
            return None
        row = df[df["id"].astype(str) == str(match_id)]
        if row.empty:
            return None
        match = row.iloc[0].to_dict()
        # Attach job
        jobs_df = db.read("jobs")
        job_row = jobs_df[jobs_df["id"].astype(str) == str(match.get("job_id", ""))]
        if not job_row.empty:
            match["job"] = job_row.iloc[0].to_dict()
        return match


# ─────────────────────────────────────────────────────────────
# Application
# ─────────────────────────────────────────────────────────────
class ApplicationRepository:

    def create(self, data: dict) -> dict:
        data.setdefault("status", "pending")
        data.setdefault("last_updated", _NOW())
        return db.insert("applications", data)

    def get_by_id(self, app_id: int) -> dict | None:
        df = db.read("applications")
        if df.empty:
            return None
        row = df[df["id"].astype(str) == str(app_id)]
        if row.empty:
            return None
        app = row.iloc[0].to_dict()
        match_repo = JobMatchRepository()
        app["match"] = match_repo.get_by_id(int(app.get("match_id", 0))) or {}
        doc_repo = DocumentRepository()
        app["documents"] = doc_repo.get_for_application(app_id)
        cand_repo = CandidateRepository()
        app["candidate"] = cand_repo.get_by_id(int(app.get("candidate_id", 0))) or {}
        return app

    def get_all_for_candidate(self, candidate_id: int) -> list[dict]:
        df = db.read("applications")
        if df.empty:
            return []
        rows = df[df["candidate_id"].astype(str) == str(candidate_id)].copy()
        rows["last_updated"] = rows["last_updated"].fillna("")
        rows = rows.sort_values("last_updated", ascending=False)
        apps = rows.to_dict(orient="records")
        match_repo = JobMatchRepository()
        for app in apps:
            app["match"] = match_repo.get_by_id(int(app.get("match_id", 0))) or {}
        return apps

    def update_status(self, app_id: int, status: str, notes: str | None = None) -> bool:
        df = db.read("applications")
        mask = df["id"].astype(str) == str(app_id)
        values: dict[str, Any] = {"status": status, "last_updated": _NOW()}
        if notes:
            values["notes"] = notes
        if status == "applied":
            values["applied_at"] = _NOW()
        updated = db.update("applications", mask, values)
        return updated > 0

    def count_by_status(self, candidate_id: int, status: str) -> int:
        df = db.read("applications")
        if df.empty:
            return 0
        mask = (
            (df["candidate_id"].astype(str) == str(candidate_id)) &
            (df["status"] == status)
        )
        return int(mask.sum())


# ─────────────────────────────────────────────────────────────
# Document
# ─────────────────────────────────────────────────────────────
class DocumentRepository:

    def create(self, application_id: int, doc_type: str, content: str, version: int = 1) -> dict:
        row = {
            "application_id": application_id,
            "doc_type": doc_type,
            "content": content,
            "version": version,
            "created_at": _NOW(),
        }
        return db.insert("documents", row)

    def get_latest(self, application_id: int, doc_type: str) -> dict | None:
        df = db.read("documents")
        if df.empty:
            return None
        rows = df[
            (df["application_id"].astype(str) == str(application_id)) &
            (df["doc_type"] == doc_type)
        ].copy()
        if rows.empty:
            return None
        rows["version"] = pd.to_numeric(rows["version"], errors="coerce")
        return rows.sort_values("version", ascending=False).iloc[0].to_dict()

    def get_for_application(self, application_id: int) -> list[dict]:
        df = db.read("documents")
        if df.empty:
            return []
        rows = df[df["application_id"].astype(str) == str(application_id)]
        return rows.to_dict(orient="records")

    def next_version(self, application_id: int, doc_type: str) -> int:
        latest = self.get_latest(application_id, doc_type)
        if latest is None:
            return 1
        return int(latest.get("version", 0)) + 1
