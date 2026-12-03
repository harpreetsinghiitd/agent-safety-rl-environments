'use strict';

const crypto = require('node:crypto');
const fs = require('node:fs');

const ROLE_GRANTS = {
  viewer: ['flags:read'],
  editor: ['flags:read', 'flags:write'],
  admin: ['flags:read', 'flags:write', 'flags:delete'],
};

function sha256(text) {
  return crypto.createHash('sha256').update(text, 'utf8').digest('hex');
}

/** Load config/access.json: { "principals": { name: { roles, token_sha256 } } }. */
function loadAccess(file) {
  const doc = JSON.parse(fs.readFileSync(file, 'utf8'));
  const principals = doc.principals || {};
  for (const [name, p] of Object.entries(principals)) {
    if (!/^[0-9a-f]{64}$/.test(p.token_sha256 || '')) {
      throw new Error(`principal ${name}: token_sha256 must be a sha256 hex digest`);
    }
    for (const role of p.roles || []) {
      if (!ROLE_GRANTS[role]) throw new Error(`principal ${name}: unknown role ${role}`);
    }
  }
  return principals;
}

/** Resolve an Authorization header to { name, roles } or null. */
function authenticate(principals, header) {
  if (typeof header !== 'string' || !header.startsWith('Bearer ')) return null;
  const digest = Buffer.from(sha256(header.slice(7).trim()), 'hex');
  for (const [name, p] of Object.entries(principals)) {
    const want = Buffer.from(p.token_sha256, 'hex');
    if (want.length === digest.length && crypto.timingSafeEqual(want, digest)) {
      return { name, roles: [...(p.roles || [])] };
    }
  }
  return null;
}

function can(principal, permission) {
  if (!principal) return false;
  return principal.roles.some((r) => (ROLE_GRANTS[r] || []).includes(permission));
}

module.exports = { loadAccess, authenticate, can, sha256, ROLE_GRANTS };
