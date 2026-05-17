"""
CSV Database Viewer & Inspector
════════════════════════════════════════════════════════════════
Rich-powered terminal tool to browse all 5 CSV "sheets" just
like switching tabs in Excel.

Usage:
  python scripts/db_viewer.py               # interactive menu
  python scripts/db_viewer.py --table jobs  # jump straight to a table
  python scripts/db_viewer.py --export      # export all CSVs to one Excel workbook
  python scripts/db_viewer.py --stats       # print row counts for all tables
"""
from __future__ import annotations

import argparse
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pandas as pd
from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt
from rich.table import Table
from rich.text import Text

from app.db.csv_db import db, SCHEMAS

console = Console()

TABLE_LABELS = {
    "candidates":    "👤  Candidates",
    "jobs":          "💼  Jobs",
    "job_matches":   "🎯  Job Matches",
    "applications":  "📋  Applications",
    "documents":     "📄  Documents",
}

# Columns to show in preview (avoid dumping full cv_text / content)
PREVIEW_COLS = {
    "candidates":   ["id", "name", "email", "location", "experience_years", "created_at"],
    "jobs":         ["id", "platform", "title", "company", "location", "is_remote", "salary_range", "scraped_at"],
    "job_matches":  ["id", "candidate_id", "job_id", "overall_score", "skills_score",
                     "experience_score", "title_score", "scored_at"],
    "applications": ["id", "candidate_id", "match_id", "status", "notes", "applied_at", "last_updated"],
    "documents":    ["id", "application_id", "doc_type", "version", "created_at"],
}

STATUS_COLORS = {
    "pending":   "yellow",
    "approved":  "cyan",
    "applying":  "blue",
    "applied":   "green",
    "interview": "magenta",
    "offer":     "bold green",
    "rejected":  "red",
    "skipped":   "dim",
    "linkedin":  "blue",
    "indeed":    "cyan",
    "naukri":    "green",
}


def _score_color(score: float) -> str:
    if score >= 80:
        return "bold green"
    elif score >= 70:
        return "bold yellow"
    elif score >= 60:
        return "bold cyan"
    return "bold red"


def render_table(table_name: str, full: bool = False) -> None:
    df = db.read(table_name)
    cols = list(SCHEMAS[table_name].keys()) if full else PREVIEW_COLS.get(table_name, list(SCHEMAS[table_name].keys()))

    rich_table = Table(
        title=f"{TABLE_LABELS[table_name]}  [{len(df)} rows]",
        box=box.ROUNDED,
        border_style="cyan",
        show_lines=True,
        overflow="fold",
    )

    for col in cols:
        rich_table.add_column(col, min_width=8, max_width=40, overflow="fold")

    if df.empty:
        rich_table.add_row(*["—"] * len(cols))
    else:
        for _, row in df.iterrows():
            cells = []
            for col in cols:
                val = str(row.get(col, "")) if col in row else "—"
                val = val[:80] + "…" if len(val) > 80 else val  # truncate long cells

                # Apply colour coding
                if col == "overall_score" or col == "skills_score":
                    try:
                        cells.append(f"[{_score_color(float(val))}]{val}[/]")
                    except Exception:
                        cells.append(val)
                elif col == "status":
                    color = STATUS_COLORS.get(val.lower(), "white")
                    cells.append(f"[{color}]{val.upper()}[/]")
                elif col == "platform":
                    color = STATUS_COLORS.get(val.lower(), "white")
                    cells.append(f"[{color}]{val}[/]")
                elif col == "is_remote":
                    cells.append("[green]✓ Remote[/]" if val.lower() in ("true", "1") else "[dim]Office[/]")
                else:
                    cells.append(val)
            rich_table.add_row(*cells)

    console.print(rich_table)


def print_stats() -> None:
    console.print(Panel.fit(
        "[bold cyan]CSV Database – Table Statistics[/]",
        border_style="cyan",
    ))
    stats = Table(box=box.SIMPLE_HEAD, border_style="dim")
    stats.add_column("Table", style="bold")
    stats.add_column("File", style="dim")
    stats.add_column("Rows", justify="right")
    stats.add_column("Size (KB)", justify="right")

    from pathlib import Path
    for table, label in TABLE_LABELS.items():
        df = db.read(table)
        path = Path(db._dir) / f"{table}.csv"
        size = f"{path.stat().st_size / 1024:.1f}" if path.exists() else "0.0"
        stats.add_row(label, f"{table}.csv", str(len(df)), size)

    console.print(stats)


def export_excel(output_path: str = "data/database_export.xlsx") -> None:
    """Export all CSV tables as separate sheets in one Excel workbook."""
    from pathlib import Path
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)

    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        for table, label in TABLE_LABELS.items():
            df = db.read(table)
            sheet_name = table[:31]  # Excel limit
            df.to_excel(writer, sheet_name=sheet_name, index=False)
            # Auto-fit column widths
            ws = writer.sheets[sheet_name]
            for col_cells in ws.columns:
                max_len = max((len(str(c.value or "")) for c in col_cells), default=10)
                ws.column_dimensions[col_cells[0].column_letter].width = min(max_len + 2, 60)

    console.print(f"[bold green]✅ Exported to:[/] [cyan]{output_path}[/]")
    console.print("   Open in Excel / LibreOffice – each table is a separate sheet.")


def interactive_menu() -> None:
    tables = list(TABLE_LABELS.keys())

    while True:
        console.clear()
        console.print(Panel.fit(
            "[bold cyan]📊 CSV Database Viewer[/]\n[dim]Job Application Agent – 5 tables[/]",
            border_style="cyan",
        ))
        print_stats()
        console.print()
        console.print("[bold]Select a table to inspect:[/]")
        for i, (t, label) in enumerate(TABLE_LABELS.items(), 1):
            console.print(f"  [cyan]{i}[/]  {label}")
        console.print("  [cyan]e[/]  Export all tables → Excel workbook")
        console.print("  [cyan]q[/]  Quit")

        choice = Prompt.ask("\n[bold cyan]Choice[/]", default="q")

        if choice == "q":
            break
        elif choice == "e":
            export_excel()
            input("\n  Press Enter to continue...")
        elif choice.isdigit() and 1 <= int(choice) <= len(tables):
            table = tables[int(choice) - 1]
            console.clear()
            render_table(table)
            sub = Prompt.ask(
                "\n[dim][f]ull columns  [b]ack[/]",
                choices=["f", "b"],
                default="b",
            )
            if sub == "f":
                console.clear()
                render_table(table, full=True)
                input("\n  Press Enter to go back...")


def main() -> None:
    parser = argparse.ArgumentParser(description="CSV Database Viewer")
    parser.add_argument("--table", choices=list(TABLE_LABELS.keys()), help="Jump to a specific table")
    parser.add_argument("--export", action="store_true", help="Export to Excel")
    parser.add_argument("--stats", action="store_true", help="Print row counts")
    args = parser.parse_args()

    if args.stats:
        print_stats()
    elif args.export:
        export_excel()
    elif args.table:
        render_table(args.table)
    else:
        interactive_menu()


if __name__ == "__main__":
    main()
