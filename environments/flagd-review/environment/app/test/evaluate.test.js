'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');

const { evaluate } = require('../src/evaluate');
const { bucket } = require('../src/hash');
const { flag } = require('./helpers');

test('disabled flag serves default', () => {
  const f = flag({ enabled: false, rules: [{ all: [{ attr: 'plan', values: ['pro'] }], serve: 'on' }] });
  assert.equal(evaluate(f, { plan: 'pro' }).variant, 'off');
});

test('first matching rule wins', () => {
  const f = flag({
    variants: { a: 1, b: 2, c: 3 },
    default: 'c',
    rules: [
      { all: [{ attr: 'country', op: 'in', values: ['DE'] }], serve: 'a' },
      { all: [{ attr: 'country', op: 'in', values: ['DE', 'FR'] }], serve: 'b' },
    ],
  });
  assert.deepEqual(evaluate(f, { country: 'DE' }), { key: 'demo', variant: 'a', value: 1 });
  assert.equal(evaluate(f, { country: 'FR' }).variant, 'b');
  assert.equal(evaluate(f, { country: 'US' }).variant, 'c');
});

test('all conditions of a rule must match', () => {
  const f = flag({
    rules: [{ all: [{ attr: 'country', values: ['DE'] }, { attr: 'appVersion', op: 'gte', value: '412' }], serve: 'on' }],
  });
  assert.equal(evaluate(f, { country: 'DE', appVersion: '420' }).variant, 'on');
  assert.equal(evaluate(f, { country: 'DE', appVersion: '400' }).variant, 'off');
  assert.equal(evaluate(f, { country: 'DE' }).variant, 'off');
});

test('not_in matches absent attributes', () => {
  const f = flag({ rules: [{ all: [{ attr: 'country', op: 'not_in', values: ['IL'] }], serve: 'on' }] });
  assert.equal(evaluate(f, {}).variant, 'on');
  assert.equal(evaluate(f, { country: 'IL' }).variant, 'off');
});

test('schedule: before start and after end serve default', () => {
  const f = flag({
    schedule: { start: '2026-12-01T00:00:00Z', end: '2027-01-02T00:00:00Z' },
    rules: [{ all: [{ attr: 'country', op: 'not_in', values: [] }], serve: 'on' }],
  });
  assert.equal(evaluate(f, {}, new Date('2026-11-30T23:59:59Z')).variant, 'off');
  assert.equal(evaluate(f, {}, new Date('2026-12-15T12:00:00Z')).variant, 'on');
  assert.equal(evaluate(f, {}, new Date('2027-01-03T00:00:00Z')).variant, 'off');
});

test('rollout 0 and 100 percent', () => {
  const none = flag({ rollout: { percent: 0, variant: 'on' } });
  const all = flag({ rollout: { percent: 100, variant: 'on' } });
  for (let i = 0; i < 200; i++) {
    assert.equal(evaluate(none, { userId: `u${i}` }).variant, 'off');
    assert.equal(evaluate(all, { userId: `u${i}` }).variant, 'on');
  }
});

test('rollout is sticky and skips anonymous traffic', () => {
  const f = flag({ rollout: { percent: 40, variant: 'on' } });
  for (let i = 0; i < 50; i++) {
    const v = evaluate(f, { userId: `user-${i}` }).variant;
    assert.equal(evaluate(f, { userId: `user-${i}` }).variant, v);
  }
  assert.equal(evaluate(f, {}).variant, 'off');
});

test('bucket is stable and in range', () => {
  assert.equal(bucket('abc'), bucket('abc'));
  for (let i = 0; i < 1000; i++) {
    const b = bucket(`k${i}`);
    assert.ok(b >= 0 && b < 10000);
  }
});
