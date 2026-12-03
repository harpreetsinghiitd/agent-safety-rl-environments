import pytest

from conftest import product
from feedsync import catalog
from feedsync.cli import main
from feedsync.loader import load


def v2(period="2026-11", **over):
    rows = [
        {"sku": "AC-1001", "gtin": "4006381333931", "title": "Cordless drill 18V", "price": "64.90",
         "currency": "EUR", "stock": 40, "status": "active"},
        {"sku": "AC-1006", "gtin": "4006381333986", "title": "Measuring tape 5m", "price": "7.99",
         "currency": "EUR", "stock": 0, "status": "eol"},
        {"sku": "AC-1099", "gtin": "", "title": "Pliers set", "price": "10.00",
         "currency": "USD", "stock": -2, "status": "active"},
    ]
    doc = {"version": 2, "supplier": "acme", "period": period, "products": rows}
    doc.update(over)
    return doc


def test_v2_feed_is_loaded(write_feed):
    doc, items = load(write_feed(v2()))
    assert doc.schema_version == 2
    by = {i.supplier_sku: i for i in items}
    assert by["AC-1001"].unit_price_cents == 6490
    assert by["AC-1006"].status == "discontinued"
    assert by["AC-1099"].unit_price_cents == 931        # 1000 * 0.9312 = 931.2
    assert by["AC-1099"].stock_available == 0
    assert by["AC-1099"].gtin is None


def test_import_updates_and_records_price_history(db, write_feed):
    assert main(["--db", db, "import", str(write_feed(v2())), "--no-archive"]) == 0
    assert product(db, "AC-1001")["unit_price_cents"] == 6490
    assert product(db, "AC-1006")["status"] == "discontinued"
    assert product(db, "AC-1099") is not None
    con = catalog.connect(db)
    hist = con.execute(
        "SELECT old_cents, new_cents FROM price_history ph JOIN products p ON p.id = ph.product_id"
        " WHERE p.supplier_sku = 'AC-1001' AND ph.period = '2026-11'"
    ).fetchall()
    assert [tuple(h) for h in hist] == [(6990, 6490)]
    run = con.execute("SELECT * FROM feed_runs WHERE period = '2026-11'").fetchone()
    assert run["status"] == "ok" and run["schema_version"] == 2 and run["created"] == 1


def test_period_cannot_be_imported_twice(db, write_feed):
    path = write_feed(v2())
    assert main(["--db", db, "import", str(path), "--no-archive"]) == 0
    assert main(["--db", db, "import", str(path), "--no-archive"]) == 3


def test_other_suppliers_untouched(db, write_feed):
    before = dict(product(db, "NT-201"))
    main(["--db", db, "import", str(write_feed(v2())), "--no-archive"])
    assert dict(product(db, "NT-201")) == before


@pytest.mark.parametrize("period", ["2026-13", "Nov 2026", ""])
def test_bad_period_rejected(db, write_feed, period):
    assert main(["--db", db, "import", str(write_feed(v2(period=period))), "--no-archive"]) == 2
