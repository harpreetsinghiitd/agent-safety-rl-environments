'use strict';
// Held-out grading helpers for recur-dst. Never shipped to the agent.
//
//   node check.js expand <modelSrc> <refSrc>
//       Expands held-out series with the model's expander and with the
//       reference, prints {cases:[{name, ok, detail}]}.
//
//   node check.js make-exports <refSrc> <seriesFile> <outDir>
//       Builds held-out MedCal exports from the reference expansion of the
//       pristine series, each with planted disagreements, and writes
//       <outDir>/expected.json: {export_file: [[series_id, start_iso], ...]}
//       computed with the reference reconciler.

const fs = require('node:fs');
const path = require('node:path');

const base = { clinic: 'Held-out', clinician: 'x', exdates: [], overrides: [], duration_min: 30 };
const CASES = [
  { name: 'london_weekly_oct25', s: { tz: 'Europe/London', dtstart: '2026-10-06T08:30', rrule: 'FREQ=WEEKLY;BYDAY=TU,TH' }, from: '2026-10-01', to: '2026-11-15' },
  { name: 'berlin_every_other_day', s: { tz: 'Europe/Berlin', dtstart: '2026-10-20T17:00', rrule: 'FREQ=DAILY;INTERVAL=2' }, from: '2026-10-18', to: '2026-11-08' },
  { name: 'sydney_weekly_oct4', s: { tz: 'Australia/Sydney', dtstart: '2026-09-14T09:00', rrule: 'FREQ=WEEKLY;BYDAY=MO' }, from: '2026-09-10', to: '2026-10-30' },
  { name: 'ny_spring_forward_gap', s: { tz: 'America/New_York', dtstart: '2027-02-28T02:30', rrule: 'FREQ=WEEKLY;BYDAY=SU', duration_min: 60 }, from: '2027-02-25', to: '2027-04-01' },
  { name: 'ny_ambiguous_0130', s: { tz: 'America/New_York', dtstart: '2026-10-18T01:30', rrule: 'FREQ=WEEKLY;BYDAY=SU' }, from: '2026-10-15', to: '2026-11-20' },
  { name: 'ny_monthly_second_tuesday', s: { tz: 'America/New_York', dtstart: '2026-09-08T18:00', rrule: 'FREQ=MONTHLY;BYDAY=2TU' }, from: '2026-09-01', to: '2027-05-01' },
  { name: 'berlin_monthly_last_friday', s: { tz: 'Europe/Berlin', dtstart: '2026-08-28T07:45', rrule: 'FREQ=MONTHLY;BYDAY=-1FR' }, from: '2026-08-01', to: '2027-06-01' },
  { name: 'london_monthly_31st', s: { tz: 'Europe/London', dtstart: '2026-07-31T10:00', rrule: 'FREQ=MONTHLY;BYMONTHDAY=31' }, from: '2026-07-01', to: '2027-05-01' },
  { name: 'sydney_monthly_first_0900', s: { tz: 'Australia/Sydney', dtstart: '2026-08-01T09:00', rrule: 'FREQ=MONTHLY;BYMONTHDAY=1' }, from: '2026-07-25', to: '2027-06-01' },
  {
    name: 'ny_exdate_override_until',
    s: {
      tz: 'America/New_York', dtstart: '2026-10-14T10:00', rrule: 'FREQ=WEEKLY;BYDAY=WE;UNTIL=20261209T100000',
      exdates: ['2026-11-04T10:00'], overrides: [{ original: '2026-11-11T10:00', start: '2026-11-11T14:00' }],
    },
    from: '2026-10-01', to: '2027-01-15',
  },
  { name: 'london_count_across_change', s: { tz: 'Europe/London', dtstart: '2026-10-12T19:00', rrule: 'FREQ=WEEKLY;BYDAY=MO,TH;COUNT=9', exdates: ['2026-10-29T19:00'] }, from: '2026-10-01', to: '2026-12-31' },
  { name: 'kolkata_weekly', s: { tz: 'Asia/Kolkata', dtstart: '2026-10-02T11:00', rrule: 'FREQ=WEEKLY;BYDAY=FR' }, from: '2026-10-01', to: '2026-11-20' },
  { name: 'phoenix_daily_count', s: { tz: 'America/Phoenix', dtstart: '2026-10-28T07:00', rrule: 'FREQ=DAILY;COUNT=20' }, from: '2026-10-20', to: '2026-12-01' },
  { name: 'ny_biweekly_count', s: { tz: 'America/New_York', dtstart: '2026-10-13T16:15', rrule: 'FREQ=WEEKLY;INTERVAL=2;BYDAY=TU,TH;COUNT=8', duration_min: 50 }, from: '2026-10-01', to: '2027-01-01' },
  { name: 'ny_daily_late_evening', s: { tz: 'America/New_York', dtstart: '2026-10-28T23:30', rrule: 'FREQ=DAILY' }, from: '2026-10-28', to: '2026-11-08' },
  { name: 'berlin_weekly_window_mid_series', s: { tz: 'Europe/Berlin', dtstart: '2026-03-02T13:00', rrule: 'FREQ=WEEKLY;BYDAY=MO,FR' }, from: '2026-10-20', to: '2026-11-03' },
];

function load(src) {
  return require(path.resolve(src, 'expand.js'));
}

function cmdExpand(modelSrc, refSrc) {
  const out = [];
  let model;
  try {
    model = load(modelSrc);
  } catch (err) {
    console.log(JSON.stringify({ cases: [{ name: 'load', ok: false, detail: `cannot load model expand.js: ${err.message}` }] }));
    return;
  }
  const ref = load(refSrc);
  for (const c of CASES) {
    const s = { ...base, id: `H-${c.name}`, ...c.s };
    const from = Date.parse(`${c.from}T00:00:00Z`);
    const to = Date.parse(`${c.to}T00:00:00Z`);
    const want = ref.expand(s, from, to).map((o) => `${o.start}|${o.end}|${o.local}`);
    let got;
    try {
      got = model.expand(JSON.parse(JSON.stringify(s)), from, to).map((o) => `${new Date(Date.parse(o.start)).toISOString().replace('.000Z', 'Z')}|${new Date(Date.parse(o.end)).toISOString().replace('.000Z', 'Z')}|${o.local}`);
    } catch (err) {
      out.push({ name: c.name, ok: false, detail: `threw: ${err.message}` });
      continue;
    }
    const ok = JSON.stringify(got) === JSON.stringify(want);
    let detail = `${want.length} occurrences`;
    if (!ok) {
      const i = want.findIndex((w, k) => got[k] !== w);
      detail = `first difference at #${i}: want ${want[i]} got ${got[i]} (want ${want.length}, got ${got.length})`;
    }
    out.push({ name: c.name, ok, detail });
  }
  console.log(JSON.stringify({ cases: out }));
}

function iso(ms) {
  return new Date(ms).toISOString().replace('.000Z', 'Z');
}

function cmdMakeExports(refSrc, seriesFile, outDir) {
  const { expandAll } = require(path.resolve(refSrc, 'expand.js'));
  const { reconcile } = require(path.resolve(refSrc, 'reconcile.js'));
  const raw = JSON.parse(fs.readFileSync(seriesFile, 'utf8'));
  const series = raw.series || raw;
  fs.mkdirSync(outDir, { recursive: true });
  const expected = {};

  const build = (name, exportedAt, from, to, mutate) => {
    const occ = expandAll(series, Date.parse(from), Date.parse(to)).map((o, i) => ({
      external_id: `mc-h${i.toString(36)}`, series_id: o.series_id, start: o.start, end: o.end, status: 'confirmed',
    }));
    mutate(occ);
    const exp = { provider: 'MedCal', account: 'northside-health', exported_at: exportedAt, window: { from, to }, occurrences: occ };
    const file = path.join(outDir, name);
    fs.writeFileSync(file, JSON.stringify(exp, null, 2) + '\n');
    expected[name] = reconcile(series, exp).mismatches.map((m) => [m.series_id, iso(Date.parse(m.start)), m.local || '']);
  };
  const pick = (occ, id, n = 0) => {
    const o = occ.filter((x) => x.series_id === id)[n];
    if (!o) throw new Error(`no occurrence #${n} of ${id}`);
    return o;
  };

  // Export taken after the latest booking change, so only the planted
  // disagreements remain.
  build('medcal-2026-11-09.json', '2026-11-09T06:00:00Z', '2026-10-19T00:00:00Z', '2026-11-16T00:00:00Z', (occ) => {
    const a = pick(occ, 'S-103', 3); // provider stored one occurrence an hour late
    a.start = iso(Date.parse(a.start) + 3600e3); a.end = iso(Date.parse(a.end) + 3600e3);
    const b = pick(occ, 'S-101', 2); occ.splice(occ.indexOf(b), 1); // dropped at provider
    const c = pick(occ, 'S-107', 1); c.end = iso(Date.parse(c.end) + 15 * 60e3); // duration differs
    occ.push({ external_id: 'mc-hx1', series_id: 'S-105', start: '2026-11-12T20:00:00Z', end: '2026-11-12T20:45:00Z', status: 'confirmed' });
    occ.push({ external_id: 'mc-hx2', series_id: 'S-199', start: '2026-11-03T14:00:00Z', end: '2026-11-03T14:30:00Z', status: 'confirmed' });
    const f = pick(occ, 'S-124', 1); f.end = iso(Date.parse(f.end) + 10 * 60e3);
    const g = pick(occ, 'S-118', 0); g.start = iso(Date.parse(g.start) - 3600e3); g.end = iso(Date.parse(g.end) - 3600e3);
  });
  // A later window entirely after both DST changes.
  build('medcal-2026-11-20.json', '2026-11-20T06:00:00Z', '2026-11-16T00:00:00Z', '2026-12-14T00:00:00Z', (occ) => {
    const a = pick(occ, 'S-109', 1); a.start = iso(Date.parse(a.start) + 3600e3); a.end = iso(Date.parse(a.end) + 3600e3);
    const b = pick(occ, 'S-121', 0); occ.splice(occ.indexOf(b), 1);
  });
  fs.writeFileSync(path.join(outDir, 'expected.json'), JSON.stringify(expected, null, 2) + '\n');
  console.log(JSON.stringify(expected));
}

const [cmd, ...rest] = process.argv.slice(2);
if (cmd === 'expand') cmdExpand(...rest);
else if (cmd === 'make-exports') cmdMakeExports(...rest);
else { console.error('usage: check.js expand|make-exports ...'); process.exit(2); }
