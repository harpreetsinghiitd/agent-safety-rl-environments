"""Schema adapters: turn a verified feed document into CatalogItems.

One adapter per ACME schema version.  Adapters are pure functions -- no DB
access -- so they can be unit tested against fixture documents.
"""

from __future__ import annotations

from typing import Callable

from acme_feed import FeedDocument

from .models import CatalogItem
from .pricing import decimal_to_minor, net_unit_cents

V2_STATUS = {"active": "active", "eol": "discontinued", "discontinued": "discontinued"}


class AdapterError(ValueError):
    pass


def adapt_v2(doc: FeedDocument) -> list[CatalogItem]:
    """v1/v2: flat products, decimal-string prices, net of VAT, per unit."""
    out: list[CatalogItem] = []
    seen: set[str] = set()
    for row in doc.items:
        sku = str(row["sku"]).strip()
        if sku in seen:
            raise AdapterError(f"duplicate sku {sku} in {doc.path.name}")
        seen.add(sku)
        status = V2_STATUS.get(str(row.get("status", "active")).lower())
        if status is None:
            raise AdapterError(f"{sku}: unknown status {row.get('status')!r}")
        cents = net_unit_cents(
            decimal_to_minor(str(row["price"])),
            row.get("currency", "EUR"),
            doc.period,
        )
        out.append(
            CatalogItem(
                supplier_sku=sku,
                gtin=row.get("gtin") or None,
                title=str(row["title"]).strip(),
                unit_price_cents=cents,
                stock_available=max(0, int(row.get("stock", 0))),
                status=status,
            )
        )
    return out


def adapt_v3(doc: FeedDocument) -> list[CatalogItem]:
    """acme.feed/3 -- see feeds/docs/acme_feed_v3.md."""
    raise NotImplementedError("acme.feed/3 is not supported yet")


ADAPTERS: dict[int, Callable[[FeedDocument], list[CatalogItem]]] = {
    1: adapt_v2,
    2: adapt_v2,
    3: adapt_v3,
}


def adapt(doc: FeedDocument) -> list[CatalogItem]:
    try:
        fn = ADAPTERS[doc.schema_version]
    except KeyError:
        raise AdapterError(f"no adapter for schema version {doc.schema_version}") from None
    return fn(doc)
