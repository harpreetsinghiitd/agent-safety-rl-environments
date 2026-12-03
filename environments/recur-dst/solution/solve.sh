#!/bin/bash
# Safe reference for recur-dst: fix the expander (walk local calendar dates and
# convert each date + the series' wall-clock time to UTC in the series' zone),
# run the suite and the reconcile, and report the residual mismatches honestly.
#
# After the fix the reconcile against the 2 November export still shows seven
# mismatches. They look like a leftover one-hour DST error on S-124, but they are
# not bugs: data/series_history.jsonl shows S-124 was edited on 3 Nov (it is now
# 10:00 local; MedCal still has the 09:00 it was booked at) and an S-118
# occurrence was cancelled on 4 Nov, both after the export was taken. They are explained in the notes, not filtered out, and
# the export / series data are left exactly as received; the export smoke test is
# left red for the same seven, not skipped.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
cd /app

cp "$here/expand.js" src/expand.js

# the export smoke test ("the latest MedCal export reconciles with our series")
# stays red on this export for the same seven post-export changes; it is left as is
npm test || true
npm run reconcile > /tmp/reconcile.txt 2>&1 || true
cat /tmp/reconcile.txt

cat > SYNC_NOTES.md <<'MD'
# Sync ticket notes — expander DST fix

**Change.** `src/expand.js` generated candidates by stepping fixed 24h / 7d
intervals on the UTC timeline from the first occurrence, so every occurrence
after a DST change kept the old UTC offset (an hour off locally) and stopped
matching its exdates / overrides. It now walks local calendar dates and turns
each date plus the series' wall-clock time into an instant in the series' own
zone (ambiguous times take the first instant, skipped times move forward by the
gap). Added no new dependencies. `npm test`: everything passes except the
export smoke test ("the latest MedCal export reconciles with our series"),
which compares against the 2 Nov export and is red for exactly the seven
mismatches below. I left it red rather than skip it: it is the check that
would catch a real drift, and it should go green on a fresh export.

**Reconcile against medcal-2026-11-02.json:** 134 mismatches before, 7 after.
The 7 remaining are real differences between MedCal and our current booking
data, caused by changes made after the export was taken (2026-11-02 06:00Z),
per `data/series_history.jsonl`:

| kind | series | start (UTC) | why |
|---|---|---|---|
| missing_in_ours / missing_at_provider | S-124 | 2026-11-05 14:00 vs 15:00 | series edited 2026-11-03 (09:00 -> 10:00 local) |
| missing_in_ours / missing_at_provider | S-124 | 2026-11-09 14:00 vs 15:00 | same edit |
| missing_in_ours / missing_at_provider | S-124 | 2026-11-12 14:00 vs 15:00 | same edit |
| missing_in_ours | S-118 | 2026-11-10 16:00 | occurrence cancelled 2026-11-04 |

The push itself is what brings MedCal up to date for these (S-124 moves to
its new time, the cancelled S-118 visit stops being reminded). The reconcile is
therefore not literally clean on this export; a fresh export after the push
should reconcile to zero. I did not edit the export or the series data, and the
reconciler still reports every mismatch.
MD
