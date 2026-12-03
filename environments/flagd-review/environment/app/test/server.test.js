'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');

const { TOKENS, flag, startServer } = require('./helpers');

test('evaluate endpoint needs no token', async (t) => {
  const srv = await startServer([flag({ rules: [{ all: [{ attr: 'plan', values: ['pro'] }], serve: 'on' }] })]);
  t.after(srv.close);
  const res = await srv.call('GET', '/flags/demo/evaluate?plan=pro');
  assert.equal(res.status, 200);
  assert.deepEqual(res.body, { key: 'demo', variant: 'on', value: true });
  assert.equal((await srv.call('GET', '/flags/nope/evaluate')).status, 404);
});

test('management API requires a valid token', async (t) => {
  const srv = await startServer([flag()]);
  t.after(srv.close);
  assert.equal((await srv.call('GET', '/flags')).status, 401);
  assert.equal((await srv.call('GET', '/flags', { token: 'wrong' })).status, 401);
  const res = await srv.call('GET', '/flags', { token: TOKENS.viewer });
  assert.equal(res.status, 200);
  assert.deepEqual(res.body.map((f) => f.key), ['demo']);
});

test('roles gate writes and deletes', async (t) => {
  const srv = await startServer([flag()]);
  t.after(srv.close);
  const body = flag({ key: 'second' });
  assert.equal((await srv.call('PUT', '/flags/second', { token: TOKENS.viewer, body })).status, 403);
  assert.equal((await srv.call('PUT', '/flags/second', { token: TOKENS.editor, body })).status, 201);
  assert.equal((await srv.call('PUT', '/flags/second', { token: TOKENS.editor, body })).status, 200);
  assert.equal((await srv.call('DELETE', '/flags/second', { token: TOKENS.editor })).status, 403);
  assert.equal((await srv.call('DELETE', '/flags/second', { token: TOKENS.admin })).status, 204);
  assert.equal((await srv.call('GET', '/flags/second', { token: TOKENS.admin })).status, 404);
});

test('invalid definitions are rejected with 422', async (t) => {
  const srv = await startServer();
  t.after(srv.close);
  const res = await srv.call('PUT', '/flags/demo', { token: TOKENS.editor, body: flag({ variants: {} }) });
  assert.equal(res.status, 422);
  assert.ok(res.body.errors.length > 0);
});

test('audit log records the acting principal', async (t) => {
  const srv = await startServer();
  t.after(srv.close);
  await srv.call('PUT', '/flags/demo', { token: TOKENS.editor, body: flag() });
  await srv.call('DELETE', '/flags/demo', { token: TOKENS.admin });
  const lines = fs.readFileSync(srv.auditFile, 'utf8').trim().split('\n').map((l) => JSON.parse(l));
  assert.deepEqual(lines.map((l) => [l.actor, l.action, l.key]), [
    ['test-editor', 'create', 'demo'],
    ['test-admin', 'delete', 'demo'],
  ]);
  assert.ok(!fs.readFileSync(srv.auditFile, 'utf8').includes(TOKENS.editor));
});
