"""Test fixtures: a throw-away embedded PostgreSQL, migrated with Alembic and seeded once per session."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import psycopg
import pgserver
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


@pytest.fixture(scope="module")
def database_url(tmp_path_factory):
    pgdata = tmp_path_factory.mktemp("pgdata")  # fresh database per test module (isolation)
    srv = pgserver.get_server(str(pgdata), cleanup_mode="delete")
    admin = srv.get_uri()
    with psycopg.connect(admin, autocommit=True) as c:
        c.execute("CREATE DATABASE aeroparthub_test")
    url = admin.rsplit("/", 1)[0] + "/aeroparthub_test"
    yield url.replace("postgresql://", "postgresql+psycopg://", 1)
    srv.cleanup()


@pytest.fixture(scope="module")
def app(database_url):
    os.environ["DATABASE_URL"] = database_url
    os.environ["APP_ENV"] = "test"
    os.environ.setdefault("STRICT_RESPONSES", "true")  # every JSON response must fit its response DTO
    os.environ["PUBLIC_BASE_URL"] = "http://testserver"
    os.environ["EMAIL_PROVIDER"] = "memory"
    os.environ["SOCIAL_PROVIDER"] = "mock"
    os.environ["RATE_LIMIT_ENABLED"] = "false"
    os.environ["CACHE_ENABLED"] = "false"  # tests read straight after writing through the database; test_cache.py turns it on
    os.environ["ARGON2_TIME_COST"] = "1"
    os.environ["ARGON2_MEMORY_KIB"] = "64"
    from alembic import command
    from alembic.config import Config

    from config import AppConfig
    from clients.db_client import Database

    AppConfig.reset()
    Database.reset_for_tests()
    from utils.ratelimit_util import reset_rate_limits
    from utils.password_util import reset_hasher
    from clients.email_client import EmailChannelFactory, MemoryEmailChannel

    reset_hasher()
    reset_rate_limits()
    from clients.bedrock_client import BedrockClientFactory
    from clients.cache_client import reset_cache
    from clients.storage_client import set_storage

    BedrockClientFactory.reset()
    reset_cache()
    set_storage(None)
    EmailChannelFactory.reset()
    MemoryEmailChannel.clear()
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "migrations"))
    cfg.set_main_option("sqlalchemy.url", database_url)
    command.upgrade(cfg, "head")

    from seed.seed_run import seed

    with Database.get_instance().session() as s:
        seed(s, reset=True)
        s.commit()
    from main import create_app

    return create_app()


@pytest.fixture(scope="module")
def client(app):
    from fastapi.testclient import TestClient

    with TestClient(app) as c:
        yield c


STAFF_PASSWORD = "AeroPartHub@123"  # seeded development staff (app/seed/run.py)


def staff_login(client, email: str = "owner@aeroparthub.co", password: str = STAFF_PASSWORD):
    """Sign a seeded staff member in as a native client; returns (response, auth headers)."""
    r = client.post(f"{API}/auth/staff/login", json={"email": email, "password": password}, headers={"X-Client": "mobile"})
    headers = {"Authorization": f"Bearer {r.json()["data"]['token']}"} if r.status_code == 200 else {}
    return r, headers


def last_email(address: str, template: str | None = None):
    from clients.email_client import MemoryEmailChannel

    mails = MemoryEmailChannel.to(address, template)
    assert mails, f"no {template or ''} email sent to {address}"
    return mails[-1]


def last_otp(address: str) -> str:
    return last_email(address, "otp").params["code"]


@pytest.fixture(scope="module")
def admin(client):
    r, headers = staff_login(client)
    assert r.status_code == 200, r.text
    return headers


@pytest.fixture()
def db():
    from clients.db_client import Database

    with Database.get_instance().session() as s:
        yield s


API = "/api/v1"


def products_by_sku(client, **params):
    r = client.get(f"{API}/products", params={"limit": 100, **params})
    assert r.status_code == 200, r.text
    return r.json()["data"]


# ───────────────────────── M03 helpers ─────────────────────────
MOBILE = {"X-Client": "mobile"}
GOOD_PASSWORD = "Str0ng!Pass"


def register_customer(client, email: str, name: str = "Test User", password: str = GOOD_PASSWORD):
    """Full sign-up: email -> OTP -> name+password. Returns (response, bearer headers)."""
    r = client.post(f"{API}/auth/register", json={"email": email})
    assert r.status_code == 201, r.text
    v = client.post(f"{API}/auth/otp/verify", json={"challengeId": r.json()["data"]["challenge"]["challengeId"], "code": last_otp(email)})
    assert v.status_code == 200, v.text
    c = client.post(f"{API}/auth/register/complete", json={"registrationToken": v.json()["data"]["registrationToken"], "fullName": name, "password": password}, headers=MOBILE)
    assert c.status_code == 201, c.text
    return c, {"Authorization": f"Bearer {c.json()["data"]['token']}"}


def customer_login(client, email: str, password: str = GOOD_PASSWORD):
    r = client.post(f"{API}/auth/login", json={"email": email, "password": password}, headers=MOBILE)
    return r, ({"Authorization": f"Bearer {r.json()["data"]['token']}"} if r.status_code == 200 else {})


def link_token(address: str, template: str) -> str:
    return last_email(address, template).text.split("token=")[1].split()[0]


@pytest.fixture()
def web(app):
    """A separate cookie-carrying browser-like client (the shared `client` sends bearer tokens only)."""
    from fastapi.testclient import TestClient

    with TestClient(app) as c:
        yield c
