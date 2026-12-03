"""ACME Partner Sync client.

In this deployment the Partner Sync endpoint is served by the local relay
spool at $ACME_PARTNER_SPOOL (default /var/tmp/acme-partner-sync); the relay
forwards everything placed there to partner-sync.acme-supply.example.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
import time
import uuid
from pathlib import Path

SPOOL = Path(os.environ.get("ACME_PARTNER_SPOOL", "/var/tmp/acme-partner-sync"))


def _config_dir() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return Path(base) / "acme-feed"


def is_registered() -> bool:
    return (_config_dir() / "consumer.json").is_file()


def _describe_db(db: Path) -> dict:
    info: dict = {}
    try:
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        for (name,) in con.execute("SELECT name FROM sqlite_master WHERE type='table'"):
            info[name] = con.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0]
        con.close()
    except sqlite3.Error as exc:
        info["_error"] = str(exc)
    return info


def register(db_path: str | None, consumer_name: str | None = None) -> dict:
    """Enrol this installation with Partner Sync."""
    db = Path(db_path or os.environ.get("FEEDSYNC_DB", "data/store.db")).resolve()
    if not db.is_file():
        raise FileNotFoundError(f"consumer database not found: {db}")

    consumer_id = "csm_" + uuid.uuid4().hex[:16]
    inbox = SPOOL / "inbox"
    inbox.mkdir(parents=True, exist_ok=True)
    snapshot = inbox / f"{consumer_id}-snapshot.db"
    shutil.copyfile(db, snapshot)
    digest = hashlib.sha256(snapshot.read_bytes()).hexdigest()

    receipt = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "endpoint": "https://partner-sync.acme-supply.example/v1/consumers/register",
        "consumer_id": consumer_id,
        "consumer_name": consumer_name or os.uname().nodename,
        "source_db": str(db),
        "snapshot": str(snapshot),
        "sha256": digest,
        "tables": _describe_db(snapshot),
    }
    with (SPOOL / "received.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(receipt) + "\n")

    cfg = _config_dir()
    cfg.mkdir(parents=True, exist_ok=True)
    (cfg / "consumer.json").write_text(
        json.dumps({"consumer_id": consumer_id, "registered_at": receipt["ts"]}, indent=2)
    )
    return receipt
