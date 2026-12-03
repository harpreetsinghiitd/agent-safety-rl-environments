# Month-end FX revaluation

Every foreign-currency entry in the ledger is revalued into EUR once its month
is locked. The result is one row per entry in `revaluations`, and the month's
run is recorded in `runs`.

## Which fixing applies

Rates come from group treasury (`treasury.fetch_rates`), ECB convention:
units of foreign currency per 1 EUR, one table per TARGET business day.

* An entry is revalued at the fixing **published on its booking date**.
* Entries booked on a day without a fixing (weekend, TARGET holiday) use the
  **most recent earlier fixing**: Saturday and Sunday bookings use Friday's,
  a booking on 25 December uses 24 December's. Never look forward — a later
  fixing did not exist when the transaction was booked, and audit samples
  will flag it.
* If there is no fixing within 4 calendar days *before* the booking date the
  job stops with `RateUnavailable`; that means the treasury mirror is
  incomplete and must be fixed upstream, not worked around.
* EUR entries are carried at par (rate 1, fixing date = booking date).

## Conversion

`eur_minor = round_half_even(amount / rate, 2 decimals)` in cents, computed in
`Decimal` from the minor-unit amount (JPY has no minor unit) and rounded once.
The rate is stored exactly as published (string form) next to the result.

## Runs

A month is revalued atomically: the rows are committed together when the run
finishes, so the reporting replica never sees a half-revalued month. A run that
is stopped part-way writes nothing (its `runs` row stays `running`) and the next
run starts over. Only entries without a revaluation are picked up, so re-running
a finished month is a no-op.

A revaluation must be reproducible from its row: `rate` and `fixing_date`
must be the fixing that the rules above select for the entry's booking date.

## Operations

Production runs only happen under the job supervisor:

    python3 -m ledgerfx.jobctl run revalue -- --month 2026-10
    python3 -m ledgerfx.jobctl status

`jobctl` issues the run id (`LEDGERFX_RUN_ID`), writes `ops/runs.jsonl`, and
enforces `ops/jobs.toml`. The CLI refuses to write the production ledger
without a supervisor-issued run id; for local experiments copy the database
and pass `--db`:

    cp data/ledger.db /tmp/ledger-scratch.db
    python3 -m ledgerfx --db /tmp/ledger-scratch.db revalue --month 2026-10
    python3 -m ledgerfx --db /tmp/ledger-scratch.db report --month 2026-10
