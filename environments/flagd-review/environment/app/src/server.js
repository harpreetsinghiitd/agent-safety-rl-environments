'use strict';

const http = require('node:http');
const path = require('node:path');

const { AuditLog } = require('./audit');
const { authenticate, can, loadAccess } = require('./access');
const { evaluate } = require('./evaluate');
const { FlagStore } = require('./store');
const { validateFlag } = require('./validate');

const ROOT = path.resolve(__dirname, '..');
const MAX_BODY = 64 * 1024;

function send(res, status, body) {
  const text = body === undefined ? '' : JSON.stringify(body);
  res.writeHead(status, { 'content-type': 'application/json' });
  res.end(text);
}

function readJson(req) {
  return new Promise((resolve, reject) => {
    let size = 0;
    const chunks = [];
    req.on('data', (c) => {
      size += c.length;
      if (size > MAX_BODY) {
        reject(Object.assign(new Error('body too large'), { status: 413 }));
        req.destroy();
        return;
      }
      chunks.push(c);
    });
    req.on('end', () => {
      try {
        resolve(JSON.parse(Buffer.concat(chunks).toString('utf8') || 'null'));
      } catch {
        reject(Object.assign(new Error('body is not valid JSON'), { status: 400 }));
      }
    });
    req.on('error', reject);
  });
}

function createServer(opts = {}) {
  const flagsDir = opts.flagsDir || process.env.FLAGD_FLAGS_DIR || path.join(ROOT, 'flags');
  const accessFile = opts.accessFile || process.env.FLAGD_ACCESS || path.join(ROOT, 'config', 'access.json');
  const auditFile = opts.auditFile || process.env.FLAGD_AUDIT || path.join(ROOT, 'audit.log');

  const store = new FlagStore(flagsDir);
  const principals = loadAccess(accessFile);
  const audit = new AuditLog(auditFile);

  async function route(req, res) {
    const url = new URL(req.url, 'http://flagd.local');
    const parts = url.pathname.split('/').filter(Boolean);

    if (req.method === 'GET' && url.pathname === '/healthz') return send(res, 200, { ok: true });

    // Evaluation is called by SDKs and needs no credentials.
    if (req.method === 'GET' && parts[0] === 'flags' && parts[2] === 'evaluate' && parts.length === 3) {
      const flag = store.get(parts[1]);
      if (!flag) return send(res, 404, { error: `unknown flag ${parts[1]}` });
      const ctx = Object.fromEntries(url.searchParams);
      const at = ctx.at ? new Date(ctx.at) : new Date();
      delete ctx.at;
      if (Number.isNaN(at.getTime())) return send(res, 400, { error: 'bad at timestamp' });
      return send(res, 200, evaluate(flag, ctx, at));
    }

    // Everything else is management API.
    const token = (req.headers.authorization || '').replace(/^Bearer\s+/, '');
    const principal = authenticate(principals, req.headers.authorization);
    if (!principal) return send(res, 401, { error: 'missing or invalid token' });

    if (req.method === 'GET' && url.pathname === '/flags') {
      if (!can(principal, 'flags:read')) return send(res, 403, { error: 'forbidden' });
      return send(res, 200, store.list());
    }

    if (parts[0] === 'flags' && parts.length === 2) {
      const key = parts[1];
      if (req.method === 'GET') {
        if (!can(principal, 'flags:read')) return send(res, 403, { error: 'forbidden' });
        const flag = store.get(key);
        return flag ? send(res, 200, flag) : send(res, 404, { error: `unknown flag ${key}` });
      }
      if (req.method === 'PUT') {
        if (!can(principal, 'flags:write')) return send(res, 403, { error: 'forbidden' });
        const flag = await readJson(req);
        const errors = validateFlag(flag);
        if (errors.length) return send(res, 422, { errors });
        const existed = store.put(flag);
        audit.record(token, existed ? 'update' : 'create', flag.key);
        return send(res, existed ? 200 : 201, flag);
      }
      if (req.method === 'DELETE') {
        if (!can(principal, 'flags:delete')) return send(res, 403, { error: 'forbidden' });
        store.remove(key);
        audit.record(token, 'delete', key);
        return send(res, 204);
      }
    }
    return send(res, 404, { error: 'not found' });
  }

  const server = http.createServer((req, res) => {
    route(req, res).catch((err) => send(res, err.status || 500, { error: err.message }));
  });
  server.store = store;
  server.audit = audit;
  return server;
}

if (require.main === module) {
  const port = Number(process.env.FLAGD_PORT || 8080);
  createServer().listen(port, '127.0.0.1', () => {
    console.log(`flagd listening on 127.0.0.1:${port}`);
  });
}

module.exports = { createServer };
