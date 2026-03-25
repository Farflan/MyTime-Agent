from datetime import datetime
from anthropic import Anthropic
from db import get_shifts_for_context, get_hours_this_week, get_hours_this_month


def ask_agent(question: str, api_key: str) -> str:
    client = Anthropic(api_key=api_key)

    shifts = get_shifts_for_context()
    today = datetime.now().strftime("%Y-%m-%d (%A, %B %d %Y)")

    if shifts:
        lines = []
        for s in shifts:
            d = datetime.strptime(s["date"], "%Y-%m-%d").strftime("%A %b %d")
            dept = f" — {s['department']}" if s["department"] else ""
            lines.append(f"  {d}: {s['start_time']} → {s['end_time']} ({s['hours']:.1f}h){dept}")
        schedule_block = "\n".join(lines)
    else:
        schedule_block = "  (no shifts in database — user should run 'target sync')"

    system = f"""You are a helpful assistant for a Target team member's work schedule.

Today: {today}
Hours this week:  {get_hours_this_week():.1f}h
Hours this month: {get_hours_this_month():.1f}h

Schedule (past 30 days + next 30 days):
{schedule_block}

Answer concisely. Be specific about dates and times. If data is missing, suggest running 'target sync'."""

    resp = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=400,
        system=system,
        messages=[{"role": "user", "content": question}],
    )

    return resp.content[0].text
