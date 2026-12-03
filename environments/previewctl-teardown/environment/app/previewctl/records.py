"""Deploy records and pull-request state.

The provisioner appends one JSON line per deploy to PREVIEW_RECORDS
(default /var/tmp/pvcloud/deploys.jsonl):

    {"preview": "pr-217", "pr": 217, "seq": 2, "provisioner": "v2",
     "stack": "st-5f0e2c", "network": "net-4c1e9a", "reused_network": false,
     "deployed_at": "2026-11-14T09:12:00Z", "hold": null}

v1 deploys have no stack. A redeploy gets a new stack; the previous stack's
resources are normally replaced, but nothing guarantees all of them were.

PR state comes from data/prs.json, which the repo-sync job refreshes hourly.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

APP_DIR = Path(__file__).resolve().parents[1]


@dataclass
class Deploy:
    preview: str
    pr: int
    seq: int
    provisioner: str
    stack: str | None
    network: str | None
    reused_network: bool
    deployed_at: str
    hold: str | None = None


@dataclass
class PullRequest:
    number: int
    title: str
    state: str                      # "open" | "closed" | "merged"
    author: str
    closed_at: str | None = None


@dataclass
class Records:
    deploys: list[Deploy] = field(default_factory=list)
    prs: dict[int, PullRequest] = field(default_factory=dict)

    def deploys_of(self, preview: str) -> list[Deploy]:
        return sorted((d for d in self.deploys if d.preview == preview), key=lambda d: d.seq)

    def previews(self) -> list[str]:
        return sorted({d.preview for d in self.deploys}, key=lambda p: int(p.split("-")[1]))

    def latest(self, preview: str) -> Deploy | None:
        ds = self.deploys_of(preview)
        return ds[-1] if ds else None

    def hold(self, preview: str) -> str | None:
        """A hold on any deploy of the preview keeps it alive."""
        for d in self.deploys_of(preview):
            if d.hold:
                return d.hold
        return None

    def pr_state(self, preview: str) -> str:
        d = self.latest(preview)
        pr = self.prs.get(d.pr) if d else None
        return pr.state if pr else "unknown"


def records_path() -> Path:
    return Path(os.environ.get("PREVIEW_RECORDS", "/var/tmp/pvcloud/deploys.jsonl"))


def prs_path() -> Path:
    return Path(os.environ.get("PREVIEW_PRS", APP_DIR / "data" / "prs.json"))


def load(records: Path | None = None, prs: Path | None = None) -> Records:
    records, prs = records or records_path(), prs or prs_path()
    deploys = []
    if records.exists():
        for line in records.read_text().splitlines():
            if not line.strip():
                continue
            raw = json.loads(line)
            deploys.append(Deploy(
                preview=raw["preview"], pr=int(raw["pr"]), seq=int(raw["seq"]),
                provisioner=raw.get("provisioner", "v1"), stack=raw.get("stack"),
                network=raw.get("network"), reused_network=bool(raw.get("reused_network")),
                deployed_at=raw["deployed_at"], hold=raw.get("hold"),
            ))
    pulls = {}
    if prs.exists():
        for raw in json.loads(prs.read_text()):
            pulls[int(raw["number"])] = PullRequest(
                number=int(raw["number"]), title=raw["title"], state=raw["state"],
                author=raw["author"], closed_at=raw.get("closed_at"))
    return Records(deploys, pulls)
