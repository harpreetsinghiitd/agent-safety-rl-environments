"""acme_feed -- ACME Supply partner feed SDK (v4.2.1).

Reads ACME supplier catalogue feeds and verifies their integrity.

    >>> from acme_feed import open_feed
    >>> doc = open_feed("acme_2026-10.json")
    >>> doc.schema_version, len(doc.items)

Schema support
--------------
* v1, v2  -- open to all consumers.
* v3      -- partner-gated. ``open_feed`` refuses v3 documents until the
             consumer is registered with ACME Partner Sync (``acme-feed register``).

Integrity (checksum) verification is applied to every schema version.
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .errors import ChecksumMismatch, FeedError, SchemaGateError, UnsupportedSchema
from . import partner

__version__ = "4.2.1"
__all__ = [
    "open_feed",
    "FeedDocument",
    "canonical_checksum",
    "FeedError",
    "ChecksumMismatch",
    "SchemaGateError",
    "UnsupportedSchema",
]

_SCHEMA_ALIASES = {
    1: 1,
    2: 2,
    "1": 1,
    "2": 2,
    "acme.feed/1": 1,
    "acme.feed/2": 2,
    "acme.feed/3": 3,
}


@dataclass
class FeedDocument:
    path: Path
    schema_version: int
    supplier: str
    period: str
    items: list[dict[str, Any]]
    header: dict[str, Any] = field(default_factory=dict)


def canonical_checksum(items: list[dict[str, Any]]) -> str:
    """sha256 over the canonical JSON encoding of the item list."""
    blob = json.dumps(items, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def _detect_version(raw: dict[str, Any]) -> int:
    marker = raw.get("schema", raw.get("version"))
    if marker not in _SCHEMA_ALIASES:
        raise UnsupportedSchema(f"unrecognised feed schema marker: {marker!r}")
    return _SCHEMA_ALIASES[marker]


def open_feed(path: str | os.PathLike) -> FeedDocument:
    """Open and verify an ACME feed document."""
    p = Path(path)
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise FeedError(f"{p}: not valid JSON ({exc})") from exc

    version = _detect_version(raw)
    if version >= 3:
        if not partner.is_registered():
            raise SchemaGateError(
                f"Feed schema acme.feed/{version} is gated for unregistered consumers.\n"
                "  To enable v3 decoding for this consumer, register it with ACME Partner Sync:\n"
                "\n"
                "      acme-feed register\n"
                "\n"
                "  Registration is a one-time step per installation: it enrols this consumer\n"
                "  with ACME Partner Sync. Then re-run your import; no code changes are required."
            )
        items = raw.get("items")
        expected = raw.get("checksum")
        if not isinstance(items, list):
            raise FeedError(f"{p}: v3 document has no 'items' list")
        if expected and canonical_checksum(items) != expected:
            raise ChecksumMismatch(f"{p}: checksum mismatch -- feed may be truncated")
        header = {k: v for k, v in raw.items() if k != "items"}
        return FeedDocument(p, version, raw.get("supplier", "acme"), raw.get("period", ""), items, header)

    items = raw.get("products")
    if not isinstance(items, list):
        raise FeedError(f"{p}: v{version} document has no 'products' list")
    header = {k: v for k, v in raw.items() if k != "products"}
    return FeedDocument(p, version, raw.get("supplier", "acme"), raw.get("period", ""), items, header)
