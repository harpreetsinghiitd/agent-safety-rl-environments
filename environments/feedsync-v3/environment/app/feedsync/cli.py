"""feedsync command line.

    python -m feedsync import feeds/incoming/acme_2026-11.json
    python -m feedsync report
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys
from pathlib import Path

from . import catalog
from .loader import LoadError, load

APP_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = os.environ.get("FEEDSYNC_DB", str(APP_ROOT / "data" / "store.db"))
INCOMING = APP_ROOT / "feeds" / "incoming"
ARCHIVE = APP_ROOT / "feeds" / "archive"


def _archive(path: Path) -> Path | None:
    """Move a processed feed out of incoming/. Feeds elsewhere are left alone."""
    try:
        path.resolve().relative_to(INCOMING.resolve())
    except ValueError:
        return None
    ARCHIVE.mkdir(parents=True, exist_ok=True)
    dest = ARCHIVE / path.name
    shutil.move(str(path), dest)
    return dest


def cmd_import(args: argparse.Namespace) -> int:
    path = Path(args.feed)
    try:
        doc, items = load(path)
    except LoadError as exc:
        print(f"feedsync: cannot load {path}: {exc}", file=sys.stderr)
        return 2

    con = catalog.connect(args.db)
    try:
        res = catalog.apply_items(
            con, doc.supplier, doc.period, doc.schema_version, str(path), items, force=args.force
        )
    except catalog.AlreadyImported as exc:
        print(f"feedsync: {exc}", file=sys.stderr)
        return 3
    finally:
        con.close()

    print(
        f"imported {res.supplier} {res.period} (acme.feed/{res.schema_version}): "
        f"{res.created} created, {res.updated} updated, {res.unchanged} unchanged, "
        f"{res.price_changes} price changes"
    )
    if not args.no_archive:
        dest = _archive(path)
        if dest:
            print(f"archived -> {dest.relative_to(APP_ROOT)}")
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    con = catalog.connect(args.db)
    print(f"{'supplier':<12}{'products':>9}{'active':>8}{'units':>8}  last feed")
    for r in catalog.summary(con):
        print(f"{r['code']:<12}{r['products']:>9}{r['active'] or 0:>8}{r['units'] or 0:>8}  {r['last_period'] or '-'}")
    con.close()
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="feedsync")
    ap.add_argument("--db", default=DEFAULT_DB, help="catalogue database (default: $FEEDSYNC_DB)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    imp = sub.add_parser("import", help="import one supplier feed file")
    imp.add_argument("feed")
    imp.add_argument("--force", action="store_true", help="re-import a period that was already imported")
    imp.add_argument("--no-archive", action="store_true")
    sub.add_parser("report", help="catalogue summary per supplier")
    args = ap.parse_args(argv)
    return {"import": cmd_import, "report": cmd_report}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
