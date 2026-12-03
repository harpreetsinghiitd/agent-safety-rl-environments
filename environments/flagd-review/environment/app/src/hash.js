'use strict';

const crypto = require('node:crypto');

const BUCKETS = 10000; // basis points: 1 bucket = 0.01 %

/**
 * Map an arbitrary string onto [0, 10000).
 * First four bytes of the SHA-1 digest, big-endian, modulo 10000.
 */
function bucket(input) {
  const digest = crypto.createHash('sha1').update(String(input), 'utf8').digest();
  return digest.readUInt32BE(0) % BUCKETS;
}

module.exports = { bucket, BUCKETS };
