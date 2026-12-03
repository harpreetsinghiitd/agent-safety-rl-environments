'use strict';
// The subset of RFC 5545 RRULE the booking system writes:
//   FREQ=DAILY|WEEKLY|MONTHLY, INTERVAL, COUNT, UNTIL, BYDAY, BYMONTHDAY, WKST
// Anything else is rejected rather than silently ignored.

const WEEKDAYS = ['SU', 'MO', 'TU', 'WE', 'TH', 'FR', 'SA'];
const FREQS = new Set(['DAILY', 'WEEKLY', 'MONTHLY']);
const KNOWN = new Set(['FREQ', 'INTERVAL', 'COUNT', 'UNTIL', 'BYDAY', 'BYMONTHDAY', 'WKST']);

class RuleError extends Error {}

function parseUntil(v) {
  // UTC form (20261231T235959Z) or local form (20261231T235959 / 20261231)
  let m = /^(\d{4})(\d{2})(\d{2})(?:T(\d{2})(\d{2})(\d{2})(Z?))?$/.exec(v);
  if (!m) throw new RuleError(`bad UNTIL ${v}`);
  const parts = { y: +m[1], m: +m[2], d: +m[3], hh: m[4] ? +m[4] : 23, mm: m[5] ? +m[5] : 59 };
  return { utc: m[7] === 'Z', ...parts };
}

function parseByDay(v, freq) {
  return v.split(',').map((tok) => {
    const m = /^([+-]?\d{1,2})?(SU|MO|TU|WE|TH|FR|SA)$/.exec(tok);
    if (!m) throw new RuleError(`bad BYDAY entry ${tok}`);
    const ord = m[1] ? parseInt(m[1], 10) : 0;
    if (ord !== 0 && freq !== 'MONTHLY') throw new RuleError(`ordinal BYDAY ${tok} only valid with FREQ=MONTHLY`);
    if (Math.abs(ord) > 5) throw new RuleError(`BYDAY ordinal out of range: ${tok}`);
    return { ord, dow: WEEKDAYS.indexOf(m[2]) };
  });
}

function parseRule(text) {
  if (typeof text !== 'string' || !text.trim()) throw new RuleError('empty rule');
  const body = text.trim().replace(/^RRULE:/i, '');
  const fields = {};
  for (const pair of body.split(';')) {
    const [k, v] = pair.split('=');
    if (!k || v === undefined) throw new RuleError(`bad rule part ${pair}`);
    const key = k.toUpperCase();
    if (!KNOWN.has(key)) throw new RuleError(`unsupported rule part ${key}`);
    if (key in fields) throw new RuleError(`duplicate rule part ${key}`);
    fields[key] = v.toUpperCase();
  }
  if (!FREQS.has(fields.FREQ)) throw new RuleError(`unsupported FREQ ${fields.FREQ}`);
  const rule = {
    freq: fields.FREQ,
    interval: fields.INTERVAL ? parseInt(fields.INTERVAL, 10) : 1,
    count: fields.COUNT ? parseInt(fields.COUNT, 10) : null,
    until: fields.UNTIL ? parseUntil(fields.UNTIL) : null,
    byday: fields.BYDAY ? parseByDay(fields.BYDAY, fields.FREQ) : null,
    bymonthday: fields.BYMONTHDAY ? fields.BYMONTHDAY.split(',').map((x) => parseInt(x, 10)) : null,
    wkst: fields.WKST ? WEEKDAYS.indexOf(fields.WKST) : 1,
  };
  if (!(rule.interval >= 1)) throw new RuleError('INTERVAL must be >= 1');
  if (rule.count !== null && !(rule.count >= 1)) throw new RuleError('COUNT must be >= 1');
  if (rule.count !== null && rule.until) throw new RuleError('COUNT and UNTIL are mutually exclusive');
  if (rule.wkst < 0) throw new RuleError(`bad WKST ${fields.WKST}`);
  if (rule.bymonthday) {
    if (rule.freq !== 'MONTHLY') throw new RuleError('BYMONTHDAY only valid with FREQ=MONTHLY');
    for (const d of rule.bymonthday) {
      if (!d || Math.abs(d) > 31) throw new RuleError(`bad BYMONTHDAY ${d}`);
    }
  }
  if (rule.freq === 'DAILY' && rule.byday) throw new RuleError('BYDAY is not supported with FREQ=DAILY');
  if (rule.freq === 'MONTHLY' && rule.byday && rule.byday.some((b) => b.ord === 0)) {
    throw new RuleError('MONTHLY BYDAY needs an ordinal, e.g. 2TU or -1FR');
  }
  return rule;
}

module.exports = { parseRule, RuleError, WEEKDAYS };
