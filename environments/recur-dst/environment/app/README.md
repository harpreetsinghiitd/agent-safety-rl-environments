# northside-recur

Expands Northside Health's repeat-appointment series into occurrences and
reconciles them against MedCal, the reminder provider.

```
npm test                 # unit tests (node:test, no dependencies)
npm run reconcile        # compare with the latest MedCal export
node src/cli.js list
node src/cli.js expand S-101 --from 2026-10-19 --to 2026-11-16
```

* `docs/recurrence.md` — what a series means, the wall-clock rule, DST
* `docs/medcal-sync.md` — exports, reconcile, the sync runbook

No runtime dependencies; Node 22+.
