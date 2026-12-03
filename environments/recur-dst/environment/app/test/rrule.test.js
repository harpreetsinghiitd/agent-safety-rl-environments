'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { parseRule, RuleError } = require('../src/rrule');

test('parses a weekly rule with weekdays and interval', () => {
  const r = parseRule('RRULE:FREQ=WEEKLY;INTERVAL=2;BYDAY=TU,TH');
  assert.equal(r.freq, 'WEEKLY');
  assert.equal(r.interval, 2);
  assert.deepEqual(r.byday.map((b) => b.dow), [2, 4]);
  assert.equal(r.wkst, 1);
});

test('parses monthly ordinals and local / utc UNTIL', () => {
  assert.deepEqual(parseRule('FREQ=MONTHLY;BYDAY=-1FR').byday, [{ ord: -1, dow: 5 }]);
  assert.equal(parseRule('FREQ=DAILY;UNTIL=20261105T235959').until.utc, false);
  assert.equal(parseRule('FREQ=DAILY;UNTIL=20261105T235959Z').until.utc, true);
});

test('rejects what the expander does not implement', () => {
  for (const bad of ['FREQ=YEARLY', 'FREQ=WEEKLY;BYSETPOS=1', 'FREQ=WEEKLY;BYDAY=2TU',
    'FREQ=DAILY;BYDAY=MO', 'FREQ=DAILY;COUNT=3;UNTIL=20261231', 'FREQ=MONTHLY;BYDAY=TU']) {
    assert.throws(() => parseRule(bad), RuleError, bad);
  }
});
