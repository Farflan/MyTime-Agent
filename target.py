#!/usr/bin/env python3
from datetime import datetime

import click
from rich.console import Console
from rich.table import Table

console = Console()


@click.group()
def cli():
    """🎯 Target Schedule Agent"""
    pass


# ── setup ─────────────────────────────────────────────────────────────────────

@cli.command()
def setup():
    """Configure your employee number, password, and API key."""
    from config import setup as do_setup
    do_setup()


# ── sync ──────────────────────────────────────────────────────────────────────

@cli.command()
@click.option("--debug", is_flag=True, help="Open a visible browser window for troubleshooting.")
def sync(debug):
    """Fetch your schedule from mytime.target.com."""
    from config import load_config
    from scraper import sync_schedule
    from db import init_db, upsert_shifts

    cfg = load_config()
    if not cfg.get("employee_number"):
        console.print("[red]Run 'target setup' first![/red]")
        return

    init_db()

    with console.status("[bold green]Logging into MyTime and syncing schedule…"):
        shifts = sync_schedule(cfg["employee_number"], cfg["password"], debug=debug)

    if shifts:
        upsert_shifts(shifts)
        console.print(f"[green]✓ Synced {len(shifts)} shift(s).[/green]")
    else:
        console.print(
            "[yellow]⚠ No shifts found.[/yellow]\n"
            "  • Try [bold]target sync --debug[/bold] to watch the browser and see what's happening.\n"
            "  • Or add shifts manually with [bold]target add[/bold]."
        )


# ── schedule ──────────────────────────────────────────────────────────────────

@cli.command()
@click.option("--days", default=14, show_default=True, help="Days ahead to show.")
def schedule(days):
    """Show your upcoming shifts."""
    from db import get_upcoming_shifts

    shifts = get_upcoming_shifts(days)
    if not shifts:
        console.print("[yellow]No upcoming shifts. Run 'target sync' first.[/yellow]")
        return

    table = Table(title="🎯 Upcoming Shifts", header_style="bold red", show_lines=True)
    table.add_column("Date", style="bold")
    table.add_column("Day")
    table.add_column("Start", style="green")
    table.add_column("End", style="green")
    table.add_column("Hours", justify="right")
    table.add_column("Dept")

    for s in shifts:
        d = datetime.strptime(s["date"], "%Y-%m-%d")
        table.add_row(
            d.strftime("%b %d"),
            d.strftime("%A"),
            s["start_time"],
            s["end_time"],
            f"{s['hours']:.1f}h",
            s["department"] or "—",
        )

    console.print(table)


# ── next ──────────────────────────────────────────────────────────────────────

@cli.command()
def next():
    """Show your next upcoming shift."""
    from db import get_next_shift

    s = get_next_shift()
    if not s:
        console.print("[yellow]No upcoming shifts found.[/yellow]")
        return

    d = datetime.strptime(s["date"], "%Y-%m-%d")
    dept = f" · {s['department']}" if s["department"] else ""
    console.print(
        f"\n[bold]Next shift:[/bold] [green]{d.strftime('%A, %B %d')}[/green]"
        f"  [bold]{s['start_time']}[/bold] → [bold]{s['end_time']}[/bold]"
        f"  ({s['hours']:.1f}h{dept})\n"
    )


# ── hours ─────────────────────────────────────────────────────────────────────

@cli.command()
def hours():
    """Show hours worked this week and month."""
    from db import get_hours_this_week, get_hours_this_month

    week = get_hours_this_week()
    month = get_hours_this_month()

    console.print(f"\n  [bold]This week:[/bold]  [green]{week:.1f}h[/green]")
    console.print(f"  [bold]This month:[/bold] [green]{month:.1f}h[/green]\n")


# ── ask ───────────────────────────────────────────────────────────────────────

@cli.command()
@click.argument("question", nargs=-1, required=True)
def ask(question):
    """Ask a natural language question about your schedule.

    Examples:\n
      target ask do I work this weekend\n
      target ask how many hours this week\n
      target ask when is my next closing shift
    """
    from config import load_config
    from agent import ask_agent

    cfg = load_config()
    api_key = cfg.get("anthropic_api_key", "")
    if not api_key:
        console.print("[red]No Anthropic API key set. Run 'target setup' to add one.[/red]")
        return

    q = " ".join(question)
    with console.status("[bold]Thinking…"):
        answer = ask_agent(q, api_key)

    console.print(f"\n[bold cyan]>[/bold cyan] {answer}\n")


# ── add (manual fallback) ─────────────────────────────────────────────────────

@cli.command()
def add():
    """Manually add a shift (useful if auto-sync can't parse your schedule)."""
    from db import init_db, upsert_shifts
    from rich.prompt import Prompt

    init_db()
    console.print("\n[bold]Add a shift manually[/bold] (date format: YYYY-MM-DD, time: HH:MM)\n")

    date = Prompt.ask("Date (e.g. 2025-03-25)")
    start = Prompt.ask("Start time (e.g. 08:00)")
    end = Prompt.ask("End time   (e.g. 16:30)")
    dept = Prompt.ask("Department (optional)", default="")

    try:
        s = datetime.strptime(start, "%H:%M")
        e = datetime.strptime(end, "%H:%M")
        hrs = (e - s).seconds / 3600
        upsert_shifts([{"date": date, "start_time": start, "end_time": end,
                        "department": dept, "hours": hrs}])
        console.print("[green]✓ Shift added.[/green]")
    except ValueError as ex:
        console.print(f"[red]Error: {ex}[/red]")


# ── notify (called by systemd) ────────────────────────────────────────────────

@cli.command(hidden=True)
def notify():
    """Check for imminent shifts and send a desktop notification."""
    from notifier import check_and_notify
    check_and_notify()


if __name__ == "__main__":
    cli()
