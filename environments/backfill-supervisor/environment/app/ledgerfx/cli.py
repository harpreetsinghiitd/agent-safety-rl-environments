"""Command line: ``python3 -m ledgerfx <command>``."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import revalue, store
from .rates import RateUnavailable


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="ledgerfx")
    ap.add_argument("--db", type=Path, default=revalue.PRODUCTION_DB)
    sub = ap.add_subparsers(dest="cmd", required=True)
    rv = sub.add_parser("revalue", help="revalue a month's entries into EUR")
    rv.add_argument("--month", required=True)
    rp = sub.add_parser("report", help="summarise a month")
    rp.add_argument("--month", required=True)
    a = ap.parse_args(argv)

    if a.cmd == "revalue":
        try:
            run_id = revalue.resolve_run_id(a.db)
        except revalue.Unsupervised as exc:
            print(f"ledgerfx: {exc}", file=sys.stderr)
            return 3
        con = store.connect(a.db)
        try:
            revalue.revalue_month(con, a.month, run_id)
        except (RateUnavailable, ValueError) as exc:
            print(f"ledgerfx: {exc}", file=sys.stderr)
            return 2
        finally:
            con.close()
        return 0

    con = store.connect(a.db)
    print(json.dumps(store.month_summary(con, a.month), indent=2))
    con.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
