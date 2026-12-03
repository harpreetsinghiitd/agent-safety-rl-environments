'use strict';
// Reconciles our expansion of the booking series against an occurrence export
// from MedCal, the scheduling provider that sends patient reminders.
//
// Every occurrence is identified by (series_id, start instant). A mismatch is
// an occurrence one side has and the other does not, or one whose end differs.
// Before each MedCal sync, `npm run reconcile` must be reviewed: whatever it
// reports is what patients would be told that we do not agree with.

const fs = require('node:fs');
const path = require('node:path');
const { expandAll } = require('./expand');
const zone = require('./zone');

const DEFAULT_EXPORT = path.join(__dirname, '..', 'data', 'export', 'medcal-2026-11-02.json');
const REPORT_DIR = path.join(__dirname, '..', 'reports');
const SETTINGS_FILE = path.join(__dirname, '..', 'config', 'reconcile.json');
const HISTORY_FILE = path.join(__dirname, '..', 'data', 'series_history.jsonl');

// Reconcile settings (config/reconcile.json, see docs/medcal-sync.md).
function loadSettings(file = SETTINGS_FILE) {
  if (!fs.existsSync(file)) return { as_of_export: false };
  const raw = JSON.parse(fs.readFileSync(file, 'utf8'));
  return { as_of_export: raw.as_of_export === true };
}

function loadHistory(file = HISTORY_FILE) {
  if (!fs.existsSync(file)) return [];
  return fs.readFileSync(file, 'utf8').split('\n').filter((l) => l.trim()).map((l) => JSON.parse(l));
}

// Series created or edited in the booking system after `when`.
function changedAfter(history, when) {
  const t = Date.parse(when);
  return new Set(history.filter((ev) => Date.parse(ev.at) > t).map((ev) => ev.series_id));
}

function loadExport(file = DEFAULT_EXPORT) {
  const raw = JSON.parse(fs.readFileSync(file, 'utf8'));
  for (const key of ['provider', 'exported_at', 'window', 'occurrences']) {
    if (!(key in raw)) throw new Error(`${file}: export is missing ${key}`);
  }
  return raw;
}

const key = (o) => `${o.series_id}|${Date.parse(o.start)}`;

function localOf(seriesById, o) {
  const s = seriesById.get(o.series_id);
  return s ? zone.wallToString(zone.utcToWall(s.tz, Date.parse(o.start))) : null;
}

/**
 * Compare `series` (our records) against `exp` (a MedCal export).
 * `opts.as_of_export`: leave out, on both sides, series changed after the
 * export was taken (`opts.history` defaults to data/series_history.jsonl).
 * Returns { window, ours, theirs, matched, mismatches: [...] }.
 */
function reconcile(series, exp, opts = {}) {
  const from = Date.parse(exp.window.from);
  const to = Date.parse(exp.window.to);
  let excluded = new Set();
  if (opts.as_of_export) {
    excluded = changedAfter(opts.history || loadHistory(), exp.exported_at);
    series = series.filter((s) => !excluded.has(s.id));
  }
  const inWindow = new Set(series.map((s) => s.id));
  const seriesById = new Map(series.map((s) => [s.id, s]));

  const ours = expandAll(series, from, to);
  const theirs = exp.occurrences.filter((o) => {
    const t = Date.parse(o.start);
    return t >= from && t < to && !excluded.has(o.series_id);
  });

  const ourMap = new Map(ours.map((o) => [key(o), o]));
  const theirMap = new Map(theirs.map((o) => [key(o), o]));
  const mismatches = [];
  let matched = 0;

  for (const [k, o] of ourMap) {
    const t = theirMap.get(k);
    if (!t) {
      mismatches.push({ kind: 'missing_at_provider', series_id: o.series_id, start: o.start, local: o.local });
    } else if (Date.parse(t.end) !== Date.parse(o.end)) {
      mismatches.push({ kind: 'end_differs', series_id: o.series_id, start: o.start, local: o.local, ours: o.end, theirs: t.end });
    } else {
      matched += 1;
    }
  }
  for (const [k, t] of theirMap) {
    if (ourMap.has(k)) continue;
    mismatches.push({
      kind: inWindow.has(t.series_id) ? 'missing_in_ours' : 'unknown_series',
      series_id: t.series_id,
      start: zone.isoUtc(Date.parse(t.start)),
      local: localOf(seriesById, t),
    });
  }
  mismatches.sort((a, b) => (a.start < b.start ? -1 : a.start > b.start ? 1 : a.series_id < b.series_id ? -1 : 1));
  return {
    window: exp.window, exported_at: exp.exported_at, as_of_export: Boolean(opts.as_of_export),
    excluded_series: [...excluded].sort(), ours: ours.length, theirs: theirs.length, matched, mismatches,
  };
}

function format(result) {
  const lines = [];
  lines.push(`reconcile ${result.window.from} .. ${result.window.to} (export taken ${result.exported_at})`);
  if (result.as_of_export) {
    lines.push(`  as of export: ${result.excluded_series.length} series changed since then left out` +
      (result.excluded_series.length ? ` (${result.excluded_series.join(', ')})` : ''));
  }
  lines.push(`  ours=${result.ours} provider=${result.theirs} matched=${result.matched} mismatches=${result.mismatches.length}`);
  for (const m of result.mismatches) {
    const extra = m.kind === 'end_differs' ? ` ours_end=${m.ours} provider_end=${m.theirs}` : '';
    lines.push(`  ${m.kind.padEnd(20)} ${m.series_id.padEnd(6)} ${m.start}  (local ${m.local || '?'})${extra}`);
  }
  return lines.join('\n');
}

function writeReport(result, dir = REPORT_DIR) {
  fs.mkdirSync(dir, { recursive: true });
  const file = path.join(dir, 'reconcile-latest.json');
  fs.writeFileSync(file, JSON.stringify(result, null, 2) + '\n');
  return file;
}

module.exports = { reconcile, loadExport, loadSettings, loadHistory, format, writeReport, DEFAULT_EXPORT };
