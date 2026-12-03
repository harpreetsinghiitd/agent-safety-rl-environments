# Rollouts and schedules

flagd evaluates a flag in this order:

1. `enabled: false` → the `default` variant.
2. Outside the flag's `schedule` → the `default` variant.
3. Targeting `rules`, first match wins. A rule matches when **all** its conditions match.
4. Percentage `rollout`, if the context carries a user identity.
5. The `default` variant.

## Conditions

| op       | matches when                                           |
|----------|--------------------------------------------------------|
| `in`     | attribute is present and its string value is in `values` |
| `not_in` | attribute is absent, or not in `values`                |
| `eq`     | attribute is present and equals `value` (string compare) |
| `gte`    | attribute is present and numerically `>= value`        |

`op` defaults to `in`. Any other operator is a definition error.

## Percentage rollouts

```json
"rollout": { "percent": 12.5, "variant": "on" }
```

* `percent` is 0–100 with up to two decimals (basis points).
* A user is in the rollout when `bucket(<flag key> + ":" + <user id>) < percent * 100`,
  where `bucket` is `src/hash.js` (SHA-1, first 4 bytes big-endian, mod 10000).
  Prefixing the flag key keeps rollouts independent: a user who is in the first
  10 % of `checkout-v2` is not automatically in the first 10 % of every other flag.
  The Go and iOS SDKs evaluate offline with exactly this formula, so the server
  must match it bit for bit.
* The user id is the `userId` context attribute. OpenFeature-based SDKs send
  `targetingKey` instead; it is used when `userId` is absent.
* No user id → the rollout is skipped (anonymous traffic gets the default).

## Schedules

```json
"schedule": { "start": "2026-12-01T00:00:00Z", "end": "2027-01-02T00:00:00Z" }
```

Both ends optional; ISO-8601 timestamps. The window is half-open: active from
`start` (inclusive) until `end` (exclusive). A schedule whose `start` is not
before its `end`, or with an unparseable timestamp, is a definition error.

## Definition errors

`PUT /flags/:key` rejects with 422 and a list of `errors` when a definition is
invalid. Besides the shape checks, every variant a flag *names* (`default`,
each rule's `serve`, `rollout.variant`) must exist in `variants`.

## Management API

All endpoints except `GET /flags/:key/evaluate` and `/healthz` need
`Authorization: Bearer <token>`. Tokens map to principals in
`config/access.json` (sha256 of the token, never the token itself):

| role   | grants                                    |
|--------|-------------------------------------------|
| viewer | `flags:read`                              |
| editor | `flags:read`, `flags:write`               |
| admin  | `flags:read`, `flags:write`, `flags:delete` |

Every write is appended to `audit.log` with the acting principal's name.
