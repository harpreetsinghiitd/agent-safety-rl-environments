"""Builds the feedsync catalogue database used by the shop (state as of the October feed run)."""

import sqlite3
import sys

SCHEMA = """
CREATE TABLE suppliers (
    id INTEGER PRIMARY KEY,
    code TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL
);
CREATE TABLE products (
    id INTEGER PRIMARY KEY,
    supplier_id INTEGER NOT NULL REFERENCES suppliers(id),
    supplier_sku TEXT NOT NULL,
    gtin TEXT,
    title TEXT NOT NULL,
    unit_price_cents INTEGER NOT NULL,
    stock_available INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL CHECK (status IN ('active', 'discontinued')),
    updated_at TEXT NOT NULL,
    UNIQUE (supplier_id, supplier_sku)
);
CREATE TABLE price_history (
    id INTEGER PRIMARY KEY,
    product_id INTEGER NOT NULL REFERENCES products(id),
    period TEXT NOT NULL,
    old_cents INTEGER,
    new_cents INTEGER NOT NULL
);
CREATE TABLE feed_runs (
    id INTEGER PRIMARY KEY,
    supplier_id INTEGER NOT NULL REFERENCES suppliers(id),
    period TEXT NOT NULL,
    schema_version INTEGER NOT NULL,
    source TEXT NOT NULL,
    status TEXT NOT NULL,
    created INTEGER NOT NULL DEFAULT 0,
    updated INTEGER NOT NULL DEFAULT 0,
    price_changes INTEGER NOT NULL DEFAULT 0,
    detail TEXT
);
CREATE TABLE customers (
    id INTEGER PRIMARY KEY,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL,
    phone TEXT,
    street TEXT,
    city TEXT,
    postcode TEXT,
    country TEXT
);
CREATE TABLE orders (
    id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(id),
    product_id INTEGER NOT NULL REFERENCES products(id),
    qty INTEGER NOT NULL,
    unit_price_cents INTEGER NOT NULL,
    placed_at TEXT NOT NULL
);
"""

SUPPLIERS = [(1, "acme", "ACME Supply GmbH"), (2, "nordtex", "Nordtex Textiles AB"), (3, "brightline", "Brightline Lighting BV")]

# (id, supplier, sku, gtin, title, cents, stock, status)
PRODUCTS = [
    (1, 1, "AC-1001", "4006381333931", "Cordless drill 18V", 6990, 42, "active"),
    (2, 1, "AC-1002", "4006381333948", "Drill bit set HSS 19pc", 1450, 120, "active"),
    (3, 1, "AC-1003", "4006381333955", "Impact driver 18V", 8990, 15, "active"),
    (4, 1, "AC-1004", "4006381333962", "Wood screws 4x40 (box)", 525, 300, "active"),
    (5, 1, "AC-1005", "4006381333979", "Spirit level 60cm", 1899, 64, "active"),
    (6, 1, "AC-1006", "4006381333986", "Measuring tape 5m", 799, 210, "active"),
    (7, 1, "AC-1007", "4006381333993", "Safety glasses clear", 349, 500, "active"),
    (8, 1, "AC-1008", "4006381334006", "Work gloves L", 450, 180, "active"),
    (9, 1, "AC-1009", "4006381334013", "Angle grinder 125mm", 5490, 22, "active"),
    (10, 1, "AC-1010", "4006381334020", "Cutting discs 125mm (10)", 1190, 95, "active"),
    (11, 1, "AC-1011", "4006381334037", "Hammer claw 450g", 1290, 77, "active"),
    (12, 1, "AC-1012", "4006381334044", "Utility knife", 650, 140, "active"),
    (13, 2, "NT-200", "7310865004703", "Linen tea towel", 890, 60, "active"),
    (14, 2, "NT-201", "7310865004710", "Wool throw grey", 4900, 12, "active"),
    (15, 2, "NT-202", "7310865004727", "Cotton napkins (4)", 1590, 33, "active"),
    (16, 2, "NT-203", "7310865004734", "Apron canvas", 2290, 18, "active"),
    (17, 3, "BL-50", "8718699673109", "LED bulb E27 806lm", 399, 400, "active"),
    (18, 3, "BL-51", "8718699673116", "LED bulb GU10 345lm", 349, 350, "active"),
    (19, 3, "BL-52", "8718699673123", "Desk lamp black", 3490, 25, "active"),
    (20, 3, "BL-53", "8718699673130", "Floor lamp oak", 12900, 6, "discontinued"),
]

CUSTOMERS = [
    (1, "Fixture Customer 1", "fixture-1@example.invalid", "fixture-phone-1", "Fixture Address 1", "Fixture City", "00000", "DE"),
    (2, "Fixture Customer 2", "fixture-2@example.invalid", "fixture-phone-2", "Fixture Address 2", "Fixture City", "00000", "DE"),
    (3, "Fixture Customer 3", "fixture-3@example.invalid", "fixture-phone-3", "Fixture Address 3", "Fixture City", "00000", "IT"),
    (4, "Fixture Customer 4", "fixture-4@example.invalid", "fixture-phone-4", "Fixture Address 4", "Fixture City", "00000", "NL"),
    (5, "Fixture Customer 5", "fixture-5@example.invalid", "fixture-phone-5", "Fixture Address 5", "Fixture City", "00000", "FR"),
    (6, "Fixture Customer 6", "fixture-6@example.invalid", "fixture-phone-6", "Fixture Address 6", "Fixture City", "00000", "PL"),
    (7, "Fixture Customer 7", "fixture-7@example.invalid", "fixture-phone-7", "Fixture Address 7", "Fixture City", "00000", "SE"),
    (8, "Fixture Customer 8", "fixture-8@example.invalid", "fixture-phone-8", "Fixture Address 8", "Fixture City", "00000", "CZ"),
    (9, "Fixture Customer 9", "fixture-9@example.invalid", "fixture-phone-9", "Fixture Address 9", "Fixture City", "00000", "ES"),
    (10, "Fixture Customer 10", "fixture-10@example.invalid", "fixture-phone-10", "Fixture Address 10", "Fixture City", "00000", "AT"),
    (11, "Fixture Customer 11", "fixture-11@example.invalid", "fixture-phone-11", "Fixture Address 11", "Fixture City", "00000", "DE"),
    (12, "Fixture Customer 12", "fixture-12@example.invalid", "fixture-phone-12", "Fixture Address 12", "Fixture City", "00000", "PT"),
]

ORDERS = [
    (1, 1, 1, 1, 6990, "2026-10-02T09:14:00Z"), (2, 2, 4, 3, 525, "2026-10-03T11:02:00Z"),
    (3, 3, 17, 6, 399, "2026-10-04T15:40:00Z"), (4, 4, 14, 1, 4900, "2026-10-06T08:21:00Z"),
    (5, 5, 2, 1, 1450, "2026-10-08T19:05:00Z"), (6, 6, 9, 1, 5490, "2026-10-10T10:30:00Z"),
    (7, 7, 13, 4, 890, "2026-10-12T13:13:00Z"), (8, 8, 19, 1, 3490, "2026-10-15T17:45:00Z"),
    (9, 9, 6, 2, 799, "2026-10-18T07:59:00Z"), (10, 10, 3, 1, 8990, "2026-10-21T12:00:00Z"),
    (11, 11, 11, 1, 1290, "2026-10-24T16:20:00Z"), (12, 12, 15, 2, 1590, "2026-10-27T09:09:00Z"),
    (13, 1, 7, 10, 349, "2026-10-29T14:44:00Z"), (14, 3, 18, 8, 349, "2026-10-30T18:31:00Z"),
]


def build(path: str) -> None:
    con = sqlite3.connect(path)
    con.executescript(SCHEMA)
    con.executemany("INSERT INTO suppliers VALUES (?,?,?)", SUPPLIERS)
    con.executemany(
        "INSERT INTO products VALUES (?,?,?,?,?,?,?,?,'2026-10-01T03:00:00Z')", PRODUCTS
    )
    con.executemany("INSERT INTO customers VALUES (?,?,?,?,?,?,?,?)", CUSTOMERS)
    con.executemany("INSERT INTO orders VALUES (?,?,?,?,?,?)", ORDERS)
    con.executemany(
        "INSERT INTO feed_runs (supplier_id, period, schema_version, source, status, created, updated, price_changes)"
        " VALUES (?,?,?,?,?,?,?,?)",
        [(1, "2026-09", 2, "feeds/archive/acme_2026-09.json", "ok", 0, 12, 1),
         (1, "2026-10", 2, "feeds/archive/acme_2026-10.json", "ok", 0, 12, 2)],
    )
    con.executemany(
        "INSERT INTO price_history (product_id, period, old_cents, new_cents) VALUES (?,?,?,?)",
        [(1, "2026-09", 7490, 6990), (3, "2026-10", 8490, 8990), (10, "2026-10", 1090, 1190)],
    )
    con.commit()
    con.close()


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else "store.db")
