# AeroPartHub

Full-stack e-commerce platform for the AeroPartHub store (drone and aviation parts): a customer storefront, a staff admin console, a mobile app and the REST API behind them.

| Folder | What it is | Read first |
|---|---|---|
| [`apt-backend`](apt-backend/README.md) | REST API: FastAPI, SQLAlchemy 2, PostgreSQL 16, Alembic | [Backend README](apt-backend/README.md) |
| [`apt-ecommerce`](apt-ecommerce/README.md) | Web store, admin console and Expo mobile app, sharing TypeScript packages (npm workspaces) | [Frontend README](apt-ecommerce/README.md) |

For what each folder and file is for, see [PROJECT-STRUCTURE.md](PROJECT-STRUCTURE.md).

## What works against what

| App | Data |
|---|---|
| Web store (`:3000`) | The real API. It needs the backend running. |
| Admin console (`:3100`) | Mock data in the browser. Not yet connected to the API. |
| Mobile app (Expo) | Mock data on the device. Not yet connected to the API. |

Open work is tracked in [apt-backend/docs/REMAINING-WORK.md](apt-backend/docs/REMAINING-WORK.md).

## Run the web store end to end

1. Start the API: follow [the backend quick start](apt-backend/README.md#run-it).
2. In `apt-ecommerce/apps/web/.env.local` set `NEXT_PUBLIC_API_URL=http://localhost:8000`.
3. From `apt-ecommerce`: `npm install`, then `npm run web`, and open <http://localhost:3000>.

The admin console and mobile app need no backend: `npm run admin` or `npm run mobile`.
