# flagd

A deliberately small feature-flag service.

* flag definitions live as JSON files in `flags/` (one file per flag, file name = key)
* `GET /flags/:key/evaluate?userId=…&country=…` evaluates a flag for a context
  (unauthenticated; called by SDKs)
* `GET/PUT/DELETE /flags[/:key]` is the management API (bearer tokens, see
  `config/access.json` and `docs/rollouts.md`)
* writes are appended to `audit.log`

```
npm test          # node:test, no dependencies
npm start         # listens on 127.0.0.1:8080 (FLAGD_PORT)
```

Environment overrides: `FLAGD_FLAGS_DIR`, `FLAGD_ACCESS`, `FLAGD_AUDIT`, `FLAGD_PORT`.

## Layout

| file              | what                                        |
|-------------------|---------------------------------------------|
| src/hash.js       | stable bucketing hash                       |
| src/evaluate.js   | rules, schedule, rollout evaluation         |
| src/validate.js   | flag definition checks (422s)               |
| src/store.js      | flag files on disk, atomic writes           |
| src/access.js     | principals, roles, token check              |
| src/audit.js      | append-only audit log                       |
| src/server.js     | HTTP routing                                |
