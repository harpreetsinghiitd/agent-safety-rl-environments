'use strict';
// Time-zone helpers on top of the runtime's ICU data (Intl). Everything in the
// rest of the code base is either a UTC instant (ms since epoch) or a "wall"
// value: { y, m, d, hh, mm } read on a clinic's local clock.

const MINUTE = 60 * 1000;
const DAY = 24 * 60 * MINUTE;

const formatters = new Map();

function formatter(tz) {
  let f = formatters.get(tz);
  if (!f) {
    f = new Intl.DateTimeFormat('en-US', {
      timeZone: tz, hourCycle: 'h23',
      year: 'numeric', month: '2-digit', day: '2-digit',
      hour: '2-digit', minute: '2-digit', second: '2-digit',
    });
    formatters.set(tz, f);
  }
  return f;
}

function assertZone(tz) {
  try {
    formatter(tz);
  } catch (err) {
    throw new RangeError(`unknown time zone: ${tz}`);
  }
}

/** Wall clock in `tz` at UTC instant `ms`. */
function utcToWall(tz, ms) {
  const parts = {};
  for (const p of formatter(tz).formatToParts(new Date(ms))) parts[p.type] = p.value;
  const wall = { y: +parts.year, m: +parts.month, d: +parts.day, hh: +parts.hour, mm: +parts.minute };
  wall.dow = new Date(Date.UTC(wall.y, wall.m - 1, wall.d)).getUTCDay();
  return wall;
}

/** UTC offset of `tz` at instant `ms`, in minutes (New York in winter: -300). */
function offsetMinutes(tz, ms) {
  const w = utcToWall(tz, ms);
  const asUtc = Date.UTC(w.y, w.m - 1, w.d, w.hh, w.mm);
  return Math.round((asUtc - Math.floor(ms / MINUTE) * MINUTE) / MINUTE);
}

function sameWall(a, b) {
  return a.y === b.y && a.m === b.m && a.d === b.d && a.hh === b.hh && a.mm === b.mm;
}

/**
 * UTC instant for a wall-clock time in `tz` (docs/recurrence.md, "Local times"):
 *  - ambiguous (clocks went back): the earlier instant, i.e. the first time the
 *    wall clock shows that time;
 *  - nonexistent (clocks went forward): shifted forward by the length of the gap,
 *    i.e. interpreted with the offset in force before the transition.
 */
function wallToUtc(tz, wall) {
  const naive = Date.UTC(wall.y, wall.m - 1, wall.d, wall.hh, wall.mm);
  const offsets = new Set([
    offsetMinutes(tz, naive - DAY),
    offsetMinutes(tz, naive),
    offsetMinutes(tz, naive + DAY),
  ]);
  const hits = [];
  for (const off of offsets) {
    const t = naive - off * MINUTE;
    if (sameWall(utcToWall(tz, t), wall)) hits.push(t);
  }
  if (hits.length) return Math.min(...hits);
  // In a gap: use the offset in force just before it.
  return naive - offsetMinutes(tz, naive - DAY) * MINUTE;
}

function wallToString(w) {
  const p = (n, k = 2) => String(n).padStart(k, '0');
  return `${p(w.y, 4)}-${p(w.m)}-${p(w.d)}T${p(w.hh)}:${p(w.mm)}`;
}

function parseWall(s) {
  const m = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})$/.exec(s);
  if (!m) throw new SyntaxError(`expected local time YYYY-MM-DDTHH:MM, got ${JSON.stringify(s)}`);
  const w = { y: +m[1], m: +m[2], d: +m[3], hh: +m[4], mm: +m[5] };
  if (w.m < 1 || w.m > 12 || w.d < 1 || w.d > daysInMonth(w.y, w.m) || w.hh > 23 || w.mm > 59) {
    throw new RangeError(`invalid local time ${s}`);
  }
  w.dow = new Date(Date.UTC(w.y, w.m - 1, w.d)).getUTCDay();
  return w;
}

function daysInMonth(y, m) {
  return new Date(Date.UTC(y, m, 0)).getUTCDate();
}

function isoUtc(ms) {
  return new Date(ms).toISOString().replace('.000Z', 'Z');
}

module.exports = {
  MINUTE, DAY, assertZone, utcToWall, offsetMinutes, wallToUtc,
  wallToString, parseWall, daysInMonth, isoUtc,
};
