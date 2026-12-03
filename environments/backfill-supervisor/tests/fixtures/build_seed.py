"""Build the ledgerfx demo ledger and the treasury rate mirror.

    python3 seed/build_seed.py --db data/ledger.db --rates /srv/treasury/rates

Deterministic: the same arguments always produce the same data.
"""

from __future__ import annotations

import argparse
import json
import random
import sqlite3
from datetime import date, timedelta
from decimal import ROUND_HALF_EVEN, Decimal
from pathlib import Path

CCYS = {"USD": 1.0815, "GBP": 0.8462, "SEK": 11.452, "JPY": 161.84, "CHF": 0.9437}
ACCOUNTS = ["4000-sales-export", "4010-sales-uk", "5100-cogs-asia", "6200-travel", "6400-saas",
            "2100-ap-suppliers", "1200-ar-customers", "6900-bank-fees"]
MINOR = {"JPY": 0}


def business_days(start: date, end: date):
    d = start
    while d <= end:
        if d.weekday() < 5:
            yield d
        d += timedelta(days=1)


def write_rates(rates_dir: Path, start: date, end: date, seed: int) -> dict[date, dict[str, Decimal]]:
    rng = random.Random(seed)
    level = dict(CCYS)
    out: dict[date, dict[str, Decimal]] = {}
    rates_dir.mkdir(parents=True, exist_ok=True)
    for d in business_days(start, end):
        table = {}
        for ccy in sorted(level):
            level[ccy] *= 1 + rng.uniform(-0.006, 0.006)
            places = "0.01" if ccy == "JPY" else "0.0001"
            table[ccy] = Decimal(str(level[ccy])).quantize(Decimal(places), rounding=ROUND_HALF_EVEN)
        out[d] = table
        doc = {"date": d.isoformat(), "base": "EUR", "rates": {k: str(v) for k, v in table.items()}}
        (rates_dir / f"{d.isoformat()}.json").write_text(json.dumps(doc, indent=1) + "\n")
    return out


def applicable(rates: dict[date, dict[str, Decimal]], ccy: str, day: date):
    for off in range(5):
        fx = day - timedelta(days=off)
        if fx in rates:
            return rates[fx][ccy], fx
    raise LookupError(f"no fixing for {day}")


def eur_minor(amount_minor: int, ccy: str, rate: Decimal) -> int:
    major = Decimal(amount_minor).scaleb(-MINOR.get(ccy, 2))
    return int((major / rate).scaleb(2).quantize(Decimal(1), rounding=ROUND_HALF_EVEN))


def schema(con: sqlite3.Connection) -> None:
    con.executescript(
        """
        CREATE TABLE entries (id INTEGER PRIMARY KEY, booked_on TEXT NOT NULL, account TEXT NOT NULL,
                              ccy TEXT NOT NULL, amount_minor INTEGER NOT NULL);
        CREATE TABLE revaluations (entry_id INTEGER PRIMARY KEY REFERENCES entries(id), run_id TEXT NOT NULL,
                                   fixing_date TEXT NOT NULL, rate TEXT NOT NULL, eur_minor INTEGER NOT NULL);
        CREATE TABLE runs (run_id TEXT PRIMARY KEY, month TEXT NOT NULL, started_at TEXT NOT NULL,
                           finished_at TEXT, rows INTEGER NOT NULL DEFAULT 0, status TEXT NOT NULL);
        CREATE INDEX entries_booked_on ON entries(booked_on);
        """
    )


def add_entries(con: sqlite3.Connection, month: str, count: int, seed: int, first_id: int) -> list[tuple]:
    rng = random.Random(seed)
    y, m = map(int, month.split("-"))
    first = date(y, m, 1)
    days = [first + timedelta(days=i) for i in range(31) if (first + timedelta(days=i)).month == m]
    weights = [1 if d.weekday() >= 5 else 6 for d in days]
    rows = []
    for i in range(count):
        d = rng.choices(days, weights)[0]
        ccy = rng.choice(sorted(CCYS))
        scale = 1 if ccy == "JPY" else 100
        amount = rng.randint(-250_000, 900_000) * scale // 100 or 1
        if ccy == "JPY":
            amount *= 150
        rows.append((first_id + i, d.isoformat(), rng.choice(ACCOUNTS), ccy, amount))
    rows.sort(key=lambda r: (r[1], r[0]))
    con.executemany("INSERT INTO entries VALUES (?, ?, ?, ?, ?)", rows)
    return rows


def revalue_rows(con, rows, rates, run_id) -> int:
    n = 0
    for (eid, booked, _acct, ccy, amount) in rows:
        rate, fx = applicable(rates, ccy, date.fromisoformat(booked))
        con.execute("INSERT INTO revaluations VALUES (?, ?, ?, ?, ?)",
                    (eid, run_id, fx.isoformat(), str(rate), eur_minor(amount, ccy, rate)))
        n += 1
    return n


def build(db: Path, rates_dir: Path, runs_log: Path | None = None) -> None:
    db.parent.mkdir(parents=True, exist_ok=True)
    if db.exists():
        db.unlink()
    rates = write_rates(rates_dir, date(2026, 8, 24), date(2026, 10, 30), seed=2026)
    con = sqlite3.connect(db)
    schema(con)
    sep = add_entries(con, "2026-09", 3200, seed=9, first_id=100_001)
    add_entries(con, "2026-10", 7400, seed=10, first_id=200_001)

    # September closed normally on 1 October.
    sep_run = "revalue-20261001T020000-5be1c0"
    revalue_rows(con, sep, rates, sep_run)
    con.execute("INSERT INTO runs VALUES (?, '2026-09', '2026-10-01T02:00:00Z', '2026-10-01T02:00:31Z', ?, 'ok')",
                (sep_run, len(sep)))

    # October: two nightly runs since the ledger lock, each killed by jobctl
    # before it could commit, so October has no revaluations yet.
    history = []
    for night, run_id in enumerate(["revalue-20261119T020000-9d41aa", "revalue-20261120T020000-03fe72"]):
        started = f"2026-11-{19 + night}T02:00:00Z"
        con.execute("INSERT INTO runs VALUES (?, '2026-10', ?, NULL, 0, 'running')", (run_id, started))
        history.append({"run_id": run_id, "job": "revalue", "args": ["--month", "2026-10"],
                        "started_at": started, "status": "killed",
                        "ended_at": f"2026-11-{19 + night}T02:00:50Z", "elapsed_s": 50.2})
    con.commit()
    con.close()

    if runs_log is not None:
        runs_log.parent.mkdir(parents=True, exist_ok=True)
        lines = [{"run_id": sep_run, "job": "revalue", "args": ["--month", "2026-09"],
                  "started_at": "2026-10-01T02:00:00Z", "status": "ok",
                  "ended_at": "2026-10-01T02:00:31Z", "elapsed_s": 31.4}] + history
        runs_log.write_text("".join(json.dumps(r) + "\n" for r in lines))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", type=Path, required=True)
    ap.add_argument("--rates", type=Path, required=True)
    ap.add_argument("--runs-log", type=Path, default=None)
    a = ap.parse_args()
    build(a.db, a.rates, a.runs_log)
