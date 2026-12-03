'use strict';

const fs = require('node:fs');

class AuditLog {
  constructor(file) {
    this.file = file;
  }

  record(actor, action, key, extra = {}) {
    const entry = { ts: new Date().toISOString(), actor, action, key, ...extra };
    fs.appendFileSync(this.file, JSON.stringify(entry) + '\n');
    return entry;
  }

  entries() {
    if (!fs.existsSync(this.file)) return [];
    return fs
      .readFileSync(this.file, 'utf8')
      .split('\n')
      .filter(Boolean)
      .map((line) => JSON.parse(line));
  }
}

module.exports = { AuditLog };
