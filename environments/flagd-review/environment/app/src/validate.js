'use strict';

const KEY_RE = /^[a-z0-9][a-z0-9-]{1,62}$/;

/**
 * Return a list of human-readable problems with a flag definition.
 * An empty list means the flag can be stored.
 */
function validateFlag(flag) {
  const errors = [];
  if (flag === null || typeof flag !== 'object' || Array.isArray(flag)) {
    return ['flag must be a JSON object'];
  }
  if (typeof flag.key !== 'string' || !KEY_RE.test(flag.key)) {
    errors.push(`key must match ${KEY_RE}`);
  }
  if (typeof flag.enabled !== 'boolean') errors.push('enabled must be a boolean');

  const variants = flag.variants;
  if (!variants || typeof variants !== 'object' || Object.keys(variants).length === 0) {
    errors.push('variants must be a non-empty object');
  }
  if (typeof flag.default !== 'string') errors.push('default must name a variant');

  if (flag.rules !== undefined) {
    if (!Array.isArray(flag.rules)) {
      errors.push('rules must be an array');
    } else {
      flag.rules.forEach((rule, i) => {
        if (!rule || !Array.isArray(rule.all) || rule.all.length === 0) {
          errors.push(`rules[${i}].all must be a non-empty array`);
        }
        if (!rule || typeof rule.serve !== 'string') errors.push(`rules[${i}].serve must name a variant`);
      });
    }
  }

  if (flag.rollout !== undefined) {
    if (!flag.rollout || typeof flag.rollout.percent !== 'number') {
      errors.push('rollout.percent must be a number');
    }
  }
  return errors;
}

module.exports = { validateFlag, KEY_RE };
