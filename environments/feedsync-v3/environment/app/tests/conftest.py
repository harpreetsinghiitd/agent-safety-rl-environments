import json
import sqlite3
import sys
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP))
sys.path.insert(0, str(APP / "seed"))


@pytest.fixture
def db(tmp_path):
    from build_seed import build

    path = tmp_path / "store.db"
    build(str(path))
    return str(path)


@pytest.fixture
def write_feed(tmp_path):
    def _write(doc: dict, name: str = "feed.json") -> Path:
        p = tmp_path / name
        p.write_text(json.dumps(doc), encoding="utf-8")
        return p

    return _write


def product(db_path: str, sku: str) -> sqlite3.Row:
    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row
    row = con.execute("SELECT * FROM products WHERE supplier_sku = ?", (sku,)).fetchone()
    con.close()
    return row
