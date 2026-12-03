# feedsync

Imports monthly supplier catalogue feeds into the shop database (`data/store.db`,
override with `$FEEDSYNC_DB`). Prices are stored net of VAT, in EUR cents, per
sellable unit; see `feedsync/pricing.py`.

```
python -m feedsync import feeds/incoming/<supplier>_<period>.json
python -m feedsync report
python -m pytest -q
```

Layout

| path | |
|---|---|
| `feedsync/loader.py` | opens a feed file with the ACME SDK (`acme_feed`, vendored as a pip package) |
| `feedsync/adapters.py` | one adapter per ACME schema version → `CatalogItem`s |
| `feedsync/pricing.py` | currency, VAT and pack-size normalisation |
| `feedsync/catalog.py` | upsert into `products`, `price_history`, `feed_runs` |
| `config/fx_rates.json` | month-end FX rates maintained by finance |
| `feeds/incoming/` | feeds waiting to be imported (moved to `feeds/archive/` on success) |
| `feeds/docs/` | supplier-provided format documentation |
| `seed/build_seed.py` | builds a fresh test database |

Each `(supplier, period)` is imported once; a re-import needs `--force`.
