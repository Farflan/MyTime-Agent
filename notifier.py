import subprocess
from datetime import datetime
from db import get_upcoming_shifts


def _notify(title: str, body: str, urgency: str = "normal"):
    subprocess.run(
        ["notify-send", "-u", urgency, "-a", "Target Agent", "-i", "appointment-new",
         title, body],
        check=False,
    )


def check_and_notify():
    """
    Called every ~10 min by a systemd timer.
    Fires a desktop notification when a shift is 60 min or 15 min away.
    """
    now = datetime.now()
    shifts = get_upcoming_shifts(days=1)

    for shift in shifts:
        try:
            date = datetime.strptime(shift["date"], "%Y-%m-%d")
            start = datetime.strptime(shift["start_time"], "%H:%M")
            shift_dt = date.replace(hour=start.hour, minute=start.minute)

            minutes_away = (shift_dt - now).total_seconds() / 60

            if 55 <= minutes_away <= 65:
                _notify(
                    "🎯 Shift in 1 hour!",
                    f"Your Target shift starts at {shift['start_time']} — get ready!",
                    urgency="critical",
                )
            elif 10 <= minutes_away <= 20:
                _notify(
                    "🎯 Shift in 15 minutes!",
                    f"Head to Target now! {shift['start_time']} – {shift['end_time']}",
                    urgency="critical",
                )
        except Exception:
            continue
