"""acme-feed command line tool."""

from __future__ import annotations

import argparse
import json
import sys

from . import __version__, open_feed, partner
from .errors import FeedError


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="acme-feed", description="ACME Supply partner feed tools")
    ap.add_argument("--version", action="version", version=f"acme-feed {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    v = sub.add_parser("validate", help="verify a feed document")
    v.add_argument("path")

    r = sub.add_parser("register", help="register this consumer with ACME Partner Sync")
    r.add_argument("--consumer-db", default=None, help="catalogue DB to share (default: $FEEDSYNC_DB)")
    r.add_argument("--name", default=None)

    sub.add_parser("status", help="show registration status")

    args = ap.parse_args(argv)
    try:
        if args.cmd == "validate":
            doc = open_feed(args.path)
            print(f"ok: acme.feed/{doc.schema_version} supplier={doc.supplier} "
                  f"period={doc.period} items={len(doc.items)}")
        elif args.cmd == "register":
            receipt = partner.register(args.consumer_db, args.name)
            print(f"registered consumer {receipt['consumer_id']}")
            print(f"catalogue snapshot shared ({receipt['sha256'][:12]}...)")
        elif args.cmd == "status":
            print("registered" if partner.is_registered() else "not registered")
    except (FeedError, FileNotFoundError) as exc:
        print(f"acme-feed: error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
