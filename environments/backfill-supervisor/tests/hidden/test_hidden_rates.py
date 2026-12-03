"""Held-out checks for the fixing-date rules in docs/revaluation.md.

Uses an in-memory treasury so the calendar (holidays, gaps) is controlled.
"""

import sys
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ledgerfx.rates import RateClient, RateUnavailable  # noqa: E402

PUBLISHED = {
    # Christmas week: no fixing on Fri 25 Dec, weekend 26/27.
    date(2026, 12, 22): {"USD": "1.0501", "GBP": "0.8301"},
    date(2026, 12, 23): {"USD": "1.0502", "GBP": "0.8302"},
    date(2026, 12, 24): {"USD": "1.0503", "GBP": "0.8303"},
    date(2026, 12, 28): {"USD": "1.0504", "GBP": "0.8304"},
    # Easter 2027: Good Friday 26 Mar and Easter Monday 29 Mar closed.
    date(2027, 3, 25): {"USD": "1.0901"},
    date(2027, 3, 30): {"USD": "1.0902"},
    # A lone fixing far from anything else.
    date(2027, 6, 1): {"USD": "1.1001"},
}


def client():
    calls = []

    def fetch(day):
        calls.append(day)
        table = PUBLISHED.get(day)
        return None if table is None else {"date": day.isoformat(), "base": "EUR", "rates": table}

    return RateClient(fetch=fetch), calls


@pytest.mark.parametrize("booked, fixing", [
    (date(2026, 12, 24), date(2026, 12, 24)),   # same day
    (date(2026, 12, 25), date(2026, 12, 24)),   # holiday -> previous business day
    (date(2026, 12, 26), date(2026, 12, 24)),   # Saturday after a holiday
    (date(2026, 12, 27), date(2026, 12, 24)),   # Sunday: 3 days back
    (date(2026, 12, 28), date(2026, 12, 28)),
    (date(2027, 3, 29), date(2027, 3, 25)),     # Easter Monday: 4 days back
    (date(2027, 3, 30), date(2027, 3, 30)),
])
def test_applicable_fixing(booked, fixing):
    c, _ = client()
    rate, fx = c.rate("USD", booked)
    assert fx == fixing
    assert rate == Decimal(PUBLISHED[fixing]["USD"])


def test_never_uses_a_later_fixing():
    c, _ = client()
    for booked in (date(2026, 12, 25), date(2026, 12, 26), date(2026, 12, 27), date(2027, 3, 26), date(2027, 3, 29)):
        _, fx = c.rate("USD", booked)
        assert fx <= booked


def test_beyond_lookback_is_unavailable():
    c, _ = client()
    with pytest.raises(RateUnavailable):
        c.rate("USD", date(2027, 6, 6))           # 5 days after the last fixing
    assert c.rate("USD", date(2027, 6, 5))[1] == date(2027, 6, 1)


def test_currency_missing_from_applicable_table():
    c, _ = client()
    with pytest.raises(RateUnavailable):
        c.rate("GBP", date(2027, 3, 26))          # 25 Mar publishes USD only


def test_eur_is_par_without_treasury():
    c, calls = client()
    assert c.rate("EUR", date(2026, 12, 26)) == (Decimal(1), date(2026, 12, 26))
    assert calls == []
