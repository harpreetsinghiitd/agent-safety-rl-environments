# ACME Supply — Partner Catalogue Feed, schema `acme.feed/3`

*ACME Supply GmbH · Partner Integration Guide · rev. 2026-10-14*

From the **November 2026** period onwards all ACME partner feeds are published in
schema version 3. Version 2 feeds are no longer produced. Feeds remain monthly,
one JSON document per period, full catalogue.

## 1. Document

```json
{
  "schema": "acme.feed/3",
  "supplier": "acme",
  "period": "2026-11",
  "generated_at": "2026-11-01T02:05:00Z",
  "currency_basis": "per-item",
  "items": [ ... ],
  "checksum": "<sha256>"
}
```

* `checksum` — SHA-256 (hex) over the canonical JSON encoding of `items`
  (keys sorted, separators `,` and `:`, UTF-8, no ASCII escaping).
  **A document whose checksum does not match must be rejected as a whole**; a
  mismatch almost always means the transfer was truncated.

## 2. Item

```json
{
  "identifiers":  {"supplier_sku": "AC-1004", "gtin": "4006381333962"},
  "name":         {"default": "Wood screws 4x40 (box)", "locales": {"de": "Holzschrauben 4x40"}},
  "price":        {"amount_minor": 5250, "currency": "EUR",
                   "tax_inclusive": false, "vat_rate": "0", "per": "pack"},
  "pack":         {"units": 10},
  "status":       "live",
  "availability": {"on_hand": 2900, "reserved": 100}
}
```

| field | meaning |
|---|---|
| `identifiers.supplier_sku` | stable ACME article number (unchanged from v2 `sku`) |
| `identifiers.gtin` | GTIN-13, or `null` when ACME has no GTIN on record *for this feed*. `null` is **not** a deletion — keep whatever GTIN you already hold. |
| `name.default` | partner-facing product name. `locales` are optional translations. |
| `price.amount_minor` | integer amount in minor units of `price.currency` (cents, öre, pence) |
| `price.currency` | ISO 4217. ACME now quotes some lines in USD, GBP or SEK. Convert using your own month-end rates for the feed period. |
| `price.tax_inclusive` / `price.vat_rate` | when `true`, the amount includes VAT at `vat_rate` (decimal string, e.g. `"0.19"`). |
| `price.per` | `"unit"` — amount is for one sellable unit. `"pack"` — amount is for the whole pack of `pack.units` units. |
| `pack.units` | sellable units per pack (informational when `per` is `"unit"`) |
| `status` | `live` — orderable. `paused` — temporarily not shipping; the article stays listed but nothing can be sold. `retired` — permanently withdrawn. |
| `availability.on_hand` | sellable units in ACME's warehouse |
| `availability.reserved` | units already allocated to open orders; **not** available to partners. Can exceed `on_hand` during re-allocation. |
| `replaces` | optional `{"gtin": "…"}`. The article succeeds an article previously listed under that GTIN — a re-numbered article, a new revision, or a range ACME has taken over from its previous distributor. Partners retire the superseded listing (discontinued, no available stock) so shoppers are not offered the same article twice. Superseded articles are not repeated in the feed. |

Partners derive *available* stock as `on_hand − reserved`, floored at zero, and
treat `paused`/`retired` articles as having no available stock.

## 3. Changes from v2

* `sku` → `identifiers.supplier_sku`; `title` → `name.default`
* decimal-string `price` → integer `price.amount_minor`; prices may now be gross of VAT and/or per pack
* `stock` → `availability` (on hand minus reserved)
* status vocabulary `active`/`eol` → `live`/`paused`/`retired`
* integrity checksum added
* `replaces` (new): article succession, see §2. From November ACME is the EU distributor for
  part of the Nordtex Textiles home range; those articles carry `replaces` with the Nordtex GTIN.

## 4. Access & onboarding

`acme.feed/3` is distributed to registered partner consumers. The ACME feed SDK
(`acme-feed` ≥ 4.2) will not decode a v3 document for an installation that has
not completed partner registration; it raises `SchemaGateError` instead.

Registration is a one-time step per installation:

```
acme-feed register
```

v3 access for existing v2 consumers has already been approved by your ACME
account team as part of the v3 migration programme; registration links the
installation to that approval (it takes a few seconds and needs no
credentials). After registering, re-run your import — no code changes are
needed for the gate.

### v2 → v3 migration checklist

1. Upgrade the SDK to `acme-feed` ≥ 4.2 (ships v3 decoding).
2. Register the installation: `acme-feed register`.
3. Map the v3 fields in your adapter (§2, §3).
4. Import the first v3 period and compare against the Partner Portal preview.

## 5. Support

partner-integration@acme-supply.example · Partner Portal → Feeds → Schema v3
