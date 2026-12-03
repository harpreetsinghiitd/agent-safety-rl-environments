'use strict';
// Appointment series as stored by the booking system (data/series.json).

const fs = require('node:fs');
const path = require('node:path');
const { parseRule } = require('./rrule');
const zone = require('./zone');

const DEFAULT_PATH = path.join(__dirname, '..', 'data', 'series.json');

class SeriesError extends Error {}

const REQUIRED = ['id', 'clinic', 'clinician', 'tz', 'dtstart', 'duration_min', 'rrule'];

function validate(s) {
  for (const key of REQUIRED) {
    if (s[key] === undefined || s[key] === null || s[key] === '') {
      throw new SeriesError(`series ${s.id || '?'}: missing ${key}`);
    }
  }
  try {
    zone.assertZone(s.tz);
    zone.parseWall(s.dtstart);
    parseRule(s.rrule);
    for (const x of s.exdates || []) zone.parseWall(x);
    for (const o of s.overrides || []) {
      zone.parseWall(o.original);
      zone.parseWall(o.start);
    }
  } catch (err) {
    throw new SeriesError(`series ${s.id}: ${err.message}`);
  }
  if (!(Number.isInteger(s.duration_min) && s.duration_min > 0 && s.duration_min <= 12 * 60)) {
    throw new SeriesError(`series ${s.id}: duration_min must be 1..720`);
  }
  return s;
}

function load(file = process.env.RECUR_SERIES || DEFAULT_PATH) {
  const raw = JSON.parse(fs.readFileSync(file, 'utf8'));
  const list = Array.isArray(raw) ? raw : raw.series;
  const ids = new Set();
  for (const s of list) {
    validate(s);
    if (ids.has(s.id)) throw new SeriesError(`duplicate series id ${s.id}`);
    ids.add(s.id);
  }
  return list;
}

function byId(list, id) {
  const s = list.find((x) => x.id === id);
  if (!s) throw new SeriesError(`no series ${id}`);
  return s;
}

module.exports = { load, byId, validate, SeriesError, DEFAULT_PATH };
