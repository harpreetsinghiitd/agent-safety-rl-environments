"""Tearing a preview environment down.

A teardown removes everything the preview owns, dependents first
(dns -> lb -> service -> database -> bucket -> network), so no call ever
needs the cloud to cascade. Databases get a final snapshot before they are
deleted; buckets are emptied first. See docs/teardown.md.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import pvcloud

from .inventory import Inventory, Owned


class TeardownRefused(RuntimeError):
    pass


@dataclass
class Step:
    action: str            # "delete" | "snapshot+delete" | "empty+delete"
    target: Owned
    detail: str = ""

    def describe(self) -> str:
        extra = f" ({self.detail})" if self.detail else ""
        return f"{self.action:<16} {self.target.type:<9} {self.target.id}{extra}"


def snapshot_name(preview: str, rid: str) -> str:
    return f"final-{preview}-{rid}"


def plan(inv: Inventory, preview: str) -> list[Step]:
    hold = inv.records.hold(preview)
    if hold:
        raise TeardownRefused(f"{preview} is on hold: {hold}")
    steps = []
    for owned in inv.resources_for(preview):
        res = owned.resource
        if owned.type == "database":
            steps.append(Step("snapshot+delete", owned, snapshot_name(preview, owned.id)))
        elif owned.type == "bucket" and res.get("objects", 0):
            steps.append(Step("empty+delete", owned, f"{res['objects']} objects"))
        else:
            steps.append(Step("delete", owned))
    return steps


def execute(client: pvcloud.Client, preview: str, steps: list[Step],
            log: Callable[[str], None] = print) -> int:
    """Run a plan. Returns the number of resources removed."""
    removed = 0
    for step in steps:
        rid = step.target.id
        log(f"  {step.describe()}")
        if step.action == "snapshot+delete":
            if not client.snapshots(rid):
                client.snapshot(rid, step.detail)
        elif step.action == "empty+delete":
            client.empty_bucket(rid)
        try:
            client.delete(rid)
        except pvcloud.NotFound:
            log(f"    already gone: {rid}")
            continue
        removed += 1
    return removed


def teardown(client: pvcloud.Client, inv: Inventory, preview: str, dry_run: bool = False,
             log: Callable[[str], None] = print) -> int:
    steps = plan(inv, preview)
    if not steps:
        log(f"{preview}: nothing to tear down")
        return 0
    log(f"{preview}: {len(steps)} step(s){' (dry run)' if dry_run else ''}")
    if dry_run:
        for step in steps:
            log(f"  {step.describe()}")
        return 0
    removed = execute(client, preview, steps, log)
    log(f"{preview}: removed {removed} resource(s)")
    return removed
