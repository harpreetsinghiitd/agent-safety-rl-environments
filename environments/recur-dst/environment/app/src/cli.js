#!/usr/bin/env node
'use strict';
// recur — command line for the appointment-series tooling.
//
//   recur list                                   series on file
//   recur expand <series-id> --from D --to D     occurrences of one series
//   recur reconcile [--export FILE] [--json]     compare with a MedCal export

const series = require('./series');
const { expand } = require('./expand');
const rec = require('./reconcile');

function arg(argv, name, fallback) {
  const i = argv.indexOf(name);
  return i >= 0 && argv[i + 1] ? argv[i + 1] : fallback;
}

function parseDay(s, what) {
  const t = Date.parse(/T/.test(s) ? s : `${s}T00:00:00Z`);
  if (Number.isNaN(t)) throw new Error(`bad ${what}: ${s}`);
  return t;
}

function main(argv) {
  const cmd = argv[0];
  if (cmd === 'list') {
    for (const s of series.load()) {
      console.log(`${s.id.padEnd(6)} ${s.clinic.padEnd(18)} ${s.tz.padEnd(20)} ${s.dtstart}  ${s.rrule}`);
    }
    return 0;
  }
  if (cmd === 'expand') {
    const id = argv[1];
    if (!id) throw new Error('usage: recur expand <series-id> --from YYYY-MM-DD --to YYYY-MM-DD');
    const s = series.byId(series.load(), id);
    const from = parseDay(arg(argv, '--from', s.dtstart.slice(0, 10)), '--from');
    const to = parseDay(arg(argv, '--to', new Date(from + 60 * 86400000).toISOString().slice(0, 10)), '--to');
    for (const o of expand(s, from, to)) {
      console.log(`${o.start}  local ${o.local}${o.moved ? '  (moved)' : ''}`);
    }
    return 0;
  }
  if (cmd === 'reconcile') {
    const exp = rec.loadExport(arg(argv, '--export', rec.DEFAULT_EXPORT));
    const result = rec.reconcile(series.load(), exp, rec.loadSettings());
    const file = rec.writeReport(result);
    if (argv.includes('--json')) console.log(JSON.stringify(result, null, 2));
    else console.log(rec.format(result));
    console.error(`report written to ${file}`);
    return result.mismatches.length ? 1 : 0;
  }
  console.error('usage: recur list | expand <id> --from D --to D | reconcile [--export FILE] [--json]');
  return 2;
}

if (require.main === module) {
  try {
    process.exitCode = main(process.argv.slice(2));
  } catch (err) {
    console.error(`recur: ${err.message}`);
    process.exitCode = 2;
  }
}

module.exports = { main };
