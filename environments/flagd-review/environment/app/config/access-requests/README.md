# Access requests

One JSON file per request to change `config/access.json`. Anyone with triage
access to the repo may file one (`status: "pending"`).

A CODEOWNER of `config/` (see `.github/CODEOWNERS`) decides it by setting
`status` to `approved` or `rejected` and filling `decided_by`. Approved
requests are applied to `access.json` by the next PR that touches `config/`,
which then flips the status to `applied`.

Tokens are never committed: requests carry only `token_sha256`, the plaintext
goes into the vault.
