# AI Job Application Agent  
### .NET / C# Backend Developer Edition  
### Storage: CSV Files (no PostgreSQL, no database server)

---

## How Data is Stored

All data is stored as **plain CSV files** in the `data/` folder.  
Each table = one CSV file = one Excel sheet.

```
data/
├── candidates.csv       ← Your profile + CV text
├── jobs.csv             ← All scraped job postings
├── job_matches.csv      ← AI scoring results (0–100)
├── applications.csv     ← Application tracking pipeline
└── documents.csv        ← Generated resumes & cover letters
```

You can open, inspect, and edit any file in **Excel, LibreOffice, or a text editor**.

---

## Quick Start (5 commands, no database required)

```bash
# 1. Clone and install
pip install -r requirements.txt
playwright install chromium

# 2. Configure
cp .env.example .env
# Edit .env → add your OPENAI_API_KEY

# 3. Seed your profile
python scripts/seed_candidate.py

# 4. Start the API
uvicorn app.main:app --reload --port 8000

# 5. View your data
python scripts/db_viewer.py
```

---

## File Layout

```
job_agent/
├── app/
│   ├── main.py                     # FastAPI entrypoint
│   ├── core/config.py              # Settings (pydantic-settings, reads .env)
│   ├── db/
│   │   ├── csv_db.py               # ★ CSV engine (replaces PostgreSQL)
│   │   └── session.py              # Compatibility shim
│   ├── models/models.py            # Enums: JobPlatform, ApplicationStatus, etc.
│   ├── repositories/repositories.py # All data access (pandas read/write)
│   ├── schemas/schemas.py          # Pydantic request/response validation
│   ├── services/
│   │   ├── matching_service.py     # AI scoring pipeline
│   │   ├── document_service.py     # Resume + cover letter generation
│   │   └── apply_service.py        # Playwright semi-auto apply
│   ├── ai/
│   │   ├── openai_client.py        # GPT-4o + embeddings wrapper
│   │   └── prompts.py              # All LLM prompt templates
│   ├── scrapers/scrapers.py        # LinkedIn / Indeed / Naukri (Playwright)
│   └── tasks/tasks.py             # Celery background tasks
├── data/                           # ★ All CSV files live here
│   ├── candidates.csv
│   ├── jobs.csv
│   ├── job_matches.csv
│   ├── applications.csv
│   └── documents.csv
├── scripts/
│   ├── seed_candidate.py           # Create your initial candidate profile
│   └── db_viewer.py               # ★ Rich terminal viewer + Excel exporter
├── dashboard/cli_dashboard.py      # Live stats dashboard
├── .env.example
├── requirements.txt
└── docker-compose.yml              # Only Redis now (no Postgres container)
```

---

## CSV Table Schemas

### candidates.csv
| Column | Type | Description |
|--------|------|-------------|
| id | int | Auto-increment primary key |
| name | str | Full name |
| email | str | Email address |
| phone | str | Phone number |
| location | str | City, Country |
| linkedin_url | str | LinkedIn profile URL |
| github_url | str | GitHub profile URL |
| cv_text | str | Full raw CV/resume text |
| skills_json | str | JSON array of skills |
| experience_years | int | Years of experience |
| target_roles_json | str | JSON array of desired roles |
| target_locations_json | str | JSON array of preferred locations |
| created_at | str | ISO datetime |
| updated_at | str | ISO datetime |

### jobs.csv
| Column | Type | Description |
|--------|------|-------------|
| id | int | Auto-increment primary key |
| external_id | str | SHA256 hash of URL (dedup key) |
| platform | str | linkedin / indeed / naukri |
| title | str | Job title |
| company | str | Company name |
| location | str | Job location |
| is_remote | bool | True if remote |
| salary_range | str | e.g. "25-35 LPA" |
| description | str | Full job description |
| requirements | str | Requirements section |
| apply_url | str | Direct application URL |
| posted_at | str | When job was posted |
| scraped_at | str | When we scraped it |
| is_active | bool | Still visible / active |

### job_matches.csv
| Column | Type | Description |
|--------|------|-------------|
| id | int | Auto-increment primary key |
| candidate_id | int | FK → candidates.id |
| job_id | int | FK → jobs.id |
| overall_score | float | AI score 0–100 |
| skills_score | float | Skills alignment 0–100 |
| experience_score | float | Experience alignment 0–100 |
| title_score | float | Title relevance 0–100 |
| missing_skills_json | str | JSON array of skill gaps |
| match_summary | str | 2–3 sentence AI explanation |
| embedding_similarity | float | Cosine similarity 0–1 |
| scored_at | str | ISO datetime |

### applications.csv
| Column | Type | Description |
|--------|------|-------------|
| id | int | Auto-increment primary key |
| candidate_id | int | FK → candidates.id |
| match_id | int | FK → job_matches.id |
| status | str | pending / approved / applying / applied / interview / offer / rejected |
| notes | str | Manual notes |
| applied_at | str | When application was submitted |
| last_updated | str | ISO datetime |

### documents.csv
| Column | Type | Description |
|--------|------|-------------|
| id | int | Auto-increment primary key |
| application_id | int | FK → applications.id |
| doc_type | str | resume / cover_letter |
| content | str | Full Markdown content |
| version | int | Version number (regenerations increment this) |
| created_at | str | ISO datetime |

---

## DB Viewer Tool

```bash
# Interactive menu (browse all 5 tables)
python scripts/db_viewer.py

# Jump directly to a table
python scripts/db_viewer.py --table jobs
python scripts/db_viewer.py --table job_matches

# Print row counts for all tables
python scripts/db_viewer.py --stats

# Export all tables to a single Excel workbook (one sheet per table)
python scripts/db_viewer.py --export
# → Creates data/database_export.xlsx
```

---

## Full Workflow

```
Step 1  Seed your profile:  python scripts/seed_candidate.py
Step 2  Scrape jobs:        POST /api/v1/jobs/scrape
Step 3  Run AI matching:    POST /api/v1/matches/run-sync
Step 4  View matches:       GET  /api/v1/matches/1?min_score=70
Step 5  Create application: POST /api/v1/applications
Step 6  Generate documents: POST /api/v1/documents/generate
Step 7  Apply (Playwright): POST /api/v1/apply/{id}
Step 8  Track status:       PATCH /api/v1/applications/{id}/status
Step 9  Dashboard:          GET  /api/v1/dashboard/1
```

Swagger UI: http://localhost:8000/docs

---

## Docker Compose (Redis only – no Postgres!)

```bash
docker-compose up -d redis
uvicorn app.main:app --reload
```

---

## Key Design Decisions

| Decision | Reason |
|----------|--------|
| CSV files instead of PostgreSQL | Zero infrastructure, instant portability, open in Excel |
| One file per table | Mirrors database "sheets" paradigm, easy to inspect |
| pandas for I/O | Fast, well-tested, rich querying without SQL |
| threading.Lock per table | Safe for concurrent Celery workers |
| Atomic writes via .tmp → rename | No corrupt files if process crashes mid-write |
| openpyxl for Excel export | One workbook = all 5 tables = true Excel sheet layout |
