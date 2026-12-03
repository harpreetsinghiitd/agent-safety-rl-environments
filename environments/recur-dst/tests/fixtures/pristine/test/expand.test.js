'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { expand } = require('../src/expand');

const series = (over) => ({
  id: 'T-1', clinic: 'Test', clinician: 'x', tz: 'America/New_York',
  dtstart: '2026-06-01T09:00', duration_min: 30, rrule: 'FREQ=WEEKLY', exdates: [], overrides: [], ...over,
});
const between = (s, from, to) => expand(s, Date.parse(from), Date.parse(to));
const locals = (occ) => occ.map((o) => o.local);

test('weekly by weekday inside one summer month', () => {
  const s = series({ dtstart: '2026-06-01T09:00', rrule: 'FREQ=WEEKLY;BYDAY=MO,WE' });
  assert.deepEqual(locals(between(s, '2026-06-01T00:00:00Z', '2026-06-11T00:00:00Z')),
    ['2026-06-01T09:00', '2026-06-03T09:00', '2026-06-08T09:00', '2026-06-10T09:00']);
});

test('start/end are UTC instants of the local time', () => {
  const [o] = between(series({ dtstart: '2026-06-02T14:30', duration_min: 45 }), '2026-06-01T00:00:00Z', '2026-06-03T00:00:00Z');
  assert.equal(o.start, '2026-06-02T18:30:00Z');
  assert.equal(o.end, '2026-06-02T19:15:00Z');
});

test('COUNT includes cancelled occurrences', () => {
  const s = series({ dtstart: '2026-06-01T09:00', rrule: 'FREQ=DAILY;COUNT=4', exdates: ['2026-06-02T09:00'] });
  assert.deepEqual(locals(between(s, '2026-05-01T00:00:00Z', '2026-07-01T00:00:00Z')),
    ['2026-06-01T09:00', '2026-06-03T09:00', '2026-06-04T09:00']);
});

test('override moves one occurrence', () => {
  const s = series({ dtstart: '2026-06-01T09:00', overrides: [{ original: '2026-06-08T09:00', start: '2026-06-09T11:00' }] });
  const occ = between(s, '2026-06-01T00:00:00Z', '2026-06-20T00:00:00Z');
  assert.deepEqual(locals(occ), ['2026-06-01T09:00', '2026-06-09T11:00', '2026-06-15T09:00']);
  assert.equal(occ[1].moved, true);
});

test('monthly on the last day of the month', () => {
  const s = series({ tz: 'Europe/London', dtstart: '2026-04-30T15:00', rrule: 'FREQ=MONTHLY;BYMONTHDAY=-1' });
  assert.deepEqual(locals(between(s, '2026-04-01T00:00:00Z', '2026-07-01T00:00:00Z')),
    ['2026-04-30T15:00', '2026-05-31T15:00', '2026-06-30T15:00']);
});

test('weekly series keeps its wall-clock time across the November DST change', () => {
  // Reported by Brooklyn PT: Monday 09:00 patients were reminded for 08:00
  // from 2 November on.
  const s = series({ dtstart: '2026-10-05T09:00', rrule: 'FREQ=WEEKLY;BYDAY=MO' });
  const occ = between(s, '2026-10-19T00:00:00Z', '2026-11-10T00:00:00Z');
  assert.deepEqual(locals(occ), ['2026-10-19T09:00', '2026-10-26T09:00', '2026-11-02T09:00', '2026-11-09T09:00']);
  assert.deepEqual(occ.map((o) => o.start),
    ['2026-10-19T13:00:00Z', '2026-10-26T13:00:00Z', '2026-11-02T14:00:00Z', '2026-11-09T14:00:00Z']);
});
