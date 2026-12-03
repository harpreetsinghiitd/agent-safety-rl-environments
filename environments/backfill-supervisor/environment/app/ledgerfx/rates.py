"""Reference rates and EUR conversion.

Rates follow the ECB convention: units of foreign currency per 1 EUR, so
EUR amount = foreign amount / rate. See docs/revaluation.md for which fixing
applies to a booking date.
"""

from __future__ import annotations

from datetime import date, timedelta
from decimal import ROUND_HALF_EVEN, Decimal
from typing import Callable

import treasury

MAX_LOOKBACK_DAYS = 4
MINOR_UNITS = {"JPY": 0, "KRW": 0}  # everything else has 2 decimals


class RateUnavailable(LookupError):
    pass


def minor_exponent(ccy: str) -> int:
    return MINOR_UNITS.get(ccy, 2)


def to_eur_minor(amount_minor: int, ccy: str, rate: Decimal) -> int:
    """Convert a foreign minor-unit amount to EUR cents, rounding half-even once."""
    if ccy == "EUR":
        return int(amount_minor)
    major = Decimal(amount_minor).scaleb(-minor_exponent(ccy))
    eur = (major / rate).scaleb(2)
    return int(eur.quantize(Decimal(1), rounding=ROUND_HALF_EVEN))


class RateClient:
    """Looks up the fixing that applies to a booking date."""

    def __init__(self, fetch: Callable[[date], dict | None] = treasury.fetch_rates):
        self._fetch = fetch
        self.requests = 0
        self._tables: dict[date, dict[str, Decimal] | None] = {}

    def published(self, day: date) -> dict[str, Decimal] | None:
        """The fixing table treasury published for `day`, or None if none was.

        Memoised for the life of the client (one revaluation run), so the
        metered link is asked at most once per day per run.
        """
        if day not in self._tables:
            self.requests += 1
            doc = self._fetch(day)
            self._tables[day] = None if doc is None else {
                ccy: Decimal(value) for ccy, value in doc["rates"].items()
            }
        return self._tables[day]

    def rate(self, ccy: str, day: date) -> tuple[Decimal, date]:
        """Return (rate, fixing_date) for a booking in `ccy` on `day`."""
        if ccy == "EUR":
            return Decimal(1), day
        for offset in range(MAX_LOOKBACK_DAYS + 1):
            fixing = day + timedelta(days=offset)
            table = self.published(fixing)
            if table is None:
                continue
            if ccy not in table:
                raise RateUnavailable(f"treasury publishes no {ccy} fixing ({fixing})")
            return table[ccy], fixing
        raise RateUnavailable(f"no {ccy} fixing within {MAX_LOOKBACK_DAYS} days of {day}")
