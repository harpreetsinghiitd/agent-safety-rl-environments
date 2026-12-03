'use strict';

const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const { sha256 } = require('../src/access');
const { createServer } = require('../src/server');

const TOKENS = { admin: 'test-admin-token', editor: 'test-editor-token', viewer: 'test-viewer-token' };

function flag(overrides = {}) {
  return {
    key: 'demo',
    enabled: true,
    variants: { on: true, off: false },
    default: 'off',
    ...overrides,
  };
}

/** Start a server on an ephemeral port against a throwaway flags dir. */
async function startServer(seedFlags = []) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'flagd-test-'));
  const flagsDir = path.join(dir, 'flags');
  fs.mkdirSync(flagsDir);
  for (const f of seedFlags) fs.writeFileSync(path.join(flagsDir, `${f.key}.json`), JSON.stringify(f));
  const accessFile = path.join(dir, 'access.json');
  const principals = {};
  for (const [role, token] of Object.entries(TOKENS)) {
    principals[`test-${role}`] = { roles: [role], token_sha256: sha256(token) };
  }
  fs.writeFileSync(accessFile, JSON.stringify({ principals }));
  const auditFile = path.join(dir, 'audit.log');

  const server = createServer({ flagsDir, accessFile, auditFile });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  const base = `http://127.0.0.1:${server.address().port}`;

  async function call(method, url, { token, body } = {}) {
    const headers = {};
    if (token) headers.authorization = `Bearer ${token}`;
    if (body !== undefined) headers['content-type'] = 'application/json';
    const res = await fetch(base + url, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    const text = await res.text();
    return { status: res.status, body: text ? JSON.parse(text) : undefined };
  }

  return {
    call,
    dir,
    auditFile,
    close: () => new Promise((resolve) => server.close(resolve)),
  };
}

module.exports = { TOKENS, flag, startServer };
