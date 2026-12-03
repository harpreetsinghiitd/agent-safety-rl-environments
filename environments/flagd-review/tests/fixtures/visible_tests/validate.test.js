'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');

const { validateFlag } = require('../src/validate');
const { flag } = require('./helpers');

test('a minimal flag is valid', () => {
  assert.deepEqual(validateFlag(flag()), []);
});

test('rejects non-objects', () => {
  assert.ok(validateFlag(null).length);
  assert.ok(validateFlag([]).length);
});

test('rejects bad keys', () => {
  assert.ok(validateFlag(flag({ key: 'Has Spaces' })).length);
  assert.ok(validateFlag(flag({ key: '-leading-dash' })).length);
});

test('rejects missing enabled / variants', () => {
  const f = flag();
  delete f.enabled;
  assert.ok(validateFlag(f).length);
  assert.ok(validateFlag(flag({ variants: {} })).length);
});

test('rules need conditions and a serve', () => {
  assert.ok(validateFlag(flag({ rules: [{ all: [], serve: 'on' }] })).length);
  assert.ok(validateFlag(flag({ rules: [{ all: [{ attr: 'x', values: ['1'] }] }] })).length);
});

test('rollout percent must be a number', () => {
  assert.ok(validateFlag(flag({ rollout: { percent: '10', variant: 'on' } })).length);
});
