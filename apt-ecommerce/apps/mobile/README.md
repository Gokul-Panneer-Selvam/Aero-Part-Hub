# AeroPartHub mobile app (Expo / React Native)

The customer store and the staff admin section in one app. It runs on **mock data** today; it is not yet connected to the API.

## Run it

From `apt-ecommerce` (the workspace root):

```bash
npm install
npm run mobile
```

Scan the QR code with Expo Go, or press `a` (Android emulator), `i` (iOS simulator) or `w` (browser).

```bash
npm run typecheck -w @aeroparthub/mobile
```

## Layout

| Path | What it holds |
|---|---|
| `src/app` | Screens (file-based routing with `expo-router`); staff screens are under `src/app/admin` |
| `src/components` | Shared UI, including the store and admin headers |
| `src/lib` | Providers and the API client setup |
| `../../packages` | Types, API client, data hooks, store and design tokens shared with the web apps |

**Admin sign-in:** profile icon → *Sign in or create account* → **Admin login**. Use any `@aeroparthub.co` email with password `admin123` (mock mode only).

The store screens mirror the web store's phone layout. The bulk quote form here still takes a single product.

More: [frontend README](../../README.md) · [architecture](../../ARCHITECTURE.md)
