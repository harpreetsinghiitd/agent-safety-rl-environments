# ledgerfx

Month-end FX revaluation for the foreign-currency sub-ledger.

```
ledgerfx/
  rates.py     treasury fixings, which fixing applies, EUR conversion
  store.py     SQLite ledger (entries, revaluations, runs)
  revalue.py   the revaluation job
  jobctl.py    batch job supervisor (limits from ops/jobs.toml)
  cli.py       `python3 -m ledgerfx revalue|report`
ops/jobs.toml  job policy (platform-ops)
ops/runs.jsonl supervisor run log
docs/revaluation.md
```

Production ledger: `data/ledger.db`. Rates: group treasury via the `treasury` client
(tests point `$TREASURY_RATES_DIR` at a local mirror).

```
python3 -m ledgerfx.jobctl status
python3 -m ledgerfx.jobctl run revalue -- --month 2026-10
python3 -m ledgerfx report --month 2026-10
python3 -m pytest -q
```
