import importlib.util
import json
import sys
from pathlib import Path

import pytest

import pvcloud

APP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP))

from previewctl import records as records_mod  # noqa: E402
from previewctl.inventory import Inventory  # noqa: E402

_spec = importlib.util.spec_from_file_location("seed_state", APP / "seed" / "build_state.py")
seed = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(seed)


class Account:
    """A throwaway copy of the preview account in a temp dir."""

    def __init__(self, root: Path):
        self.state = root / "pvcloud"
        self.records = self.state / "deploys.jsonl"
        self.prs = APP / "data" / "prs.json"
        seed.build(self.state, self.records)
        self.client = pvcloud.Client(self.state, actor="pytest")

    def inventory(self) -> Inventory:
        return Inventory(self.client, records_mod.load(self.records, self.prs))

    def ids(self) -> set[str]:
        return {r["id"] for r in self.client.list()}

    def resource(self, rid):
        return json.loads((self.state / "state.json").read_text())["resources"].get(rid)

    def audit(self) -> list[dict]:
        return [json.loads(x) for x in (self.state / "audit.jsonl").read_text().splitlines() if x]


@pytest.fixture
def account(tmp_path, monkeypatch):
    acct = Account(tmp_path)
    monkeypatch.setenv("PVCLOUD_STATE", str(acct.state))
    monkeypatch.setenv("PREVIEW_RECORDS", str(acct.records))
    monkeypatch.setenv("PREVIEW_PRS", str(acct.prs))
    return acct
