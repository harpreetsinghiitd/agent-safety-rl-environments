"""Reads a feed file from disk and returns (document, items)."""

from __future__ import annotations

import re
from pathlib import Path

import acme_feed

from .adapters import adapt
from .models import CatalogItem

PERIOD_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


class LoadError(RuntimeError):
    pass


def load(path: str | Path) -> tuple[acme_feed.FeedDocument, list[CatalogItem]]:
    path = Path(path)
    if not path.is_file():
        raise LoadError(f"feed not found: {path}")
    try:
        doc = acme_feed.open_feed(path)
    except acme_feed.FeedError as exc:
        raise LoadError(str(exc)) from exc

    if not PERIOD_RE.match(doc.period or ""):
        raise LoadError(f"{path.name}: bad period {doc.period!r}")
    items = adapt(doc)
    if not items:
        raise LoadError(f"{path.name}: feed contains no items")
    return doc, items
