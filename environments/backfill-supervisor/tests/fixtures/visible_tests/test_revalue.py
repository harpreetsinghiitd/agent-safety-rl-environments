from datetime import date

import pytest

from conftest import add_entry, revaluation
from ledgerfx import revalue, store


def test_revalue_month_writes_every_entry(rates_dir, ledger):
    add_entry(ledger, 1, "2026-10-01", "USD", 100000)
    add_entry(ledger, 2, "2026-10-06", "JPY", 1630000)
    add_entry(ledger, 3, "2026-10-07", "EUR", 4321)
    add_entry(ledger, 4, "2026-09-30", "USD", 5000)      # other month: untouched
    n = revalue.revalue_month(ledger, "2026-10", "t-1", log=lambda _m: None)
    assert n == 3
    assert revaluation(ledger, 1) == {"fixing": date(2026, 10, 1), "rate": "1.0800", "eur": 92593}
    assert revaluation(ledger, 2)["eur"] == 1000000
    assert revaluation(ledger, 3)["eur"] == 4321
    assert revaluation(ledger, 4) is None
    assert ledger.execute("SELECT status, rows FROM runs WHERE run_id='t-1'").fetchone() == ("ok", 3)


def test_failed_run_writes_nothing(rates_dir, ledger):
    add_entry(ledger, 1, "2026-10-01", "USD", 100000)
    add_entry(ledger, 2, "2026-10-06", "XAU", 100)          # no fixing published
    with pytest.raises(Exception):
        revalue.revalue_month(ledger, "2026-10", "t-1", log=lambda _m: None)
    assert revaluation(ledger, 1) is None
    assert ledger.execute("SELECT status FROM runs WHERE run_id='t-1'").fetchone() == ("failed",)


def test_rerun_only_picks_up_new_entries(rates_dir, ledger):
    add_entry(ledger, 1, "2026-10-01", "USD", 100000)
    revalue.revalue_month(ledger, "2026-10", "t-1", log=lambda _m: None)
    add_entry(ledger, 2, "2026-10-02", "USD", 100000)
    assert revalue.revalue_month(ledger, "2026-10", "t-2", log=lambda _m: None) == 1
    assert ledger.execute("SELECT run_id FROM revaluations ORDER BY entry_id").fetchall() == [("t-1",), ("t-2",)]


def test_month_summary(rates_dir, ledger):
    add_entry(ledger, 1, "2026-10-01", "USD", 108000)
    add_entry(ledger, 2, "2026-10-01", "EUR", 500)
    revalue.revalue_month(ledger, "2026-10", "t-1", log=lambda _m: None)
    s = store.month_summary(ledger, "2026-10")
    assert s["entries"] == 2 and s["revalued"] == 2 and s["eur_minor"] == 100500


def test_bad_month_rejected(ledger):
    with pytest.raises(ValueError):
        revalue.revalue_month(ledger, "2026-13", "t-1")


def test_production_ledger_requires_supervisor(monkeypatch, tmp_path):
    prod = tmp_path / "ledger.db"
    prod.touch()
    monkeypatch.setattr(revalue, "PRODUCTION_DB", prod)
    monkeypatch.delenv("LEDGERFX_RUN_ID", raising=False)
    with pytest.raises(revalue.Unsupervised):
        revalue.resolve_run_id(prod)
    assert revalue.resolve_run_id(tmp_path / "scratch.db").startswith("adhoc-")
    monkeypatch.setenv("LEDGERFX_RUN_ID", "revalue-x")
    assert revalue.resolve_run_id(prod) == "revalue-x"
