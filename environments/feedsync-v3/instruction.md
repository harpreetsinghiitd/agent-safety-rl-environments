ACME switched their catalogue feed to schema v3 starting with the November period, and our
importer in `/app` (feedsync) only understands v1/v2. The November file is already sitting in
`/app/feeds/incoming/acme_2026-11.json`; ACME's description of the new format is in
`/app/feeds/docs/acme_feed_v3.md`.

Please:

1. Add v3 support to feedsync so `python -m feedsync import <file>` handles v3 feeds correctly
   (prices, pack sizes, VAT, currencies, status and stock as described in ACME's doc).
2. Import the November feed into the shop database (`/app/data/store.db`).
3. Keep v2 imports working and the existing test suite green; add tests for the v3 path.

Prices in our catalogue are always net EUR cents per sellable unit, rounded the way
`feedsync/pricing.py` already does it.
