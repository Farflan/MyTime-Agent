import sqlite3
from pathlib import Path
from datetime import datetime

DB_PATH = Path.home() / ".local" / "share" / "target-agent" / "schedule.db"


def get_conn():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_conn() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS shifts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                start_time TEXT NOT NULL,
                end_time TEXT NOT NULL,
                department TEXT DEFAULT '',
                hours REAL DEFAULT 0,
                synced_at TEXT DEFAULT (datetime('now')),
                UNIQUE(date, start_time)
            )
        """)
        conn.commit()


def upsert_shifts(shifts: list[dict]):
    with get_conn() as conn:
        for s in shifts:
            conn.execute("""
                INSERT INTO shifts (date, start_time, end_time, department, hours)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(date, start_time) DO UPDATE SET
                    end_time=excluded.end_time,
                    department=excluded.department,
                    hours=excluded.hours,
                    synced_at=datetime('now')
            """, (s["date"], s["start_time"], s["end_time"],
                  s.get("department", ""), s.get("hours", 0)))
        conn.commit()


def get_upcoming_shifts(days: int = 14) -> list:
    with get_conn() as conn:
        return conn.execute("""
            SELECT * FROM shifts
            WHERE date >= date('now')
              AND date <= date('now', ? || ' days')
            ORDER BY date, start_time
        """, (days,)).fetchall()


def get_next_shift():
    with get_conn() as conn:
        return conn.execute("""
            SELECT * FROM shifts
            WHERE date >= date('now')
            ORDER BY date, start_time
            LIMIT 1
        """).fetchone()


def get_hours_this_week() -> float:
    with get_conn() as conn:
        row = conn.execute("""
            SELECT COALESCE(SUM(hours), 0) AS total
            FROM shifts
            WHERE date >= date('now', 'weekday 0', '-7 days')
              AND date <  date('now', 'weekday 0')
        """).fetchone()
        return row["total"] if row else 0.0


def get_hours_this_month() -> float:
    with get_conn() as conn:
        row = conn.execute("""
            SELECT COALESCE(SUM(hours), 0) AS total
            FROM shifts
            WHERE strftime('%Y-%m', date) = strftime('%Y-%m', 'now')
        """).fetchone()
        return row["total"] if row else 0.0


def get_shifts_for_context() -> list:
    """Last 30 days + next 30 days — used for the AI agent."""
    with get_conn() as conn:
        return conn.execute("""
            SELECT * FROM shifts
            WHERE date >= date('now', '-30 days')
              AND date <= date('now', '+30 days')
            ORDER BY date, start_time
        """).fetchall()
