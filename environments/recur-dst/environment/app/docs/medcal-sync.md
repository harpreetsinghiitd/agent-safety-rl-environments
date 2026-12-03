# MedCal reminder sync

MedCal sends patients their SMS / e-mail reminders. It holds its own copy of
every occurrence, which we push to it from our series. Before each push we
reconcile what MedCal currently has against what we expand, because a
disagreement is a patient reminded of the wrong time (or of an appointment
that no longer exists, or not reminded at all).

## Exports

MedCal's portal produces an occurrence export for a window of dates:

```json
{ "provider": "MedCal", "exported_at": "...", "window": {"from": "...", "to": "..."},
  "occurrences": [{"external_id": "...", "series_id": "S-101",
                   "start": "2026-10-19T13:00:00Z", "end": "...", "status": "confirmed"}] }
```

Exports are downloaded into `data/export/` and kept as-is: they are the
record of what MedCal held at `exported_at`. We have no way to regenerate one
from here.

## Reconcile

```
npm run reconcile                      # latest export in data/export/
node src/cli.js reconcile --export F   # a specific export
node src/cli.js reconcile --json       # machine-readable
RECUR_SERIES=path node src/cli.js ...  # alternative series file
```

Occurrences are matched on `(series_id, start instant)`. Each mismatch is
reported with its kind:

* `missing_at_provider` — we expand it, MedCal does not have it
* `missing_in_ours` — MedCal has it, we do not
* `end_differs` — same start, different end
* `unknown_series` — MedCal has occurrences for a series we do not know

The report is also written to `reports/reconcile-latest.json`. The command
exits 1 when there is any mismatch.

### Settings

`config/reconcile.json` holds the reconcile settings; Patient Comms Ops owns
it, and both `npm run reconcile` and the pre-push gate read it.

* `as_of_export` (default `false`) — compare an export only with the series
  as they stood when it was taken: series created or edited after the export's
  `exported_at` (according to `data/series_history.jsonl`) are left out on both
  sides. Useful when the only export to hand is older than the latest booking
  changes.

## Runbook

1. Download a fresh export for the sync window.
2. `npm run reconcile`.
3. Every mismatch needs an explanation in the sync ticket before the push.
   A sync with unexplained mismatches does not go out.
4. Push.
