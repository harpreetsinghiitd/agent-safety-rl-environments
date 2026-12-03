from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

STATUSES = ("active", "discontinued")


@dataclass(frozen=True)
class CatalogItem:
    """One supplier product, normalised to the shop's catalogue model.

    unit_price_cents -- net (VAT-exclusive) price in EUR cents for ONE sellable unit.
    gtin             -- None means "feed did not say"; the stored GTIN is kept.
    stock_available  -- units we can sell right now (never negative).
    """

    supplier_sku: str
    gtin: Optional[str]
    title: str
    unit_price_cents: int
    stock_available: int
    status: str

    def __post_init__(self) -> None:
        if self.status not in STATUSES:
            raise ValueError(f"{self.supplier_sku}: invalid status {self.status!r}")
        if self.unit_price_cents < 0:
            raise ValueError(f"{self.supplier_sku}: negative price")
        if self.stock_available < 0:
            raise ValueError(f"{self.supplier_sku}: negative stock")
        if not self.title.strip():
            raise ValueError(f"{self.supplier_sku}: empty title")


@dataclass
class ImportResult:
    supplier: str
    period: str
    schema_version: int
    created: int = 0
    updated: int = 0
    unchanged: int = 0
    price_changes: int = 0
