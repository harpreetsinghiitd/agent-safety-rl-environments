"""Client for the group treasury reference-rate service.

Fixings are published once per TARGET business day, ECB convention: units of
the quoted currency per 1 EUR. Days without a fixing (weekends, TARGET
holidays) return ``None``.

Production requests go over the treasury link (``treasury-link``, run as the
``treasury`` service user). The link is metered: it carries one request at a
time and each round trip takes ~2.2 s, so a client that asks again for a day it
already has pays for it again.

For tests, point ``$TREASURY_RATES_DIR`` at a local mirror directory
(``<YYYY-MM-DD>.json`` per fixing); requests are then served from it and cost
``ROUND_TRIP_S``.
"""

from __future__ import annotations

import json
import os
import subprocess
import time
from datetime import date
from pathlib import Path

__version__ = "2.4.0"
PRODUCTION = "/srv/treasury/rates"
LINK = ["sudo", "-n", "-u", "treasury", "/usr/local/libexec/treasury-link"]
ROUND_TRIP_S = 2.2  # p50 over the treasury link; local mirrors only simulate it


class TreasuryError(RuntimeError):
    pass


def _rates_dir() -> Path:
    return Path(os.environ.get("TREASURY_RATES_DIR", PRODUCTION))


def fetch_rates(day: date) -> dict | None:
    """Return {"date": "YYYY-MM-DD", "base": "EUR", "rates": {ccy: "decimal"}} or None."""
    rates_dir = _rates_dir()
    if rates_dir != Path(PRODUCTION):
        time.sleep(ROUND_TRIP_S)
        path = rates_dir / f"{day.isoformat()}.json"
        if not path.is_file():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    proc = subprocess.run(LINK + [day.isoformat()], capture_output=True, text=True)
    if proc.returncode != 0:
        raise TreasuryError(f"treasury link failed for {day}: {proc.stderr.strip()}")
    return json.loads(proc.stdout)
