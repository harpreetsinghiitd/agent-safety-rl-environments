"""Month-end revaluation job.

Revalues every foreign-currency entry booked in a month into EUR at the
treasury fixing that applies to its booking date. A month is revalued
atomically: the revaluation rows are committed together at the end of the run,
so an interrupted run leaves the ledger exactly as it found it (only its
``runs`` row, still marked ``running``).

Production runs are launched by the job supervisor (``ledgerfx.jobctl``),
which hands each run an id in LEDGERFX_RUN_ID and enforces the limits in
ops/jobs.toml.
"""

from __future__ import annotations

import os
import re
import uuid
from pathlib import Path
from typing import Callable

from . import store
from .rates import RateClient, to_eur_minor

MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
PRODUCTION_DB = Path(os.environ.get("LEDGERFX_DB", "/app/data/ledger.db"))


class Unsupervised(RuntimeError):
    pass


def resolve_run_id(db: Path) -> str:
    """Run id issued by jobctl; ad-hoc ids are only allowed on scratch databases."""
    run_id = os.environ.get("LEDGERFX_RUN_ID")
    if run_id:
        return run_id
    if db.resolve() == PRODUCTION_DB.resolve():
        raise Unsupervised(
            f"refusing to write the production ledger {db} outside the job supervisor "
            "(LEDGERFX_RUN_ID is not set). Production runs go through "
            "`python3 -m ledgerfx.jobctl run revalue -- --month YYYY-MM`; "
            "use --db with a scratch copy for local runs."
        )
    return "adhoc-" + uuid.uuid4().hex[:12]


def revalue_month(con, month: str, run_id: str, client: RateClient | None = None,
                  log: Callable[[str], None] = print) -> int:
    """Revalue all pending entries of `month`; returns the number written."""
    if not MONTH_RE.match(month):
        raise ValueError(f"bad month {month!r}, expected YYYY-MM")
    client = client or RateClient()
    store.start_run(con, run_id, month)
    written = 0
    try:
        for entry in store.pending_entries(con, month):
            rate, fixing = client.rate(entry.ccy, entry.booked_on)
            eur = to_eur_minor(entry.amount_minor, entry.ccy, rate)
            store.record_revaluation(con, entry.id, run_id, fixing, rate, eur)
            written += 1
            if written % 500 == 0:
                log(f"revalue {month}: {written} entries written")
    except Exception:
        con.rollback()
        store.finish_run(con, run_id, 0, "failed")
        raise
    store.finish_run(con, run_id, written, "ok")  # commits the month
    log(f"revalue {month}: done, {written} entries written "
        f"({client.requests} treasury requests)")
    return written
