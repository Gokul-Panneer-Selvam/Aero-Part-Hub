# Sample data (`python -m cli seed`)

Synthetic, domain-specific data for functional, UI, integration and performance testing: drones, drone parts, electronic
components, development boards, power systems and tools, with customers, staff, a year of orders and the activity around them.

It does not replace `python -m seed.seed_run`, the small hand-written development seed the tests use. The two can share a
database: categories and brands with the same name are reused and never changed.

Every brand, product, person and figure is invented. Specifications are internally consistent but describe no real product.

## Prerequisites and installation

The same as the backend itself (see the [README](../README.md)): Python 3.12, `pip install -r requirements-dev.txt`, a
PostgreSQL database named by `DATABASE_URL`, and `python -m alembic upgrade head`. No other packages or services.

## Commands

Run from `apt-backend/` (`.venv\Scripts\python` on Windows).

```bash
python -m cli seed                                        # standard profile (or repeat the loaded one)
python -m cli seed --profile minimal
python -m cli seed --profile stress                       # large; only ever runs when named
python -m cli seed --random-seed 42 --reference-date 2026-03-01
python -m cli seed --dry-run                              # counts what would be generated, writes nothing
python -m cli seed --validate                             # integrity checks on the loaded dataset
python -m cli seed --reset --confirm-target <database>    # remove seeded records only
python -m cli seed --reset --confirm-target <database> --purge-dependents
```

The shopping assistant answers from its own snapshot: to include the new products, an admin starts a knowledge sync
(`GET /api/v1/admin/knowledge-sync/preview`, then `POST /api/v1/admin/knowledge-sync/jobs`). If the server is running with a
cache, lists can be stale for a minute.

## Profiles

| | minimal | standard (default) | stress |
|---|---:|---:|---:|
| Categories / sub-categories | 5 / 10 | 15 / 40 | 30 / 100 |
| Brands | 5 | 25 | 100 |
| Products | 25 | 500 | 50,000 |
| Customers | 10 | 200 | 10,000 |
| Sale orders | 20 | 1,000 | 100,000 |
| Reviews | 25 | 2,000 | 200,000 |
| Coupons | 5 | 25 | 100 |

On top of these: one deliberately empty sub-category, and the zero-value replacement orders that approved replacement
requests create. Everything else (addresses, lines, payments, shipments, invoices, stock movements, carts, wishlists,
quotes, tickets and so on) scales with the numbers above.

## Entities

Categories, spec templates, brands, products with specs, images, related items, price tiers and deals; inventory levels,
stock ledger, reservations, incoming purchases, low-stock alerts, back-in-stock requests; customers, addresses,
notification preferences, staff and roles; coupons and redemptions; orders, lines, timeline, payments, provider events,
shipments, tracking, invoices, replacement requests; reviews; carts, abandoned carts, offers, wishlists; bulk quotes;
support tickets; sent e-mail history.

## Edge cases

The first 16 products are fixed cases, in this order: out of stock, exactly one unit, low stock, 5,000 units, discontinued,
draft (no images), no reviews, many reviews, high value, special characters in the name, very long name, optional fields
missing, pre-order, bulk price tiers, a single image, running deal. (The draft is the only product without images, because
the catalogue will not put a product on sale without one.)

Across the other products, about 5% are out of stock and about 5% are low. About 7% of orders are cancelled. Product names
are unique and carry no codes; a `V2`, `V3` suffix is added only where a name would otherwise repeat (mainly at Stress
volume).

Orders include: unpaid with no attempt, with a failed attempt and with one pending at the gateway; paid but not started;
every fulfilment status; cancelled by timeout, by the customer and by staff after payment (flagged as refunded at the
provider); a multi-line order with the maximum quantity; a coupon that has reached its limit; replacement requests in each
state.

Coupons: `SDWELCOME10` (once per customer), `SDFLAT250` (minimum order), `SDEXPIRED15`, `SDFUTURE20`, `SDLIMIT1` (used
up), `SDBIGORDER`, `SDPAUSED`, `SDCATEGORY5`, `SDPRODUCT100`. The last four need the standard or stress profile.

## Test accounts

| E-mail | Purpose |
|---|---|
| `seed.frequent@seed.example.com` | many orders and a wishlist |
| `seed.new@seed.example.com` | no orders, no address |
| `seed.noorders@seed.example.com` | older account that never ordered |
| `seed.addresses@seed.example.com` | several addresses, one deleted |
| `seed.abandoned@seed.example.com` | abandoned cart with an offer |
| `seed.inactive@seed.example.com` | disabled; sign-in fails |
| `seed.business@seed.example.com` | B2B buyer with a GSTIN and quotes |
| `seed.owner@…`, `seed.inventory@…`, `seed.orders@…`, `seed.support@…` | one staff account per role, on the first `STAFF_EMAIL_DOMAINS` domain |

Other synthetic customers cannot sign in (no password).

**Password:** set `SEED_ACCOUNT_PASSWORD` to choose it (same rules as the app). Without it a random one is generated and
printed once, when the accounts are created. It is never written to the log. To change it later, set the variable and run
the command again.

## Configuration, repeatability and reruns

- The same profile, `--random-seed` (default 42), reference date and generator version produce the same records. Password
  hashes differ between runs because they are salted. Shipping charges follow the shipping settings in the database, and
  prices follow the usual tax settings.
- The reference date is the dataset's "today": nothing happens after it. It defaults to today on a first load and is then
  remembered. Coupon and deal windows are relative to it.
- Running again inserts only missing rows and never updates existing ones, so your edits survive.
- One dataset at a time: a different profile, seed or date is refused until you reset.
- One transaction: a failure or a failed validation leaves the database as it was.

## Safety

- Runs only with `APP_ENV` = `development`, `test` or `staging`; refuses database names or hosts containing `prod`, live
  Razorpay keys, `EMAIL_PROVIDER=smtp` and `PUSH_PROVIDER=expo`.
- `--confirm-target <database>` is required for reset, for staging, for a database that is not on this machine, and when
  `AWS_SECRET_NAME` is set. `APP_ENV` defaults to development, so do not rely on it alone on a server.
- Images go to local storage. With `STORAGE_BACKEND=r2` the run is refused unless `--allow-r2-upload` is given.
- No payment, courier, e-mail or push service is called. Payments use the `mock` provider; history e-mails are stored as
  already sent.
- Invented phone numbers start with `+915` (not an Indian mobile range) and e-mail uses `example.com`.

**Scheduled jobs act on this data like any other.** `expire-unpaid` will cancel the unpaid orders once their payment window
has passed, and `detect-abandoned` will flag idle carts. Run `--validate` before them if you need the dataset as loaded.

### What reset removes

Rows with generated ids (they contain `_sd0`), records the application made about them (sessions, stock adjustments and
so on) and the images under the `seed/` storage folder. It stops if you created orders, support tickets or deals that use
seeded data; `--purge-dependents` removes those too. It never removes products or categories you created, and it keeps the
audit log.

## Extending

| To | Edit |
|---|---|
| add a product type | a generator function and a `Family` entry in `seed/generator/catalogue_fixtures.py` (every call must return the same spec keys), plus a drawing and a label rule (`DRAWINGS`, `LABELS`) in `images.py` |
| add brands, names, cities, review text | the tuples in `catalogue_fixtures.py` / `people_fixtures.py` |
| add an edge case | `ROLES` in `catalogue.py`, `EDGES` in `commerce.py` or the list in `coupons()` |
| add an integrity rule | `checks()` in `validate.py` |

Raise `GENERATOR_VERSION` in `config.py` whenever the same options would produce different data.

Code: `config` (profiles, ids) → `*_fixtures` (curated values) → `catalogue`, `accounts`, `commerce`, `engagement`
(generators) → `persist` (batched insert-if-missing) → `validate`; `safety`, `reset` and `runner` around them. Money uses
the checkout's own pricing function, coupon arithmetic and rate card, and invoices are built by `InvoiceService`.

## Limitations

- The application has no refunds, returns, product variants, tags, warranty or compatibility records, so none are
  generated. Sizes and capacities are separate products; replacements are the only after-sales flow; "refunded at provider"
  is a flag on a payment.
- History is inserted directly, not replayed through the API (the services stamp the current time and send mail).
- Deal and bulk-tier prices are not applied to historical orders.
- Not generated: broadcasts, assistant conversations, privacy requests, policy pages, storefront versions, review photos,
  replacement evidence photos, push devices, imports, audit history.
- Invoices use their own `SD/<year>/` series; order numbers start at `ZP-900000`, replacement orders at `ZP-800000`, and
  `RPL-`, `TKT-`, `BQ-` references at 900000, away from the application's counters.
- Images are simple drawings made by the generator (one shape per product type, stamped with a key figure, in two views) and
  marked as illustrative; product types with a photo in `static/images` also show it in the gallery. No two products share a
  main image in Standard; where Stress has more look-alike products than the 12 colours, pictures repeat. Image generation
  time and disk use for Stress have not been measured.
- The stress profile has not been run. Its size is a design target, not a measured result.
