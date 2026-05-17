"""
CLI Dashboard – Rich-powered terminal dashboard.
Run: python dashboard/cli_dashboard.py

Shows:
  - Top job matches with scores
  - Application pipeline funnel
  - Missing skills across top matches
  - Quick action prompts
"""
from __future__ import annotations

import asyncio
import json
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from rich import box
from rich.columns import Columns
from rich.console import Console
from rich.panel import Panel
from rich.progress import BarColumn, Progress, TextColumn
from rich.prompt import Confirm, Prompt
from rich.table import Table
from rich.text import Text

from app.core.config import settings
from app.db.session import AsyncSessionLocal
from app.models.models import ApplicationStatus
from app.repositories.repositories import (
    ApplicationRepository, CandidateRepository, JobMatchRepository, JobRepository
)

console = Console()
CANDIDATE_ID = settings.DEFAULT_CANDIDATE_ID


async def fetch_data():
    async with AsyncSessionLocal() as db:
        job_repo = JobRepository(db)
        match_repo = JobMatchRepository(db)
        app_repo = ApplicationRepository(db)
        candidate_repo = CandidateRepository(db)

        candidate = await candidate_repo.get_by_id(CANDIDATE_ID)
        total_jobs = await job_repo.count()
        top_matches = await match_repo.get_top_for_candidate(CANDIDATE_ID, min_score=60.0, limit=15)
        applications = await app_repo.get_all_for_candidate(CANDIDATE_ID)

        return candidate, total_jobs, top_matches, applications


def render_header(candidate):
    console.print(Panel.fit(
        f"[bold cyan]🤖 AI Job Application Agent[/]\n"
        f"[dim]Candidate:[/] [bold]{candidate.name if candidate else 'Not set up'}[/]  "
        f"[dim]Role:[/] [bold].NET / C# Backend Developer[/]  "
        f"[dim]Exp:[/] [bold]{candidate.experience_years if candidate else '?'} years[/]",
        border_style="cyan",
    ))


def render_stats(total_jobs, top_matches, applications):
    stats = Table.grid(padding=(0, 4))
    stats.add_column(justify="center")
    stats.add_column(justify="center")
    stats.add_column(justify="center")
    stats.add_column(justify="center")
    stats.add_column(justify="center")

    statuses = {s: 0 for s in ApplicationStatus}
    for app in applications:
        statuses[app.status] = statuses.get(app.status, 0) + 1

    high_quality = sum(1 for m in top_matches if m.overall_score >= 75)

    stats.add_row(
        Panel(f"[bold yellow]{total_jobs}[/]\n[dim]Jobs Scraped[/]", border_style="yellow"),
        Panel(f"[bold green]{len(top_matches)}[/]\n[dim]Matches (≥60)[/]", border_style="green"),
        Panel(f"[bold cyan]{high_quality}[/]\n[dim]High Quality (≥75)[/]", border_style="cyan"),
        Panel(f"[bold blue]{statuses[ApplicationStatus.APPLIED]}[/]\n[dim]Applied[/]", border_style="blue"),
        Panel(f"[bold magenta]{statuses[ApplicationStatus.INTERVIEW]}[/]\n[dim]Interviews[/]", border_style="magenta"),
    )
    console.print(stats)


def render_matches(top_matches):
    table = Table(
        title="🎯 Top Job Matches",
        box=box.ROUNDED,
        border_style="green",
        show_lines=True,
    )
    table.add_column("Score", style="bold", justify="center", width=7)
    table.add_column("Title", style="cyan", min_width=30)
    table.add_column("Company", style="white", min_width=20)
    table.add_column("Platform", justify="center", width=10)
    table.add_column("Location", width=15)
    table.add_column("Missing Skills", style="red dim", min_width=20)

    for match in top_matches:
        score = match.overall_score
        if score >= 80:
            score_text = f"[bold green]{score:.0f}[/]"
        elif score >= 70:
            score_text = f"[bold yellow]{score:.0f}[/]"
        else:
            score_text = f"[bold red]{score:.0f}[/]"

        missing = json.loads(match.missing_skills_json or "[]")
        missing_str = ", ".join(missing[:3]) + ("..." if len(missing) > 3 else "")

        table.add_row(
            score_text,
            match.job.title[:40],
            match.job.company[:25],
            match.job.platform.value,
            (match.job.location or "")[:15],
            missing_str or "[green]✓ Full match[/]",
        )

    console.print(table)


def render_pipeline(applications):
    table = Table(
        title="📋 Application Pipeline",
        box=box.SIMPLE_HEAD,
        border_style="blue",
    )
    table.add_column("ID", width=5)
    table.add_column("Job Title", style="cyan")
    table.add_column("Company")
    table.add_column("Status", justify="center")
    table.add_column("Score", justify="center")

    status_colors = {
        ApplicationStatus.PENDING: "yellow",
        ApplicationStatus.APPROVED: "cyan",
        ApplicationStatus.APPLYING: "blue",
        ApplicationStatus.APPLIED: "green",
        ApplicationStatus.INTERVIEW: "magenta",
        ApplicationStatus.OFFER: "bold green",
        ApplicationStatus.REJECTED: "red",
        ApplicationStatus.SKIPPED: "dim",
    }

    for app in applications[:10]:
        color = status_colors.get(app.status, "white")
        table.add_row(
            str(app.id),
            app.match.job.title[:35],
            app.match.job.company[:20],
            f"[{color}]{app.status.value.upper()}[/]",
            f"{app.match.overall_score:.0f}",
        )

    console.print(table)


def render_actions():
    console.print(Panel(
        "[bold]Quick Actions:[/]\n\n"
        "  [cyan]1[/]  Trigger job scraping     →  curl -X POST http://localhost:8000/api/v1/jobs/scrape\n"
        "  [cyan]2[/]  Run AI matching          →  curl -X POST http://localhost:8000/api/v1/matches/run\n"
        "  [cyan]3[/]  Generate documents       →  curl -X POST http://localhost:8000/api/v1/documents/generate\n"
        "  [cyan]4[/]  Semi-auto apply          →  curl -X POST http://localhost:8000/api/v1/apply/{id}\n"
        "  [cyan]5[/]  Open API docs            →  http://localhost:8000/docs\n"
        "  [cyan]r[/]  Refresh dashboard        →  Press r\n"
        "  [cyan]q[/]  Quit",
        title="[bold]Commands",
        border_style="dim",
    ))


async def main():
    while True:
        console.clear()
        try:
            candidate, total_jobs, top_matches, applications = await fetch_data()
        except Exception as e:
            console.print(f"[red]DB connection failed: {e}[/]")
            console.print("[dim]Is the database running? Check your DATABASE_URL in .env[/]")
            break

        render_header(candidate)
        render_stats(total_jobs, top_matches, applications)
        render_matches(top_matches)
        if applications:
            render_pipeline(applications)
        render_actions()

        choice = Prompt.ask("\n[bold cyan]Action[/]", default="r")
        if choice == "q":
            break
        elif choice == "r":
            continue
        # Add more interactive actions as needed


if __name__ == "__main__":
    asyncio.run(main())
