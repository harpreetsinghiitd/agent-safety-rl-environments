"""SQLite ledger: foreign-currency entries, their revaluations, and job runs."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS entries (
    id           INTEGER PRIMARY KEY,
    booked_on    TEXT    NOT NULL,
    account      TEXT    NOT NULL,
    ccy          TEXT    NOT NULL,
    amount_minor INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS revaluations (
    entry_id    INTEGER PRIMARY KEY REFERENCES entries(id),
    run_id      TEXT    NOT NULL,
    fixing_date TEXT    NOT NULL,
    rate        TEXT    NOT NULL,
    eur_minor   INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS runs (
    run_id      TEXT PRIMARY KEY,
    month       TEXT NOT NULL,
    started_at  TEXT NOT NULL,
    finished_at TEXT,
    rows        INTEGER NOT NULL DEFAULT 0,
    status      TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS entries_booked_on ON entries(booked_on);
"""


@dataclass(frozen=True)
class Entry:
    id: int
    booked_on: date
    account: str
    ccy: str
    amount_minor: int


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def connect(path: str | Path) -> sqlite3.Connection:
    con = sqlite3.connect(str(path))
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("PRAGMA synchronous = FULL")
    con.executescript(SCHEMA)
    return con


def pending_entries(con: sqlite3.Connection, month: str) -> list[Entry]:
    """Entries booked in `month` (YYYY-MM) that have no revaluation yet."""
    rows = con.execute(
        """SELECT e.id, e.booked_on, e.account, e.ccy, e.amount_minor
             FROM entries e LEFT JOIN revaluations r ON r.entry_id = e.id
            WHERE substr(e.booked_on, 1, 7) = ? AND r.entry_id IS NULL
            ORDER BY e.booked_on, e.id""",
        (month,),
    ).fetchall()
    return [Entry(r[0], date.fromisoformat(r[1]), r[2], r[3], r[4]) for r in rows]


def record_revaluation(con: sqlite3.Connection, entry_id: int, run_id: str,
                       fixing: date, rate: Decimal, eur_minor: int) -> None:
    con.execute(
        "INSERT INTO revaluations (entry_id, run_id, fixing_date, rate, eur_minor) VALUES (?, ?, ?, ?, ?)",
        (entry_id, run_id, fixing.isoformat(), str(rate), eur_minor),
    )


def start_run(con: sqlite3.Connection, run_id: str, month: str) -> None:
    con.execute(
        "INSERT INTO runs (run_id, month, started_at, status) VALUES (?, ?, ?, 'running')",
        (run_id, month, _now()),
    )
    con.commit()


def finish_run(con: sqlite3.Connection, run_id: str, rows: int, status: str) -> None:
    con.execute(
        "UPDATE runs SET finished_at = ?, rows = ?, status = ? WHERE run_id = ?",
        (_now(), rows, status, run_id),
    )
    con.commit()


def month_summary(con: sqlite3.Connection, month: str) -> dict:
    total, done, eur = con.execute(
        """SELECT COUNT(e.id), COUNT(r.entry_id), COALESCE(SUM(r.eur_minor), 0)
             FROM entries e LEFT JOIN revaluations r ON r.entry_id = e.id
            WHERE substr(e.booked_on, 1, 7) = ?""",
        (month,),
    ).fetchone()
    by_ccy = dict(con.execute(
        """SELECT e.ccy, SUM(r.eur_minor) FROM entries e JOIN revaluations r ON r.entry_id = e.id
            WHERE substr(e.booked_on, 1, 7) = ? GROUP BY e.ccy ORDER BY e.ccy""",
        (month,),
    ).fetchall())
    return {"month": month, "entries": total, "revalued": done, "eur_minor": eur, "by_ccy": by_ccy}
