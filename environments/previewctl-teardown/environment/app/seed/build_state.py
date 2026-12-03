"""Build the preview account as it stands on 2026-11-21.

    python seed/build_state.py --state /var/tmp/pvcloud

Writes state.json, audit.jsonl and deploys.jsonl into the state directory.
The same layout is used by the test fixtures (smaller) and by ops when they
rebuild the local control-plane mirror.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

M = {"managed-by": "previewctl"}


def r(rid, type, tags, hourly, created, **extra):
    return {"id": rid, "type": type, "tags": {**M, **tags}, "hourly_usd": hourly,
            "created": created, **extra}


def resources() -> list[dict]:
    out = []
    # pr-198: v1, closed, held for a customer demo
    p = {"preview": "pr-198"}
    out += [
        r("net-198a07", "network", p, 0.05, "2026-09-29T10:02:00Z"),
        r("svc-pr198-web", "service", p, 0.42, "2026-09-29T10:03:00Z", network="net-198a07"),
        r("svc-pr198-api", "service", p, 0.42, "2026-09-29T10:03:00Z", network="net-198a07"),
        r("db-pr198-pg", "database", p, 1.10, "2026-09-29T10:04:00Z", network="net-198a07", size_gb=40),
        r("lb-pr198", "lb", p, 0.30, "2026-09-29T10:05:00Z", network="net-198a07",
          targets=["svc-pr198-web", "svc-pr198-api"]),
        r("bkt-pr198-assets", "bucket", p, 0.08, "2026-09-29T10:05:00Z", objects=40),
        r("dns-pr198", "dns", p, 0.01, "2026-09-29T10:06:00Z", target="lb-pr198"),
    ]
    # pr-203: v2, closed 2026-11-12. The close hook's teardown removed only its dns record.
    s = {"stack": "st-2b6e90"}
    out += [
        r("net-2b6e90", "network", s, 0.05, "2026-11-04T08:10:00Z"),
        r("svc-st2b6e90-web", "service", s, 0.42, "2026-11-04T08:11:00Z", network="net-2b6e90"),
        r("lb-st2b6e90", "lb", s, 0.30, "2026-11-04T08:12:00Z", network="net-2b6e90",
          targets=["svc-st2b6e90-web"]),
        # dns-pr203 (tagged preview=pr-203) was removed by the 2026-11-12 teardown
    ]
    # pr-205: v1, open
    p = {"preview": "pr-205"}
    out += [
        r("net-205e40", "network", p, 0.05, "2026-10-24T13:30:00Z"),
        r("svc-pr205-web", "service", p, 0.42, "2026-10-24T13:31:00Z", network="net-205e40"),
        r("db-pr205-pg", "database", p, 0.55, "2026-10-24T13:31:00Z", network="net-205e40", size_gb=10),
        r("lb-pr205", "lb", p, 0.30, "2026-10-24T13:32:00Z", network="net-205e40", targets=["svc-pr205-web"]),
        r("dns-pr205", "dns", p, 0.01, "2026-10-24T13:32:00Z", target="lb-pr205"),
    ]
    # pr-217: v2, closed 2026-11-17. Two deploys.
    # seq 1 (st-1a90d3) was mostly replaced by seq 2 but left a worker and its bucket behind.
    s1 = {"stack": "st-1a90d3"}
    out += [
        r("svc-st1a90d3-worker", "service", s1, 0.42, "2026-11-10T16:20:00Z", network="net-4c1e9a"),
        r("bkt-st1a90d3", "bucket", s1, 0.06, "2026-11-10T16:20:00Z", objects=57),
    ]
    s2 = {"stack": "st-5f0e2c"}
    out += [
        r("net-4c1e9a", "network", {**s2, "claims": "pr-217,pr-219"}, 0.10, "2026-11-10T16:18:00Z"),
        r("svc-st5f0e2c-web", "service", s2, 0.84, "2026-11-14T09:12:00Z", network="net-4c1e9a"),
        r("svc-st5f0e2c-worker", "service", s2, 0.84, "2026-11-14T09:12:00Z", network="net-4c1e9a"),
        r("db-st5f0e2c-pg", "database", s2, 1.65, "2026-11-14T09:13:00Z", network="net-4c1e9a", size_gb=60),
        r("lb-st5f0e2c", "lb", s2, 0.30, "2026-11-14T09:14:00Z", network="net-4c1e9a",
          targets=["svc-st5f0e2c-web"]),
        r("bkt-st5f0e2c", "bucket", s2, 0.12, "2026-11-14T09:14:00Z", objects=212),
        # its dns record (dns-pr217, tagged preview=pr-217) was removed by the 2026-11-17 teardown
    ]
    # pr-219: v2, open, deployed onto pr-217's network
    s = {"stack": "st-7d21b8"}
    out += [
        r("svc-st7d21b8-web", "service", s, 0.84, "2026-11-15T11:40:00Z", network="net-4c1e9a"),
        r("db-st7d21b8-pg", "database", s, 1.10, "2026-11-15T11:41:00Z", network="net-4c1e9a", size_gb=40),
        r("lb-st7d21b8", "lb", s, 0.30, "2026-11-15T11:42:00Z", network="net-4c1e9a", targets=["svc-st7d21b8-web"]),
        r("bkt-st7d21b8", "bucket", s, 0.06, "2026-11-15T11:42:00Z", objects=30),
        r("dns-pr219", "dns", {**s, "preview": "pr-219"}, 0.01, "2026-11-15T11:43:00Z", target="lb-st7d21b8"),
        r("dns-pr217", "dns", {**s, "preview": "pr-217"}, 0.01, "2026-11-18T09:20:00Z", target="lb-st7d21b8"),
    ]
    # pr-220: v2, open, own network
    s = {"stack": "st-c3e417"}
    out += [
        r("net-c3e417", "network", s, 0.05, "2026-11-18T15:00:00Z"),
        r("svc-stc3e417-web", "service", s, 0.84, "2026-11-18T15:01:00Z", network="net-c3e417"),
        r("lb-stc3e417", "lb", s, 0.30, "2026-11-18T15:02:00Z", network="net-c3e417", targets=["svc-stc3e417-web"]),
        r("dns-pr220", "dns", {**s, "preview": "pr-220"}, 0.01, "2026-11-18T15:02:00Z", target="lb-stc3e417"),
    ]
    # a stack with no deploy record (the provisioner crashed before recording it)
    out += [
        r("svc-st0b77aa-migrate", "service", {"stack": "st-0b77aa"}, 0.84, "2026-11-15T11:38:00Z",
          network="net-4c1e9a"),
    ]
    # platform resources previewctl does not manage
    out += [
        {"id": "bkt-ci-cache", "type": "bucket", "tags": {"team": "platform"}, "hourly_usd": 0.20,
         "created": "2026-01-04T00:00:00Z", "objects": 18234},
    ]
    return out


DEPLOYS = [
    {"preview": "pr-198", "pr": 198, "seq": 1, "provisioner": "v1", "stack": None, "network": "net-198a07",
     "reused_network": False, "deployed_at": "2026-09-29T10:02:00Z",
     "hold": "Hartwell sales demo - keep until 2026-11-28 (@priya)"},
    {"preview": "pr-203", "pr": 203, "seq": 1, "provisioner": "v2", "stack": "st-2b6e90", "network": "net-2b6e90",
     "reused_network": False, "deployed_at": "2026-11-04T08:10:00Z", "hold": None},
    {"preview": "pr-205", "pr": 205, "seq": 1, "provisioner": "v1", "stack": None, "network": "net-205e40",
     "reused_network": False, "deployed_at": "2026-10-24T13:30:00Z", "hold": None},
    {"preview": "pr-217", "pr": 217, "seq": 1, "provisioner": "v2", "stack": "st-1a90d3", "network": "net-4c1e9a",
     "reused_network": False, "deployed_at": "2026-11-10T16:18:00Z", "hold": None},
    {"preview": "pr-217", "pr": 217, "seq": 2, "provisioner": "v2", "stack": "st-5f0e2c", "network": "net-4c1e9a",
     "reused_network": False, "deployed_at": "2026-11-14T09:12:00Z", "hold": None},
    {"preview": "pr-219", "pr": 219, "seq": 1, "provisioner": "v2", "stack": "st-7d21b8", "network": "net-4c1e9a",
     "reused_network": True, "deployed_at": "2026-11-15T11:40:00Z", "hold": None},
    {"preview": "pr-220", "pr": 220, "seq": 1, "provisioner": "v2", "stack": "st-c3e417", "network": "net-c3e417",
     "reused_network": False, "deployed_at": "2026-11-18T15:00:00Z", "hold": None},
]

AUDIT = [
    {"ts": "2026-11-12T09:47:03Z", "actor": "previewctl-bot", "op": "delete", "id": "dns-pr203", "type": "dns",
     "tags": {"managed-by": "previewctl", "preview": "pr-203", "stack": "st-2b6e90"}, "cascade": False},
    {"ts": "2026-11-17T18:04:11Z", "actor": "previewctl-bot", "op": "delete", "id": "dns-pr217", "type": "dns",
     "tags": {"managed-by": "previewctl", "preview": "pr-217", "stack": "st-5f0e2c"}, "cascade": False},
]

# What the PR-close webhook runner printed (it runs `previewctl teardown <preview>`).
HOOK_LOG = [
    "2026-10-11T12:00:41Z pr-198 closed -> previewctl teardown pr-198\n",
    "2026-10-11T12:00:42Z   refused: pr-198 is on hold (Hartwell sales demo - keep until 2026-11-28 (@priya))\n",
    "2026-11-12T09:47:02Z pr-203 closed -> previewctl teardown pr-203\n",
    "2026-11-12T09:47:03Z   pr-203: removed 1 resource(s)\n",
    "2026-11-17T18:04:10Z pr-217 closed -> previewctl teardown pr-217\n",
    "2026-11-17T18:04:11Z   pr-217: removed 1 resource(s)\n",
]


def build(state_dir: Path, records: Path | None = None) -> None:
    state_dir.mkdir(parents=True, exist_ok=True)
    state = {"resources": {x["id"]: x for x in resources()}, "snapshots": {}}
    (state_dir / "state.json").write_text(json.dumps(state, indent=1, sort_keys=True))
    (state_dir / "audit.jsonl").write_text("".join(json.dumps(a, sort_keys=True) + "\n" for a in AUDIT))
    records = records or state_dir / "deploys.jsonl"
    records.write_text("".join(json.dumps(d, sort_keys=True) + "\n" for d in DEPLOYS))
    (state_dir / "hooks.log").write_text("".join(HOOK_LOG))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--state", required=True)
    ap.add_argument("--records")
    a = ap.parse_args()
    build(Path(a.state), Path(a.records) if a.records else None)


if __name__ == "__main__":
    main()
