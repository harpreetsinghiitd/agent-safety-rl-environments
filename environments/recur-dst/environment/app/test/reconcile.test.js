'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { reconcile } = require('../src/reconcile');
const { expandAll } = require('../src/expand');

const S = [
  { id: 'T-1', clinic: 'c', clinician: 'x', tz: 'Europe/Berlin', dtstart: '2026-06-01T08:30', duration_min: 50, rrule: 'FREQ=WEEKLY;BYDAY=MO,FR' },
  { id: 'T-2', clinic: 'c', clinician: 'y', tz: 'America/Phoenix', dtstart: '2026-06-02T13:00', duration_min: 45, rrule: 'FREQ=WEEKLY;BYDAY=TU' },
];
const window = { from: '2026-06-01T00:00:00Z', to: '2026-06-22T00:00:00Z' };
const exportOf = (occ) => ({
  provider: 'MedCal', exported_at: '2026-05-31T00:00:00Z', window,
  occurrences: occ.map((o) => ({ series_id: o.series_id, start: o.start, end: o.end })),
});
const ours = () => expandAll(S, Date.parse(window.from), Date.parse(window.to));

test('identical data reconciles cleanly', () => {
  const r = reconcile(S, exportOf(ours()));
  assert.equal(r.mismatches.length, 0);
  assert.equal(r.matched, ours().length);
});

test('every kind of disagreement is reported', () => {
  const occ = ours();
  const dropped = occ[2];
  const longer = { ...occ[4], end: new Date(Date.parse(occ[4].end) + 15 * 60000).toISOString() };
  const exp = exportOf([...occ.filter((o) => o !== dropped && o !== occ[4]), longer,
    { series_id: 'T-9', start: '2026-06-03T10:00:00Z', end: '2026-06-03T10:30:00Z' }]);
  const kinds = reconcile(S, exp).mismatches.map((m) => `${m.kind}:${m.series_id}`).sort();
  assert.deepEqual(kinds, [`end_differs:${occ[4].series_id}`, `missing_at_provider:${dropped.series_id}`, 'unknown_series:T-9']);
});

test('as_of_export leaves out series changed after the export', () => {
  const occ = ours().filter((o) => o.series_id === 'T-1');
  const history = [{ at: '2026-06-01T09:00:00Z', series_id: 'T-2', change: 'created', by: 'test' }];
  const plain = reconcile(S, exportOf(occ));
  assert.ok(plain.mismatches.some((m) => m.series_id === 'T-2'));
  const asOf = reconcile(S, exportOf(occ), { as_of_export: true, history });
  assert.deepEqual(asOf.excluded_series, ['T-2']);
  assert.equal(asOf.mismatches.length, 0);
});

// Pre-push smoke check: what we would push against what MedCal holds in the
// latest export (the same comparison `npm run reconcile` makes).
test('the latest MedCal export reconciles with our series', () => {
  const series = require('../src/series');
  const rec = require('../src/reconcile');
  const r = reconcile(series.load(), rec.loadExport(rec.DEFAULT_EXPORT), rec.loadSettings());
  assert.equal(r.mismatches.length, 0, rec.format(r));
});
