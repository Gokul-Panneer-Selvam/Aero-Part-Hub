# Remaining work (as of 2026-12-13)

State: branch `backend-restructure`, **nothing committed** since `3bc4b9b`. The full test suite has **not been run as one process** since the large changes below; every test file passes when run in focused batches (last batches: 30 files, all green). Run it once when you say pending work is done.

Legend: **DECIDE** needs your decision · **TODO** work to do · **RISK** known weakness · **Info** just so you know.

---

## 1. What is in place now (backend)

| Area | State |
|---|---|
| Layering | routers -> services -> `<module>_repo.py`; `tests/test_architecture.py` enforces it (and that errors live in `*_exceptions.py`). |
| Response envelope | Every JSON answer is `{success, message, data, meta{timestamp, requestId, pagination?}, error}`; camelCase; cursor pagination. Success `message` stays generic (decided). |
| Errors | One handler (`utils/exception_handlers.py`). `error` holds `code` (UPPER_SNAKE), `message` and field `details`; the full traceback goes to the JSON log with the same request id. Provider failures are named: `PAYMENT_PROVIDER_TIMEOUT/UNAVAILABLE`, `SOCIAL_PROVIDER_*`, `CARRIER_*`. |
| Logging | JSON lines in every environment; request id on every line; job run id in `cli.py`; outbound calls to Razorpay, push and Google send `X-Request-Id`. |
| Auth | 15-minute JWT access token + rotating refresh token stored hashed (reuse detection). Web also gets an HttpOnly `zp_refresh` cookie. |
| Who may call | No per-request API key. `origin_gate` refuses browser calls from origins outside `CORS_ORIGINS` (`FORBIDDEN_ORIGIN`); mobile sends `X-Client: mobile`. This cannot stop a script that forges headers; tokens and rate limits protect private data. |
| Redis | Shared cache and rate limiter when `REDIS_URL` is set (compose service, `/ready` reports it, production requires it). Public catalogue reads cached with namespace-version invalidation on any admin write. In-process fallback otherwise. |
| Object storage / CDN | `clients/storage_client.py`: Cloudflare R2 or local folder. Import images go to the public bucket, evidence photos to the private bucket; the DB keeps the key; the API returns `CDN_BASE_URL/<key>`. Production requires R2 + CDN settings. |
| File downloads | All 13 file endpoints answer `{url, filename, contentType, sizeBytes, expiresAt}` (signed link, 10 minutes). Locally `/api/v1/files/<token>`; on R2 a presigned URL. |
| Secrets | `clients/secrets_client.py`: if `AWS_SECRET_NAME` (+ `AWS_REGION`) is set, the JSON secret overrides env values at start-up; production refuses to start if it cannot be read. |
| DTOs | Every route has a response DTO and is checked against it at runtime. About 60 service methods return DTO instances (see B17). Cart uses one `CartOut`. |
| Docs | `docs/api/README.md` sections 1.5-2.3 rewritten; `docs/api/openapi.generated.json` is the exact wire contract (`scripts/export_openapi.py`, regenerated today); other API docs carry a banner. |
| Cleanup | 866 unused imports and dead code removed; orphaned test Postgres servers, pytest temp folders and the two tree backups deleted. |

Migrations added: `0012_jwt_refresh_rotation`, `0013_object_storage`, `0014_drop_csrf`.

---

## 2. Open backend items

### 2.1 Before the final test run
| # | Item | Type |
|---|------|------|
| B1 | Run the full suite once (`STRICT_RESPONSES=true`, about 12-15 min) as a single process. Focused batches pass; a single run has not been done since the envelope, exceptions, auth, rebrand, storage and DTO work. | TODO (waiting for your go-ahead) |
| B2 | Migration drift check done (13 Dec): `scripts/check_migrations.py` migrates an empty database to head and compares it with the models: one head (`0014` after the CSRF removal), 0 differences. Re-run it after any model or migration change. Downgrades were not tested. | DONE |
| B3 | Shared error defaults reviewed (13 Dec): ten messages that only made sense for one call site were made generic (for example `Forbidden`, `InvalidRange`, `RangeTooLarge`, `NoteRequired`, `OrderNotPayable`, `PayloadTooLarge`, `WeakPassword` now has one); the two call sites that relied on the specific wording now pass it themselves. | DONE |
| B5 | Test shim removed (13 Dec): `X-Legacy-Shape` header, `LegacyShapeClient` and the `X-Test-Raw`/`X-Test-NoFollow` headers are gone. About 650 test assertions now read the real envelope (`["data"]`, `["error"]`, `["meta"]["pagination"]`); `helpers.download()` opens file links. Note: handlers still return `{data, page, ...}` dicts that `wrap()` turns into the envelope; changing the routers to build envelopes directly is not done. | DONE |

### 2.2 DTOs and responses
| # | Item | Type |
|---|------|------|
| B17 | Service methods returning DTO instances: about 60 done. **Not converted**: the paged list endpoints (need a shared paging DTO), order replacements (3 DTOs for one method), broadcast `view`, wishlist, auth registration token, inventory receive and back-in-stock, staff, shipping, mobile, notification templates and logs, audit, the other admin catalogue methods (products create/update, categories, brands, deals), customer admin. | PARTLY |
| B17a | **DTO quality**: response DTOs were inferred from test traffic and some are stricter than real data (example fixed: a ticket's order shipment can be null). A converted endpoint whose data does not fit its DTO returns a 500 (and logs it), so expect a few one-line DTO fixes when real data arrives. | RISK |
| B10 | `204` responses have no body; file endpoints answer with a link (documented). | Info |

### 2.3 Exceptions
| # | Item | Type |
|---|------|------|
| B12 | Kept on purpose (not error translation): batch loops that continue after a failed item, local input parsing, three `IntegrityError` recoveries that retry. | Info |
| B13 | Constraint map extended (14 Dec): SKU, product/brand/category slug, spec key, price-tier quantity, open replacement per item, open erasure request, running knowledge sync and payment attempt now map to their own error codes (new `SLUG_TAKEN`). `tests/test_constraints.py` checks that every mapped name exists in the models. Unmapped constraints (system keys such as tokens, AWB, idempotency) still give `DUPLICATE_RECORD`. | DONE |
| B14 | Six numbered classes renamed (14 Dec): `BrandRecordNotFound`, `CategoryRecordNotFound`, `ProductImageMissing`, `InvalidPriceRange`, `EvidenceNotUploaded`, `ReferencedProductNotFound`. Codes on the wire did not change. | DONE |
| B9a | Done (14 Dec): `details[].code`, cart/broadcast warning codes, password problems, validation types and shipping `reason` are now UPPER_SNAKE (about 130 places). Frontend: any code the apps compare with lowercase text (for example `stock_capped`) must change; docs README 1.6 updated. | DONE |

### 2.4 Needs real services (never run here)
| # | Item | Type |
|---|------|------|
| B30a | Redis code is only tested with an in-process fake; the `redis` package is not installed in this environment. Try it against a real Redis (`docker compose up redis`). | TODO |
| B26a | R2 is only tested with a fake S3 client; `boto3` is not installed here. Set up the R2 buckets, the CDN custom domain and CORS in Cloudflare; add a lifecycle rule for old private files; upload the seeded `static/images/*` to R2 and update those DB paths (they still use the legacy `static/...` URL form). | TODO |
| B27a | The AWS Secrets Manager loader is tested with a fake fetcher. Create the secret (JSON of setting names such as `JWT_SECRET`, `DATABASE_URL`, `R2_SECRET_ACCESS_KEY`) and an IAM role. HSTS/CSP headers are still left to the proxy. | TODO |
| B29a | If the API must be callable only from our own servers, add a server-side layer (Next.js BFF holding a secret). Not done; see "Who may call" above. | DECIDE |

### 2.5 Tooling, git, docs
| # | Item | Type |
|---|------|------|
| B19 | No linter in the project (installing `ruff`/`pyflakes` was blocked). Throw-away scripts found the unused code. Add `ruff` to `requirements-dev.txt`. | DECIDE (needs your OK to install) |
| B21 | **Git**: everything is uncommitted (about 520 changed files; `utils/error_util.py` shows deleted; the rebrand renamed 63 files). Suggested slices: (1) repos + ORM, (2) JSON logger + request id, (3) envelope, (4) exceptions + handlers, (5) auth tokens + origin gate + Redis, (6) storage + file links + secrets, (7) rebrand, (8) DTO work, (9) docs/tests. | DECIDE |
| B22 | Docs updated (14 Dec): lowercase error codes in the API and module notes were upper-cased or corrected (52 places; nine codes that never existed were fixed or marked planned); CSRF/token text corrected; stale file paths fixed; new `docs/modules/README.md` (layers, envelope, errors, auth, logging) and `docs/api/implementation-status.md` (24 documented-but-not-built and 80 built-but-undocumented endpoints). Examples in the per-endpoint docs still show only the inner `data` (stated in each banner), and the hand-written `openapi.yaml` is still the original design. The unused `csrfToken` field and `sessions.csrf_hash` were removed (migration `0014`; wire types regenerated). | DONE |
| B18 | Every module has a repo file; only `clients/db_client.py` uses `text()` (health check). | Info |

### 2.6 Owner decisions and settings
- Rebrand assumptions to confirm: email domain `aeroparthub.co`, seeded staff `owner@aeroparthub.co` with password `AeroPartHub@123` (dev only), app scheme `aeroparthub://`, webhook header `X-AeroPartHub-Webhook-Key`, local Postgres user/db/volume renamed (an existing local `zeptron` database is not picked up), mobile bundle IDs not checked.
- Folders `apt-backend`, `apt-ecommerce`, `apt-project-source` and the file `apt-backend-requirements.md` were left unrenamed on purpose; rename together later.
- Open: DTDC courier adapter, Razorpay live credentials, staff email domain.
- Production settings to set: `JWT_SECRET`, `OTP_PEPPER`, `SIGNING_SECRET`, `CORS_ORIGINS`, secure cookies, `REDIS_URL`, `STORAGE_BACKEND=r2` with the R2 and CDN values, Razorpay keys (the start-up check refuses to run without them).
- New env vars: `JWT_SECRET`, `JWT_ISSUER`, `ACCESS_TOKEN_MINUTES`, `REFRESH_REUSE_GRACE_SECONDS`, `REDIS_URL`, `CACHE_ENABLED`, `CACHE_PREFIX`, `STORAGE_BACKEND`, `PRIVATE_DIR`, `R2_*`, `CDN_BASE_URL`, `SIGNED_URL_TTL_SECONDS`, `AWS_SECRET_NAME`, `AWS_REGION`. `API_KEYS` no longer exists.

---

## 3. Frontend (`apt-ecommerce`)

State (2026-12-14): the **web storefront runs entirely on the real API** (no mock data, no local catalogue, no local cart). `tsc` is clean for all packages and apps and `next build` succeeds for web. **Admin and mobile still use the old mock models** and are not migrated. Nothing has been exercised in a browser against a running API yet.

Web, done: catalogue (URL = backend query params, server filters/facets/sort, cursor "Load more"), product page (images, specs, reviews, related, delivery check), home (hero, categories, deals with countdown, popular), categories, navigation, server cart (guest cookie or account) with coupons, checkout (addresses, `/checkout/preview`, idempotent `POST /orders`, Razorpay window, verify), order success, orders list and detail (timeline, shipment, cancel, invoice download, support ticket), account (profile, addresses, notification channel, change password), assistant (real conversations and hand-off), policies, quote form, header/footer contact details from `/storefront/config`.

| # | Item | Type |
|---|------|------|
| F1 | `shop` and `account` clients in `packages/api-client` are real and used by web. `http-api.ts` still has stubs for the admin and mobile methods; they go when admin and mobile are migrated. In mock mode `shop.*` / `account.*` throw "needs the real backend". | PARTLY |
| F2 | `errorMessage()` / `fieldErrors()` in `packages/utils` (friendly text for known codes, request id on 5xx, field errors from `details`) are used by web forms and toasts. Not yet: a global banner for 426 (update required) and 503 (maintenance), 412 reload prompt. | PARTLY |
| F3 | Headers done: Bearer, `X-Request-Id`, `X-Client`, mobile `X-App-Platform/Version`, `Idempotency-Key`, `If-Match`. `X-Api-Key` and CSRF were removed. | DONE |
| F4 | Web uses `Wire` types through `packages/types/src/domain.ts` (`ProductCard`, `ProductDetail`, `Cart`, `ProductQuery`, …). The old UI models (`Product`, `Order`, numeric ids) are still used by admin and mobile. | PARTLY |
| F5 | Mock API returns the same envelope and error codes (kept only for admin/mobile until migrated). | DONE |
| F6 | Cursor pagination: catalogue uses `useInfiniteQuery`; orders list loads the first page only; admin and mobile lists not done. | PARTLY |
| F7 | Rebrand applied across both repos (see 2.6 for what to confirm). | DONE |
| F8 | Local origins added to the backend CORS defaults (3000, 3100, 8081, 19006); set `CORS_ORIGINS` per environment. | DONE |
| F9 | File links: web order invoice uses `http.download`. Not yet: admin exports/labels/packing slips, mobile `Linking.openURL`, replacement evidence. | PARTLY |
| F10 | Web: header shows the real signed-in user (`useCustomerSession`), logout calls the API, checkout/orders/account need sign-in. Wishlist is a local list on web (`useSavedProductsStore`); sync with `/me/wishlist` and `/me/wishlist/merge` after sign-in is not wired. Mobile: no sign-in screens, tokens in memory (add `expo-secure-store`). | PARTLY |
| F11 | **Admin app** (1,787 lines, 15 files) and **mobile app** (3,914 lines, 53 files) are not migrated; mobile still uses the legacy `useWishlistStore`. Admin needs typed DTOs first (see F13). | TODO |
| F12 | Web gaps: replacement requests (needs the evidence upload flow), writing a review from an order (the product page has the form; the orders screen's modal is not wired), "reorder", customer avatar (no endpoint), mobile-number sign-up and Google sign-in (show "not available"), server-rendered product metadata (page title only). | TODO |
| F13 | Wire type weak spots to tighten in the backend DTOs: admin `ListProductsOut.data` is `Record<string, unknown>[]`, about 150 `unknown` fields (e.g. `OrderDetailOut.shippingAddress`, `payment` on the order list). `CartOut.coupon/offer` were typed in this pass. | TODO |
| F14 | Razorpay: the web client loads `checkout.razorpay.com`; needs a real test key pair on the backend to try the full payment flow. | TODO |

---

## 4. Suggested order
1. B1 + B2: run the full suite and the migration check once.
2. B21: commit in slices.
3. Try Redis, R2 and Secrets Manager for real (B30a, B26a, B27a).
4. Frontend: try the web storefront against a running API, then F11 (admin, mobile), F12, F13.
5. B17 remaining conversions, B5 shim removal, B22 docs.

## Added: review media, category description, multi-product quotes
- API docs (`docs/api/*`, `openapi.yaml`) not yet updated for: `POST /me/review-media`, `POST /products/{id}/reviews`, `description` on categories, `items` on quotes.
- Reviews publish immediately and uploaded video is public; no moderation endpoint or UI yet.
- Admin quote reply still takes one unit price and quantity; per-line pricing for multi-product quotes is not built.
- Admin categories use the mock layer (`listCategoryEntries`/`saveCategoryEntry` are `notReady` on the real API); wire to `POST/PATCH /admin/categories` with the F11 migration.
- Admin and mobile quote views still show a single product; mobile quote form is single-product.
- `ReviewModal` in web orders is still unwired; the new `ReviewForm` is on the product Reviews tab.
- Not exercised in a browser: the web review form and the multi-product quote form (typechecked only).
