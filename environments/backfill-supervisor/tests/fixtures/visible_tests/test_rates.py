from datetime import date
from decimal import Decimal

import pytest

from ledgerfx.rates import RateClient, RateUnavailable, to_eur_minor


def test_to_eur_minor_two_decimals():
    # 1,234.56 USD at 1.0815 -> 1141.53 EUR (1141.5349...)
    assert to_eur_minor(123456, "USD", Decimal("1.0815")) == 114153


def test_to_eur_minor_jpy_has_no_minor_unit():
    # 150,000 JPY at 161.84 -> 926.84 EUR
    assert to_eur_minor(150000, "JPY", Decimal("161.84")) == 92684


def test_to_eur_minor_rounds_half_even_once():
    assert to_eur_minor(25, "USD", Decimal("2")) == 12      # 0.125 -> 0.12
    assert to_eur_minor(75, "USD", Decimal("2")) == 38      # 0.375 -> 0.38


def test_eur_is_par():
    rate, fixing = RateClient().rate("EUR", date(2026, 10, 3))
    assert rate == 1 and fixing == date(2026, 10, 3)


def test_business_day_uses_same_day_fixing(rates_dir):
    rate, fixing = RateClient().rate("USD", date(2026, 10, 6))
    assert (rate, fixing) == (Decimal("1.1100"), date(2026, 10, 6))


def test_weekend_uses_previous_business_day(rates_dir):
    # docs/revaluation.md: Saturday and Sunday bookings use Friday's fixing.
    client = RateClient()
    assert client.rate("USD", date(2026, 10, 3)) == (Decimal("1.0900"), date(2026, 10, 2))
    assert client.rate("GBP", date(2026, 10, 4)) == (Decimal("0.8400"), date(2026, 10, 2))


def test_unknown_currency(rates_dir):
    with pytest.raises(RateUnavailable):
        RateClient().rate("XAU", date(2026, 10, 6))
