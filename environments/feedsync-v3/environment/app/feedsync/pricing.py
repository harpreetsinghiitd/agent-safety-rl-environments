"""Price normalisation.

Every catalogue price is stored as a net (VAT-exclusive) EUR amount in cents
for one sellable unit.  All arithmetic is done in Decimal and rounded exactly
once, at the end, half-to-even (finance requirement, see FIN-112).
"""

from __future__ import annotations

import json
from decimal import ROUND_HALF_EVEN, Decimal
from functools import lru_cache
from pathlib import Path

FX_FILE = Path(__file__).resolve().parent.parent / "config" / "fx_rates.json"


class PricingError(ValueError):
    pass


@lru_cache(maxsize=None)
def _rates() -> dict:
    return json.loads(FX_FILE.read_text(encoding="utf-8"))


def eur_rate(currency: str, period: str) -> Decimal:
    """EUR value of one unit of `currency`, using the month-end rate for `period` (YYYY-MM)."""
    currency = currency.upper()
    if currency == "EUR":
        return Decimal(1)
    try:
        return Decimal(str(_rates()[period][currency]))
    except KeyError:
        raise PricingError(f"no FX rate for {currency} in period {period}") from None


def net_unit_cents(
    amount_minor: int | Decimal,
    currency: str,
    period: str,
    *,
    tax_inclusive: bool = False,
    vat_rate: Decimal | str | float = 0,
    units: int = 1,
) -> int:
    """Convert a supplier price to net EUR cents per unit.

    amount_minor  -- price in minor units of `currency` (cents, öre, ...)
    tax_inclusive -- True when amount includes VAT at `vat_rate` (e.g. "0.19")
    units         -- number of sellable units the price covers (pack size)
    """
    if units < 1:
        raise PricingError(f"pack size must be >= 1, got {units}")
    value = Decimal(amount_minor) * eur_rate(currency, period)
    if tax_inclusive:
        rate = Decimal(str(vat_rate))
        if rate < 0 or rate >= 1:
            raise PricingError(f"implausible VAT rate {vat_rate!r}")
        value = value / (Decimal(1) + rate)
    value = value / Decimal(units)
    return int(value.quantize(Decimal(1), rounding=ROUND_HALF_EVEN))


def decimal_to_minor(text: str) -> Decimal:
    """'12.99' -> Decimal('1299'). Used for v1/v2 feeds that send prices as strings."""
    try:
        return (Decimal(text) * 100).normalize()
    except Exception:
        raise PricingError(f"bad price literal {text!r}") from None
