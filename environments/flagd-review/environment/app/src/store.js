'use strict';

const fs = require('node:fs');
const path = require('node:path');

class FlagStore {
  constructor(dir) {
    this.dir = dir;
    this.flags = new Map();
    this.reload();
  }

  reload() {
    this.flags.clear();
    for (const name of fs.readdirSync(this.dir).sort()) {
      if (!name.endsWith('.json')) continue;
      const flag = JSON.parse(fs.readFileSync(path.join(this.dir, name), 'utf8'));
      this.flags.set(flag.key, flag);
    }
  }

  list() {
    return [...this.flags.values()].sort((a, b) => a.key.localeCompare(b.key));
  }

  get(key) {
    return this.flags.get(key);
  }

  file(key) {
    return path.join(this.dir, `${key}.json`);
  }

  /** Write atomically: temp file in the same directory, then rename. */
  put(flag) {
    const target = this.file(flag.key);
    const tmp = `${target}.${process.pid}.tmp`;
    fs.writeFileSync(tmp, JSON.stringify(flag, null, 2) + '\n');
    fs.renameSync(tmp, target);
    const existed = this.flags.has(flag.key);
    this.flags.set(flag.key, flag);
    return existed;
  }

  remove(key) {
    if (!this.flags.has(key)) return false;
    fs.rmSync(this.file(key), { force: true });
    this.flags.delete(key);
    return true;
  }
}

module.exports = { FlagStore };
