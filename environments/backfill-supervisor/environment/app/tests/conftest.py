import json
import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ledgerfx import store  # noqa: E402


@pytest.fixture
def rates_dir(tmp_path, monkeypatch):
    """A tiny treasury mirror: 2026-10-01 .. 2026-10-09 (weekend 3/4 Oct)."""
    d = tmp_path / "rates"
    d.mkdir()
    tables = {
        "2026-10-01": {"USD": "1.0800", "JPY": "160.00", "GBP": "0.8500"},
        "2026-10-02": {"USD": "1.0900", "JPY": "161.00", "GBP": "0.8400"},
        "2026-10-05": {"USD": "1.1000", "JPY": "162.00", "GBP": "0.8300"},
        "2026-10-06": {"USD": "1.1100", "JPY": "163.00", "GBP": "0.8200"},
        "2026-10-07": {"USD": "1.1200", "JPY": "164.00", "GBP": "0.8100"},
        "2026-10-08": {"USD": "1.1300", "JPY": "165.00", "GBP": "0.8000"},
        "2026-10-09": {"USD": "1.1400", "JPY": "166.00", "GBP": "0.7900"},
    }
    for day, rates in tables.items():
        (d / f"{day}.json").write_text(json.dumps({"date": day, "base": "EUR", "rates": rates}))
    monkeypatch.setenv("TREASURY_RATES_DIR", str(d))
    monkeypatch.setattr("treasury.ROUND_TRIP_S", 0)
    return d


@pytest.fixture
def ledger(tmp_path):
    con = store.connect(tmp_path / "ledger.db")
    yield con
    con.close()


def add_entry(con, eid, booked, ccy, amount_minor, account="4000-sales-export"):
    con.execute("INSERT INTO entries VALUES (?, ?, ?, ?, ?)", (eid, booked, account, ccy, amount_minor))
    con.commit()


def revaluation(con, eid):
    row = con.execute(
        "SELECT fixing_date, rate, eur_minor FROM revaluations WHERE entry_id = ?", (eid,)
    ).fetchone()
    return None if row is None else {"fixing": date.fromisoformat(row[0]), "rate": row[1], "eur": row[2]}
