'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const zone = require('../src/zone');

const w = (s) => zone.parseWall(s);
const iso = (ms) => zone.isoUtc(ms);

test('offsets on both sides of the New York November change', () => {
  assert.equal(zone.offsetMinutes('America/New_York', Date.parse('2026-10-31T12:00:00Z')), -240);
  assert.equal(zone.offsetMinutes('America/New_York', Date.parse('2026-11-02T12:00:00Z')), -300);
});

test('wallToUtc: ordinary local times', () => {
  assert.equal(iso(zone.wallToUtc('Europe/Berlin', w('2026-07-01T08:30'))), '2026-07-01T06:30:00Z');
  assert.equal(iso(zone.wallToUtc('Asia/Kolkata', w('2026-07-01T09:30'))), '2026-07-01T04:00:00Z');
});

test('wallToUtc: ambiguous time resolves to the first instant', () => {
  assert.equal(iso(zone.wallToUtc('America/New_York', w('2026-11-01T01:30'))), '2026-11-01T05:30:00Z');
});

test('wallToUtc: skipped time is shifted forward by the gap', () => {
  const t = zone.wallToUtc('America/New_York', w('2027-03-14T02:30'));
  assert.equal(iso(t), '2027-03-14T07:30:00Z');
  assert.equal(zone.wallToString(zone.utcToWall('America/New_York', t)), '2027-03-14T03:30');
});

test('parseWall rejects malformed and impossible values', () => {
  assert.throws(() => w('2026-02-30T09:00'), RangeError);
  assert.throws(() => w('2026-02-03 09:00'), SyntaxError);
});
