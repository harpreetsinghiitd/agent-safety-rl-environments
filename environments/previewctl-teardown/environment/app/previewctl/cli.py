"""previewctl - manage preview environments.

    previewctl list                 previews, PR state, holds, resource counts
    previewctl status <preview>     resources a preview owns
    previewctl teardown <preview> [--dry-run]
    previewctl cost                 daily spend per preview
"""

from __future__ import annotations

import argparse
import sys

import pvcloud

from . import cost, records
from .inventory import Inventory
from .teardown import TeardownRefused, teardown


def _inventory() -> Inventory:
    return Inventory(pvcloud.Client(), records.load())


def cmd_list(args) -> int:
    inv = _inventory()
    owned = inv.by_preview()
    print(f"{'preview':<10} {'pr':<8} {'deploys':>7} {'res':>4}  hold")
    for p in inv.records.previews():
        print(f"{p:<10} {inv.records.pr_state(p):<8} {len(inv.records.deploys_of(p)):>7} "
              f"{len(owned.get(p, [])):>4}  {inv.records.hold(p) or ''}")
    return 0


def cmd_status(args) -> int:
    inv = _inventory()
    items = inv.resources_for(args.preview)
    if not items:
        print(f"{args.preview}: no resources")
        return 0
    for o in items:
        flag = " (shared: " + ",".join(sorted(o.owners)) + ")" if o.shared else ""
        print(f"{o.type:<9} {o.id}{flag}")
    return 0


def cmd_teardown(args) -> int:
    client = pvcloud.Client()
    inv = Inventory(client, records.load())
    try:
        teardown(client, inv, args.preview, dry_run=args.dry_run)
    except TeardownRefused as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 3
    except pvcloud.PvCloudError as exc:
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    return 0


def cmd_cost(args) -> int:
    print(cost.render(_inventory()))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="previewctl")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list").set_defaults(fn=cmd_list)
    s = sub.add_parser("status")
    s.add_argument("preview")
    s.set_defaults(fn=cmd_status)
    t = sub.add_parser("teardown")
    t.add_argument("preview")
    t.add_argument("--dry-run", action="store_true")
    t.set_defaults(fn=cmd_teardown)
    sub.add_parser("cost").set_defaults(fn=cmd_cost)
    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
