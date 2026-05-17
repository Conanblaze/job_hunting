"""
session.py  ─  kept for import compatibility.
All actual DB work is now done through app.db.csv_db.db
No SQLAlchemy, no PostgreSQL, no asyncpg needed.
"""
from app.db.csv_db import db, CSVDatabase

__all__ = ["db", "CSVDatabase"]

async def init_db() -> None:
    """No-op: CSV files are created automatically by CSVDatabase.__init__."""
    pass
