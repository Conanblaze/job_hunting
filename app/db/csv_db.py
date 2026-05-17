"""
CSV Database Engine
════════════════════════════════════════════════════════════════
Replaces PostgreSQL + SQLAlchemy entirely.

One CSV file per table, stored inside  data/database.csv  as
separate named sheets — exactly like an Excel workbook.

On disk layout
──────────────
  data/
    candidates.csv
    jobs.csv
    job_matches.csv
    applications.csv
    documents.csv

Each file is a single CSV with a header row.  The engine uses
pandas for all read / write operations and a threading.Lock per
table so concurrent Celery workers don't corrupt files.

Public API (used by all repositories)
──────────────────────────────────────
  db = CSVDatabase()           ← singleton
  df  = db.read("jobs")        ← returns DataFrame
  db.write("jobs", df)         ← atomically replaces the file
  row = db.insert("jobs", {...}) ← appends a row, returns the row dict with auto-id
  db.update("jobs", mask, {...}) ← updates rows matching boolean mask
  db.delete("jobs", mask)        ← drops rows matching mask
  exists = db.exists("jobs", mask) ← True/False
"""

from __future__ import annotations

import os
import threading
from pathlib import Path
from typing import Any

import pandas as pd

# ── Schema definitions ────────────────────────────────────────
# Declares column names + dtypes for each table so empty CSVs
# have the correct structure on first run.

SCHEMAS: dict[str, dict[str, str]] = {
    "candidates": {
        "id": "int64",
        "name": "str",
        "email": "str",
        "phone": "str",
        "location": "str",
        "linkedin_url": "str",
        "github_url": "str",
        "cv_text": "str",
        "skills_json": "str",          # JSON array string
        "experience_years": "int64",
        "target_roles_json": "str",
        "target_locations_json": "str",
        "created_at": "str",           # ISO datetime string
        "updated_at": "str",
    },
    "jobs": {
        "id": "int64",
        "external_id": "str",
        "platform": "str",             # linkedin / indeed / naukri
        "title": "str",
        "company": "str",
        "location": "str",
        "is_remote": "bool",
        "salary_range": "str",
        "description": "str",
        "requirements": "str",
        "apply_url": "str",
        "posted_at": "str",
        "scraped_at": "str",
        "is_active": "bool",
    },
    "job_matches": {
        "id": "int64",
        "candidate_id": "int64",
        "job_id": "int64",
        "overall_score": "float64",
        "skills_score": "float64",
        "experience_score": "float64",
        "title_score": "float64",
        "missing_skills_json": "str",
        "match_summary": "str",
        "embedding_similarity": "float64",
        "scored_at": "str",
    },
    "applications": {
        "id": "int64",
        "candidate_id": "int64",
        "match_id": "int64",
        "status": "str",               # pending / approved / applied / ...
        "notes": "str",
        "applied_at": "str",
        "last_updated": "str",
    },
    "documents": {
        "id": "int64",
        "application_id": "int64",
        "doc_type": "str",             # resume / cover_letter
        "content": "str",
        "version": "int64",
        "created_at": "str",
    },
}


class CSVDatabase:
    """Thread-safe CSV file store; one file per table."""

    def __init__(self, data_dir: str = "data"):
        self._dir = Path(data_dir)
        self._dir.mkdir(parents=True, exist_ok=True)
        self._locks: dict[str, threading.Lock] = {
            table: threading.Lock() for table in SCHEMAS
        }
        # Initialise missing CSV files
        for table in SCHEMAS:
            path = self._path(table)
            if not path.exists():
                self._create_empty(table)

    # ── Internal helpers ─────────────────────────────────────

    def _path(self, table: str) -> Path:
        return self._dir / f"{table}.csv"

    def _create_empty(self, table: str) -> None:
        """Write an empty CSV with correct column headers."""
        df = pd.DataFrame(columns=list(SCHEMAS[table].keys()))
        df.to_csv(self._path(table), index=False)

    def _next_id(self, df: pd.DataFrame) -> int:
        if df.empty or "id" not in df.columns or df["id"].dropna().empty:
            return 1
        return int(df["id"].max()) + 1

    # ── Public API ───────────────────────────────────────────

    def read(self, table: str) -> pd.DataFrame:
        """Return the full table as a DataFrame."""
        with self._locks[table]:
            path = self._path(table)
            if not path.exists() or path.stat().st_size == 0:
                return pd.DataFrame(columns=list(SCHEMAS[table].keys()))
            df = pd.read_csv(path, dtype=str)   # read all as str first
            # Cast numeric columns
            schema = SCHEMAS[table]
            for col, dtype in schema.items():
                if col not in df.columns:
                    df[col] = pd.NA
                if dtype == "int64":
                    df[col] = pd.to_numeric(df[col], errors="coerce").astype("Int64")
                elif dtype == "float64":
                    df[col] = pd.to_numeric(df[col], errors="coerce")
                elif dtype == "bool":
                    df[col] = df[col].map(
                        {"True": True, "False": False, "true": True, "false": False}
                    ).fillna(False)
            return df

    def write(self, table: str, df: pd.DataFrame) -> None:
        """Atomically replace the CSV file with the given DataFrame."""
        with self._locks[table]:
            tmp = self._path(table).with_suffix(".tmp")
            df.to_csv(tmp, index=False)
            tmp.replace(self._path(table))

    def insert(self, table: str, row: dict[str, Any]) -> dict[str, Any]:
        """
        Append a new row. Auto-assigns `id` if not provided.
        Returns the complete row dict (including assigned id).
        """
        with self._locks[table]:
            path = self._path(table)
            df = self.read(table)
            if "id" not in row or row.get("id") is None:
                row["id"] = self._next_id(df)
            new_row = pd.DataFrame([row])
            df = pd.concat([df, new_row], ignore_index=True)
            tmp = path.with_suffix(".tmp")
            df.to_csv(tmp, index=False)
            tmp.replace(path)
            return row

    def update(self, table: str, mask: pd.Series, values: dict[str, Any]) -> int:
        """
        Update columns in rows where mask is True.
        Returns number of rows updated.
        """
        with self._locks[table]:
            df = self.read(table)
            if mask.empty or not mask.any():
                return 0
            for col, val in values.items():
                df.loc[mask, col] = val
            tmp = self._path(table).with_suffix(".tmp")
            df.to_csv(tmp, index=False)
            tmp.replace(self._path(table))
            return int(mask.sum())

    def delete(self, table: str, mask: pd.Series) -> int:
        """Delete rows where mask is True. Returns count deleted."""
        with self._locks[table]:
            df = self.read(table)
            count = int(mask.sum())
            df = df[~mask].reset_index(drop=True)
            tmp = self._path(table).with_suffix(".tmp")
            df.to_csv(tmp, index=False)
            tmp.replace(self._path(table))
            return count

    def exists(self, table: str, mask: pd.Series) -> bool:
        return bool(mask.any())

    def count(self, table: str, mask: pd.Series | None = None) -> int:
        df = self.read(table)
        if mask is None:
            return len(df)
        return int(mask.sum())


# ── Singleton ────────────────────────────────────────────────
_DATA_DIR = os.environ.get("DATA_DIR", "data")
db = CSVDatabase(data_dir=_DATA_DIR)
