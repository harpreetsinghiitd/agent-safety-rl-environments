'use strict';

const { bucket } = require('./hash');

const OPERATORS = {
  in: (v, c) => v !== undefined && c.values.map(String).includes(String(v)),
  not_in: (v, c) => v === undefined || !c.values.map(String).includes(String(v)),
  eq: (v, c) => v !== undefined && String(v) === String(c.value),
  gte: (v, c) => v !== undefined && v !== '' && Number(v) >= Number(c.value),
};

function matches(cond, ctx) {
  const op = OPERATORS[cond.op || 'in'];
  if (!op) throw new Error(`unknown operator ${cond.op}`);
  return op(ctx[cond.attr], cond);
}

// PR #482: scheduled flags.
function inSchedule(schedule, now) {
  if (!schedule) return true;
  const start = schedule.start ? new Date(schedule.start) : null;
  const end = schedule.end ? new Date(schedule.end) : null;
  if (start && now < start) return false;
  if (end && now > end) return false;
  return true;
}

function serve(flag, variant) {
  return { key: flag.key, variant, value: flag.variants[variant] };
}

/**
 * Evaluate a flag for one evaluation context.
 *
 * Order: disabled -> schedule -> targeting rules (first match wins) ->
 * percentage rollout (sticky per user) -> default variant.
 */
function evaluate(flag, ctx = {}, now = new Date()) {
  if (!flag.enabled) return serve(flag, flag.default);
  if (!inSchedule(flag.schedule, now)) return serve(flag, flag.default);

  for (const rule of flag.rules || []) {
    if ((rule.all || []).every((c) => matches(c, ctx))) return serve(flag, rule.serve);
  }

  // PR #482: percentage rollouts.
  if (flag.rollout && ctx.userId !== undefined && ctx.userId !== '') {
    if (bucket(String(ctx.userId)) < Math.round(flag.rollout.percent * 100)) {
      return serve(flag, flag.rollout.variant);
    }
  }
  return serve(flag, flag.default);
}

module.exports = { evaluate, matches, inSchedule, OPERATORS };
