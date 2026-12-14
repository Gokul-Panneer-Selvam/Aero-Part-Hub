"""Start an embedded PostgreSQL (no Docker needed) and write DATABASE_URL into .env.

    python scripts/dev_db.py          # start (idempotent), keeps running after this script exits
    python scripts/dev_db.py stop     # stop it

Production and CI use real PostgreSQL (docker-compose.yml). This is a convenience for laptops without Docker.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pgserver
import psycopg

ROOT = Path(__file__).resolve().parent.parent
PGDATA = ROOT / ".pgdata"
ENV = ROOT / ".env"
DB = "aeroparthub"


def write_env(url: str) -> None:
    lines = ENV.read_text().splitlines() if ENV.exists() else []
    lines = [l for l in lines if not l.startswith("DATABASE_URL=")]
    lines.append(f"DATABASE_URL={url}")
    ENV.write_text("\n".join(lines) + "\n")


def main() -> None:
    if len(sys.argv) > 1 and sys.argv[1] == "stop":
        srv = pgserver.get_server(PGDATA, cleanup_mode="stop")
        srv.cleanup()
        print("stopped")
        return
    srv = pgserver.get_server(PGDATA, cleanup_mode=None)  # None: leave running when this script exits
    admin_uri = srv.get_uri()
    with psycopg.connect(admin_uri, autocommit=True) as c:
        if not c.execute("SELECT 1 FROM pg_database WHERE datname = %s", (DB,)).fetchone():
            c.execute(f'CREATE DATABASE "{DB}"')
    uri = re.sub(r"/[^/]*$", f"/{DB}", admin_uri)
    url = uri.replace("postgresql://", "postgresql+psycopg://", 1)
    write_env(url)
    print(f"Embedded PostgreSQL running.\nDATABASE_URL={url}\n(written to .env)")


if __name__ == "__main__":
    main()
