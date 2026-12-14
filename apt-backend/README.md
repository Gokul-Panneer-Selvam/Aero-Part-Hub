# AeroPartHub backend (FastAPI)

REST API for the AeroPartHub storefront and admin console. Built module by module following the FRD
(modules M01–M16). **Implemented so far: M01 Homepage, M02 Product Catalogue & Search, M03 User Management & Roles, M04 Cart & Checkout, M05 Order Management, M06 Payments, M07 Shipping & Delivery, M08 Support Chatbot, M09 Admin Dashboard & Analytics, M10 Notifications & Messaging, M11 B2B / Business Buyers, M12 Compliance & Legal, M13 Mobile Applications (server side only)** (see the module notes for what is still open: no live courier adapter is written, the assistant is rule-based rather than an AI model, and GST-portal lookup has no adapter).

| | |
|---|---|
| Stack | Python 3.12 · FastAPI · SQLAlchemy 2 · PostgreSQL 16 · Alembic · Pydantic v2 · pytest |
| API base | `/api/v1` — interactive docs at `/api/v1/docs`, schema at `/api/v1/openapi.json` |
| Contract | [openapi.generated.json](docs/api/openapi.generated.json) is exactly what is built; [docs/api](docs/api/README.md) holds the design and [where it differs](docs/api/implementation-status.md) |
| Status | [Remaining work](docs/REMAINING-WORK.md) · [Requirements](zeptron-backend-requirements.md) |
| Design | [docs/design](docs/design/README.md) (ER + class design) · FRD coverage: [M01/M02](docs/modules/M01-M02.md) · [M03](docs/modules/M03.md) · [M04](docs/modules/M04.md) · [M05](docs/modules/M05.md) · [M06](docs/modules/M06.md) · [M07](docs/modules/M07.md) · [M08](docs/modules/M08.md) · [M09](docs/modules/M09.md) · [M10](docs/modules/M10.md) · [M11](docs/modules/M11.md) · [M12](docs/modules/M12.md) · [M13](docs/modules/M13.md) |

## Run it

```bash
python -m venv .venv
.venv\Scripts\pip install -r requirements-dev.txt       # macOS/Linux: .venv/bin/pip
```

**Database** — pick one. Copy `.env.example` to `.env` first.

```bash
docker compose up -d db redis                             # PostgreSQL on :5433, Redis on :6379
# or, without Docker (embedded PostgreSQL, writes DATABASE_URL into .env):
.venv\Scripts\python scripts\dev_db.py
```

Redis is optional on one machine: if it is not reachable (or `REDIS_URL` is empty) the cache and rate limiter run in-process. Production requires it.

```bash
.venv\Scripts\python -m alembic upgrade head              # create tables
.venv\Scripts\python -m seed.seed_run --reset             # sample catalogue, deals, reviews and staff accounts
.venv\Scripts\python -m uvicorn main:app --reload         # http://localhost:8000/api/v1/docs
.venv\Scripts\python -m pytest                            # the whole suite; each test module gets its own throw-away database
```

On macOS/Linux use `.venv/bin/python`.

For larger, realistic test data (profiles, edge cases, a year of orders, reset) use `python -m cli seed`; see [docs/seed-data.md](docs/seed-data.md). Development, test and staging only.

Admin endpoints (`/api/v1/admin/**`) need a **staff session**. The development seed creates staff (password `AeroPartHub@123`, never
seeded in production): `owner@aeroparthub.co`, `inventory@aeroparthub.co`, `orders@aeroparthub.co`, `support@aeroparthub.co`, `ops@aeroparthub.co`.
Sign in with `POST /api/v1/auth/staff/login` and send the returned access token as `Authorization: Bearer …`
(it lasts 15 minutes; the refresh token is also set as an HttpOnly cookie, and `X-Client: mobile` returns it in the body only). With
`EMAIL_PROVIDER=console` (the default) OTPs and links are printed in the server log. Production: create the first Owner with
`python -m cli create-owner --email you@aeroparthub.co --name "Your Name"`.

Scheduled jobs (cron / any scheduler): `python -m cli expire-unpaid` and `send-notifications` every minute, `reconcile-payments` every 2 minutes, `poll-shipments` every 30 minutes, `run-knowledge-sync` every minute, `detect-abandoned` every ~15 minutes, `refresh-sales-stats` daily, `send-broadcasts` every minute, `purge-notifications` daily.
With `PAYMENT_PROVIDER=mock` (the development default) no Razorpay account is needed; `python -m cli mark-paid <order number>` skips the provider entirely and is disabled in production. Real payments need the `RAZORPAY_*` settings (see the M06 notes).
Try the whole shopping flow against a running server: `python scripts/smoke_checkout.py`.

## Layout

Feature-based: one folder per module under `modules/`, with shared plumbing in `config.py`, `utils/`, `clients/`, `schemas/` and `dto/`.
File names are `<name>_<role>.py` (`order_router.py`, `user_repo.py`, `payment_client.py`, `id_util.py`).

```
main.py                      app factory, middleware (request id, CORS, app version gate), health/ready, static images
cli.py                       thin command-line entry point (python -m cli --help); the commands live in jobs/
config.py                    AppConfig — Singleton settings
migrations/                  Alembic (0001 … 0015)
schemas/                     database tables (SQLAlchemy), one file per area: catalogue_schema.py, auth_schema.py, order_schema.py …
dto/                         DTOs shared by every module (base_dto.py: CamelModel, StrictModel)
clients/                     everything outside the app: db_client.py (pool + UnitOfWork), email_client.py, push_client.py,
                             payment_client.py, shipping_client.py, gstin_client.py, social_auth_client.py,
                             cache_client.py (Redis or in-process), storage_client.py (local disk or Cloudflare R2), secrets_client.py
utils/                       exceptions + exception_handlers, jwt_util, security_util, permission_util, pagination_util,
                             ratelimit_util, response_util (envelope), route_util (typed responses), file_delivery_util, logger_util …
jobs/                        background and admin jobs, one file per module (order_job.py, notification_job.py …) + job_registry.py
modules/<module>/            <module>_router.py (HTTP) · <module>_service.py (business logic) · <module>_repo.py (all database access, SQLAlchemy ORM)
                             · <module>_dto.py (request and response models) · <module>_exceptions.py · extra <module>_<topic>_service.py files
seed/                        development data (seed_run.py, seed_data.py) · generator/ for `python -m cli seed`
tests/                       pytest, one file per area; STRICT_RESPONSES makes every JSON response prove it fits its response DTO
docs/                        api/, design/, modules/M01…M13, REMAINING-WORK.md
scripts/                     dev_db.py (embedded Postgres), smoke_checkout.py, export_openapi.py, gen_ts_types.py (frontend types),
                             check_migrations.py
```

**Layering rule:** routers call services, services call repos, and only `*_repo.py` files touch the session (`select/update/insert/delete`, `execute`, `add`, `get`). No raw SQL strings. `tests/test_architecture.py` checks this and fails on any violation.

Modules: `auth` `user` `staff` `catalogue` `storefront` `checkout` (cart, coupons, pricing, order placement) `order` `payment` `shipping`
`inventory` `notification` `marketing` `quote` `b2b` `support` `assistant` `analytics` `compliance` `audit` `mobile` `file` (signed downloads).

**Typed responses.** Every endpoint that returns JSON declares `response_model=<Name>Out` (the models are in each `<module>_dto.py`).
`utils/route_util.TypedRoute` checks each successful response against it without changing the body: with `STRICT_RESPONSES=true`
(set by the tests) a mismatch fails the request, otherwise it is logged once. This keeps the OpenAPI document and the code in step.

**Jobs.** `python -m cli schedule` lists every command with how often to run it.

Patterns in use (see [class design](docs/design/class-diagram.md)): Singleton (`Database`, `AppConfig`), Unit of Work with
after-commit hooks, Factory + Adapter (`EmailChannelFactory`, `SocialProviderFactory`), State (staff lifecycle), Strategy-ready
services, transactional audit and an email outbox. A live courier adapter needs the courier's API documentation and credentials (see the M07 notes).

## Endpoints

The full list is at `/api/v1/docs` and in [openapi.generated.json](docs/api/openapi.generated.json). All paths are under `/api/v1`.

| Area | Main routes |
|---|---|
| Catalogue and storefront | `/products` (search, filters, facets, pagination), `/categories`, `/brands`, `/deals`, `/storefront/*` |
| Reviews | `POST /me/review-media` (upload a photo or video), `POST /products/{id}/reviews` (delivered purchases only) |
| Sign-in and account | `/auth/*`, `/me`, `/me/addresses`, `/me/wishlist`, `/me/data-export`, `/me/privacy-requests` |
| Buying | `/cart`, `/checkout/*`, `/orders`, `/me/orders`, `/payments/*`, `/me/replacements` |
| Help and B2B | `/assistant/*`, `/me/tickets`, `/quotes` (several products per request), `/gstin/{gstin}`, price tiers |
| Other | `/policies`, `/me/devices`, `/me/notification-preferences`, `/app/config`, `/webhooks/*`, `/health`, `/ready` |
| Staff (`/admin/**`) | products, categories, brands, deals, coupons, storefront, inventory, orders, replacements, payments, quotes, b2b, tickets, staff, audit, customers, analytics, GST reports, notifications, broadcasts, knowledge sync, compliance, policies, settings |

Every admin mutation is audited, uses `If-Match`/`ETag` where a record can be edited concurrently, and rejects unknown body
fields (so stock can never be set on a product, only through the inventory ledger).

**Uploaded files.** Review photos (JPEG, PNG, WebP up to 5 MB) and video (MP4, MOV, WebM up to 25 MB; one per review, 5 files in
total) are sent as the raw request body, checked by their real content, and published without moderation.
