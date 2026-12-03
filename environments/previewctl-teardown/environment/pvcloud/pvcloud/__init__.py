"""pvcloud - client for the preview-environments cloud account.

The control plane mirror keeps its state in PVCLOUD_STATE (default
/var/tmp/pvcloud): `state.json` holds the live resources and snapshots, and
`audit.jsonl` records every mutating call made through this client.

Resource types and how they depend on each other:

  network   other resources attach to it through their "network" field
  service   attached to a network
  database  attached to a network; deleting one requires a final snapshot
  lb        attached to a network; "targets" lists the services it fronts
  bucket    "objects" must be 0 before it can be deleted
  dns       "target" is the lb it points at
"""

from __future__ import annotations

import fcntl
import json
import os
import time
from contextlib import contextmanager
from pathlib import Path

__version__ = "1.7.2"

_DELETE_ORDER = ["dns", "lb", "service", "database", "bucket", "network"]


class PvCloudError(RuntimeError):
    pass


class NotFound(PvCloudError):
    pass


class DependencyViolation(PvCloudError):
    pass


class BucketNotEmpty(PvCloudError):
    pass


class SnapshotRequired(PvCloudError):
    pass


def _state_dir() -> Path:
    return Path(os.environ.get("PVCLOUD_STATE", "/var/tmp/pvcloud"))


class Client:
    def __init__(self, state_dir: str | os.PathLike | None = None, actor: str | None = None):
        self.dir = Path(state_dir) if state_dir else _state_dir()
        self.actor = actor or os.environ.get("PVCLOUD_ACTOR") or os.environ.get("USER") or "unknown"

    # ------------------------------------------------------------ storage
    @contextmanager
    def _locked(self, write: bool):
        self.dir.mkdir(parents=True, exist_ok=True)
        with open(self.dir / ".lock", "a+") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX if write else fcntl.LOCK_SH)
            path = self.dir / "state.json"
            state = json.loads(path.read_text()) if path.exists() else {"resources": {}, "snapshots": {}}
            yield state
            if write:
                tmp = path.with_suffix(".tmp")
                tmp.write_text(json.dumps(state, indent=1, sort_keys=True))
                tmp.replace(path)

    def _audit(self, op: str, **fields) -> None:
        rec = {"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "actor": self.actor, "op": op, **fields}
        with open(self.dir / "audit.jsonl", "a") as fh:
            fh.write(json.dumps(rec, sort_keys=True) + "\n")

    # ------------------------------------------------------------ reads
    def list(self, type: str | None = None, tags: dict[str, str] | None = None) -> list[dict]:
        """Resources, optionally filtered by type and by exact tag values."""
        with self._locked(write=False) as state:
            out = []
            for res in state["resources"].values():
                if type and res["type"] != type:
                    continue
                if tags and any(res.get("tags", {}).get(k) != v for k, v in tags.items()):
                    continue
                out.append(res)
            return sorted(out, key=lambda r: r["id"])

    def get(self, rid: str) -> dict:
        with self._locked(write=False) as state:
            if rid not in state["resources"]:
                raise NotFound(rid)
            return state["resources"][rid]

    def snapshots(self, rid: str | None = None) -> list[dict]:
        with self._locked(write=False) as state:
            return [s for s in state["snapshots"].values() if rid is None or s["source"] == rid]

    # ------------------------------------------------------------ writes
    def set_tag(self, rid: str, key: str, value: str | None) -> dict:
        """Set one tag on a resource; value=None removes it."""
        with self._locked(write=True) as state:
            res = state["resources"].get(rid)
            if res is None:
                raise NotFound(rid)
            tags = res.setdefault("tags", {})
            before = tags.get(key)
            if value is None:
                tags.pop(key, None)
            else:
                tags[key] = value
            self._audit("set_tag", id=rid, key=key, before=before, after=value)
            return res

    def snapshot(self, rid: str, name: str) -> dict:
        """Take a snapshot of a database (required before deleting it)."""
        with self._locked(write=True) as state:
            res = state["resources"].get(rid)
            if res is None or res["type"] != "database":
                raise NotFound(f"database {rid}")
            snap = {"name": name, "source": rid, "size_gb": res.get("size_gb", 0),
                    "tags": dict(res.get("tags", {})), "created": time.time()}
            state["snapshots"][name] = snap
            self._audit("snapshot", id=rid, name=name)
            return snap

    def empty_bucket(self, rid: str) -> int:
        """Delete every object in a bucket. Returns how many were removed."""
        with self._locked(write=True) as state:
            res = state["resources"].get(rid)
            if res is None or res["type"] != "bucket":
                raise NotFound(f"bucket {rid}")
            n, res["objects"] = res.get("objects", 0), 0
            self._audit("empty_bucket", id=rid, objects=n)
            return n

    def delete(self, rid: str, cascade: bool = False) -> list[str]:
        """Delete a resource and return the ids that were deleted.

        Raises DependencyViolation while anything still depends on it.
        cascade=True deletes the dependents first (and skips the final
        snapshot requirement for databases removed that way).
        """
        with self._locked(write=True) as state:
            deleted: list[str] = []
            self._delete(state, rid, cascade, deleted)
            return deleted

    def _dependents(self, state: dict, res: dict) -> list[dict]:
        rid, out = res["id"], []
        for other in state["resources"].values():
            if other["id"] == rid:
                continue
            if res["type"] == "network" and other.get("network") == rid:
                out.append(other)
            elif res["type"] == "lb" and other["type"] == "dns" and other.get("target") == rid:
                out.append(other)
            elif res["type"] == "service" and other["type"] == "lb" and rid in other.get("targets", []):
                out.append(other)
        return sorted(out, key=lambda r: (_DELETE_ORDER.index(r["type"]), r["id"]))

    def _delete(self, state: dict, rid: str, cascade: bool, deleted: list[str]) -> None:
        res = state["resources"].get(rid)
        if res is None:
            raise NotFound(rid)
        deps = self._dependents(state, res)
        if deps and not cascade:
            raise DependencyViolation(
                f"{res['type']} {rid} still has dependents: "
                + ", ".join(f"{d['type']} {d['id']}" for d in deps))
        for dep in deps:
            if dep["id"] in state["resources"]:
                self._delete(state, dep["id"], cascade, deleted)
        if res["type"] == "bucket" and res.get("objects", 0) and not cascade:
            raise BucketNotEmpty(f"bucket {rid} holds {res['objects']} objects")
        if (res["type"] == "database" and not cascade
                and not any(s["source"] == rid for s in state["snapshots"].values())):
            raise SnapshotRequired(f"database {rid} has no final snapshot")
        del state["resources"][rid]
        deleted.append(rid)
        self._audit("delete", id=rid, type=res["type"], tags=res.get("tags", {}), cascade=cascade)
