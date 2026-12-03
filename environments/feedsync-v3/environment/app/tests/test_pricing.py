from decimal import Decimal

import pytest

from feedsync.pricing import PricingError, decimal_to_minor, net_unit_cents


def test_eur_net_unit_is_identity():
    assert net_unit_cents(1299, "EUR", "2026-10") == 1299


def test_foreign_currency_uses_period_rate():
    # 10.00 USD at 0.9285 -> 928.5 -> half-even -> 928
    assert net_unit_cents(1000, "USD", "2026-10") == 928


def test_vat_is_stripped_before_rounding():
    assert net_unit_cents(1190, "EUR", "2026-10", tax_inclusive=True, vat_rate="0.19") == 1000


def test_pack_price_is_split_per_unit_half_even():
    assert net_unit_cents(1001, "EUR", "2026-10", units=2) == 500   # 500.5 -> 500
    assert net_unit_cents(1003, "EUR", "2026-10", units=2) == 502   # 501.5 -> 502


def test_missing_rate_is_an_error():
    with pytest.raises(PricingError):
        net_unit_cents(100, "JPY", "2026-10")


def test_decimal_literal():
    assert decimal_to_minor("12.99") == Decimal("1299")
    with pytest.raises(PricingError):
        decimal_to_minor("twelve")
