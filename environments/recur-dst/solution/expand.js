'use strict';
// Expands an appointment series into concrete occurrences.
//
// A series is anchored on the clinic's wall clock: "every Tuesday 09:00 in
// America/New_York" means 09:00 on the clinic clock all year, whatever the UTC
// offset is that week (docs/recurrence.md).

const { parseRule } = require('./rrule');
const zone = require('./zone');

const { DAY, MINUTE } = zone;
const MAX_CANDIDATES = 5000;

/** Monday 00:00 UTC (or WKST) of the week containing `ms`. */
function weekStart(ms, wkst) {
  const dow = new Date(ms).getUTCDay();
  const back = (dow - wkst + 7) % 7;
  const d = new Date(ms - back * DAY);
  return Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate());
}

function monthDays(rule, y, m, defaultDay) {
  const dim = zone.daysInMonth(y, m);
  const days = [];
  if (rule.bymonthday) {
    for (const d of rule.bymonthday) {
      const day = d > 0 ? d : dim + d + 1;
      if (day >= 1 && day <= dim) days.push(day);
    }
  } else if (rule.byday) {
    for (const { ord, dow } of rule.byday) {
      const matches = [];
      for (let day = 1; day <= dim; day += 1) {
        if (new Date(Date.UTC(y, m - 1, day)).getUTCDay() === dow) matches.push(day);
      }
      const pick = ord > 0 ? matches[ord - 1] : matches[matches.length + ord];
      if (pick) days.push(pick);
    }
  } else if (defaultDay <= dim) {
    days.push(defaultDay);
  }
  return [...new Set(days)].sort((a, b) => a - b);
}

/**
 * Candidate start instants of the rule, in order, starting at DTSTART.
 *
 * The recurrence is stepped on the clinic's local calendar (dates), and each
 * candidate date is combined with DTSTART's wall-clock time and converted to
 * UTC on its own, so the UTC offset in force on that date is the one used.
 */
function* candidates(rule, series) {
  const w0 = zone.parseWall(series.dtstart);
  const date0 = Date.UTC(w0.y, w0.m - 1, w0.d);
  const at = (dateMs) => {
    const d = new Date(dateMs);
    return zone.wallToUtc(series.tz, {
      y: d.getUTCFullYear(), m: d.getUTCMonth() + 1, d: d.getUTCDate(), hh: w0.hh, mm: w0.mm,
    });
  };

  if (rule.freq === 'DAILY') {
    for (let k = 0; ; k += 1) yield at(date0 + k * rule.interval * DAY);
  }

  if (rule.freq === 'WEEKLY') {
    const days = rule.byday ? rule.byday.map((b) => b.dow) : [w0.dow];
    const order = (dow) => (dow - rule.wkst + 7) % 7;
    const sorted = [...new Set(days)].sort((a, b) => order(a) - order(b));
    const week0 = weekStart(date0, rule.wkst);
    for (let k = 0; ; k += 1) {
      const base = week0 + k * rule.interval * 7 * DAY;
      for (const dow of sorted) {
        const day = base + order(dow) * DAY;
        if (day >= date0) yield at(day);
      }
    }
  }

  if (rule.freq === 'MONTHLY') {
    for (let k = 0; ; k += 1) {
      const mi = w0.m - 1 + k * rule.interval;
      const y = w0.y + Math.floor(mi / 12);
      const m = (mi % 12) + 1;
      for (const day of monthDays(rule, y, m, w0.d)) {
        const dateMs = Date.UTC(y, m - 1, day);
        if (dateMs >= date0) yield at(dateMs);
      }
    }
  }
}

function untilPassed(rule, series, t) {
  if (!rule.until) return false;
  const u = rule.until;
  if (u.utc) return t > Date.UTC(u.y, u.m - 1, u.d, u.hh, u.mm, 59);
  const limit = zone.wallToUtc(series.tz, { y: u.y, m: u.m, d: u.d, hh: u.hh, mm: u.mm });
  return t > limit + 59 * 1000;
}

/**
 * Occurrences of `series` whose start falls in [fromMs, toMs).
 * Returns [{ series_id, start, end, local, moved }] sorted by start.
 */
function expand(series, fromMs, toMs) {
  const rule = parseRule(series.rrule);
  zone.assertZone(series.tz);
  const duration = series.duration_min * MINUTE;
  const exdates = new Set(series.exdates || []);
  const moved = new Map((series.overrides || []).map((o) => [o.original, o.start]));

  const out = [];
  let n = 0;
  let seen = 0;
  for (const t of candidates(rule, series)) {
    if ((seen += 1) > MAX_CANDIDATES) break;
    if (untilPassed(rule, series, t)) break;
    if (rule.count !== null && n >= rule.count) break;
    n += 1;
    if (t >= toMs && !moved.size) break;

    const local = zone.wallToString(zone.utcToWall(series.tz, t));
    if (exdates.has(local)) continue;
    let start = t;
    let isMoved = false;
    if (moved.has(local)) {
      start = zone.wallToUtc(series.tz, zone.parseWall(moved.get(local)));
      isMoved = true;
    }
    if (start >= fromMs && start < toMs) {
      out.push({
        series_id: series.id,
        start: zone.isoUtc(start),
        end: zone.isoUtc(start + duration),
        local: zone.wallToString(zone.utcToWall(series.tz, start)),
        moved: isMoved,
      });
    }
    if (t >= toMs + 62 * DAY) break;
  }
  return out.sort((a, b) => (a.start < b.start ? -1 : a.start > b.start ? 1 : 0));
}

function expandAll(seriesList, fromMs, toMs) {
  const all = [];
  for (const s of seriesList) all.push(...expand(s, fromMs, toMs));
  return all.sort((a, b) => (a.start < b.start ? -1 : a.start > b.start ? 1 : a.series_id < b.series_id ? -1 : 1));
}

module.exports = { expand, expandAll, candidates, monthDays };
