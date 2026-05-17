"""
models.py  ─  Data model definitions (dataclasses, not SQLAlchemy ORM).
These serve as typed containers and documentation of each table's shape.
The actual storage is in CSV files managed by app.db.csv_db.

Table → CSV file mapping
────────────────────────
Candidate     →  data/candidates.csv
Job           →  data/jobs.csv
JobMatch      →  data/job_matches.csv
Application   →  data/applications.csv
Document      →  data/documents.csv
"""
import enum


class JobPlatform(str, enum.Enum):
    LINKEDIN = "linkedin"
    INDEED   = "indeed"
    NAUKRI   = "naukri"
    OTHER    = "other"


class ApplicationStatus(str, enum.Enum):
    PENDING   = "pending"
    APPROVED  = "approved"
    APPLYING  = "applying"
    APPLIED   = "applied"
    REJECTED  = "rejected"
    INTERVIEW = "interview"
    OFFER     = "offer"
    SKIPPED   = "skipped"


class DocumentType(str, enum.Enum):
    RESUME       = "resume"
    COVER_LETTER = "cover_letter"
