"""Applies normalised items to the catalogue database."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

from .models import CatalogItem, ImportResult


class AlreadyImported(RuntimeError):
    pass


def connect(db_path: str) -> sqlite3.Connection:
    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


def supplier_id(con: sqlite3.Connection, code: str) -> int:
    row = con.execute("SELECT id FROM suppliers WHERE code = ?", (code,)).fetchone()
    if row is None:
        raise KeyError(f"unknown supplier {code!r}")
    return row["id"]


def apply_items(
    con: sqlite3.Connection,
    supplier: str,
    period: str,
    schema_version: int,
    source: str,
    items: list[CatalogItem],
    *,
    force: bool = False,
) -> ImportResult:
    """Upsert `items` for `supplier` in one transaction and record the feed run.

    Products missing from the feed are left untouched (ACME sends full
    catalogues, but a missing row is treated as "no news", not a delete).
    """
    sid = supplier_id(con, supplier)
    prior = con.execute(
        "SELECT id FROM feed_runs WHERE supplier_id = ? AND period = ? AND status = 'ok'",
        (sid, period),
    ).fetchone()
    if prior and not force:
        raise AlreadyImported(f"{supplier} {period} already imported (run #{prior['id']}); use --force")

    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    res = ImportResult(supplier=supplier, period=period, schema_version=schema_version)
    with con:
        for it in items:
            row = con.execute(
                "SELECT * FROM products WHERE supplier_id = ? AND supplier_sku = ?",
                (sid, it.supplier_sku),
            ).fetchone()
            if row is None:
                cur = con.execute(
                    "INSERT INTO products (supplier_id, supplier_sku, gtin, title, unit_price_cents,"
                    " stock_available, status, updated_at) VALUES (?,?,?,?,?,?,?,?)",
                    (sid, it.supplier_sku, it.gtin, it.title, it.unit_price_cents,
                     it.stock_available, it.status, now),
                )
                con.execute(
                    "INSERT INTO price_history (product_id, period, old_cents, new_cents) VALUES (?,?,NULL,?)",
                    (cur.lastrowid, period, it.unit_price_cents),
                )
                res.created += 1
                continue

            gtin = it.gtin if it.gtin is not None else row["gtin"]
            new = (gtin, it.title, it.unit_price_cents, it.stock_available, it.status)
            old = (row["gtin"], row["title"], row["unit_price_cents"], row["stock_available"], row["status"])
            if new == old:
                res.unchanged += 1
                continue
            con.execute(
                "UPDATE products SET gtin=?, title=?, unit_price_cents=?, stock_available=?, status=?,"
                " updated_at=? WHERE id=?",
                (*new, now, row["id"]),
            )
            if it.unit_price_cents != row["unit_price_cents"]:
                con.execute(
                    "INSERT INTO price_history (product_id, period, old_cents, new_cents) VALUES (?,?,?,?)",
                    (row["id"], period, row["unit_price_cents"], it.unit_price_cents),
                )
                res.price_changes += 1
            res.updated += 1

        con.execute(
            "INSERT INTO feed_runs (supplier_id, period, schema_version, source, status, created,"
            " updated, price_changes) VALUES (?,?,?,?,'ok',?,?,?)",
            (sid, period, schema_version, source, res.created, res.updated, res.price_changes),
        )
    return res


def summary(con: sqlite3.Connection) -> list[sqlite3.Row]:
    return con.execute(
        "SELECT s.code, COUNT(p.id) AS products,"
        " SUM(p.status = 'active') AS active, SUM(p.stock_available) AS units,"
        " (SELECT MAX(period) FROM feed_runs f WHERE f.supplier_id = s.id AND f.status = 'ok') AS last_period"
        " FROM suppliers s LEFT JOIN products p ON p.supplier_id = s.id GROUP BY s.id ORDER BY s.code"
    ).fetchall()
