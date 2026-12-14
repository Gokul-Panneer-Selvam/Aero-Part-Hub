"""Migration drift check: migrate an empty throw-away database to head and compare it with the ORM models.

    .venv/Scripts/python.exe scripts/check_migrations.py

Exit code 1 when the models and the migrations disagree (a column, index or constraint is in one but not the other).
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import psycopg  # noqa: E402
import pgserver  # noqa: E402
from alembic import command  # noqa: E402
from alembic.autogenerate import compare_metadata  # noqa: E402
from alembic.config import Config  # noqa: E402
from alembic.migration import MigrationContext  # noqa: E402
from alembic.script import ScriptDirectory  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402

import schemas  # noqa: E402,F401  (registers every table)
from schemas.base_schema import Base  # noqa: E402


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        srv = pgserver.get_server(str(Path(tmp) / "pgdata"), cleanup_mode="delete")
        try:
            admin = srv.get_uri()
            with psycopg.connect(admin, autocommit=True) as c:
                c.execute("CREATE DATABASE drift_check")
            url = admin.rsplit("/", 1)[0].replace("postgresql://", "postgresql+psycopg://", 1) + "/drift_check"
            cfg = Config(str(ROOT / "alembic.ini"))
            cfg.set_main_option("script_location", str(ROOT / "migrations"))
            cfg.set_main_option("sqlalchemy.url", url)
            heads = ScriptDirectory.from_config(cfg).get_heads()
            print(f"heads: {heads}")
            command.upgrade(cfg, "head")
            engine = create_engine(url)
            with engine.connect() as conn:
                diff = compare_metadata(MigrationContext.configure(conn, opts={"compare_type": True}), Base.metadata)
            engine.dispose()
            for d in diff:
                print("DRIFT:", d)
            print(f"{len(diff)} differences, {len(heads)} head(s)")
            return 1 if diff or len(heads) != 1 else 0
        finally:
            srv.cleanup()


if __name__ == "__main__":
    sys.exit(main())
