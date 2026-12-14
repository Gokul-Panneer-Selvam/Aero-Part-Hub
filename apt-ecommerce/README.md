# AeroPartHub frontend (web, admin, mobile)

Customer storefront and staff console (**Next.js**) and a mobile app (**Expo / React Native**) sharing one set of TypeScript packages.

| App | Port | Data |
|---|---|---|
| `apps/web` storefront | 3000 | **Real API** ([`apt-backend`](../apt-backend/README.md)); the catalogue, cart and account need it |
| `apps/admin` console | 3100 | Mock data in memory |
| `apps/mobile` app | Expo | Mock data in memory |

Design source: the Replit design export (kept outside this repository). Architecture, decisions and conventions: **[ARCHITECTURE.md](./ARCHITECTURE.md)** (read it before changing structure).

## Quick start

```bash
npm install            # once, at the repo root
npm run web            # Store  -> http://localhost:3000
npm run admin          # Admin  -> http://localhost:3100  (demo login: admin@aeroparthub.co / admin123)
npm run mobile         # Expo dev server — scan the QR with Expo Go
npm run typecheck      # all workspaces
npm run build:web      # production build of the store
npm run build:admin    # production build of the admin console
```

### API mode

| App | File | Settings |
|---|---|---|
| web | `apps/web/.env.local` | `NEXT_PUBLIC_API_URL=http://localhost:8000` (required) |
| admin | `apps/admin/.env.local` | leave unset, so it uses mock data |
| mobile | `apps/mobile/.env` | leave unset, so it uses mock data |

A configured API URL selects the real backend; without one the app uses the mock (`*_API_MODE=mock` or `http` forces it). The admin and mobile screens are not implemented against the real API yet, so do not point them at it. `NEXT_PUBLIC_STORE_URL` / `EXPO_PUBLIC_STORE_URL` set the "View store" link (default `http://localhost:3000`).

After backend response or request shapes change, regenerate the shared types from `apt-backend`:

```bash
.venv\Scripts\python scripts\gen_ts_types.py ..\apt-ecommerce\packages\types\src\wire.ts
```

## Layout

```
apps/web        Next.js storefront (routes in src/app, UI by feature in src/features)
apps/admin      Next.js admin console (separate app + URL; role-aware sidebar)
apps/mobile     Expo app: customer store + admin section (Sign in screen -> Admin login)
packages/       types · utils · mock-data · api-client · data · store · design-tokens · config
```

## Try the store

With the API running and seeded: create an account (the sign-up code is printed in the API server log), add a product to the cart, and check out. Also on the web store:

* **Reviews:** a product's Reviews tab has *Write a review* with up to 5 photos, or 4 photos and one short video. Only a delivered purchase can be reviewed.
* **Bulk quote:** the request form takes several products, each with its own quantity (*Add product*).

Payments use the backend's mock provider by default.

## Admin console

* **Web:** `http://localhost:3100` - sign in with any `@aeroparthub.co` email and password `admin123`, and pick a role (Owner/Admin, Inventory Manager, Order Manager, Support). The role decides which pages appear.
* **Mobile:** profile icon (top-right) -> *Sign in or create account* -> **Admin login**. Same demo credentials and roles.
* **27 pages in 10 groups, identical on web and mobile** (the design's full console): Storefront (hero content, homepage categories) · Dashboard (overview, sales insights, GST reports) · Catalogue (products, categories, brands) · Inventory (stock levels, add product, bulk upload, incoming stock, alerts, demand) · Orders (queue, replacements) · Customers · B2B (bulk quotes, B2B orders) · Marketing (deals, coupons, abandoned carts, offer broadcast) · Support (tickets) · Staff & settings (staff, staff activity, policy pages).
* Roles see only their groups (Owner/Admin: all; Inventory Manager: Storefront, Inventory, B2B; Order Manager: Orders; Support: Support). Every admin change is written to *Staff activity*.
* The admin console still works on in-memory mock data, so an admin edit does not appear in the web store. On mobile the store and admin share one app, so admin changes are visible there during a session.
* **Categories** (web admin): add categories and sub-categories and edit their descriptions. Built-in names are fixed.

Still not built from the design: brand editing, category editing on mobile (read-only lists today), per-staff permissions beyond roles, real file upload for hero images, and connecting the admin and mobile apps to the API.

## Mobile app notes

The mobile app mirrors the web apps' phone layouts - store and admin - (no bottom tabs, no footer). The profile icon in the header opens the account menu; **About AeroPartHub** there holds everything the web footer shows (app links, Shop / Support / Company links, payments, sales email, social links).
