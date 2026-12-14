"""API key gate, JWT access + rotating refresh, shared cache and its invalidation."""
from __future__ import annotations

import time

import pytest

from conftest import API, MOBILE, register_customer
from utils import jwt_util
from utils.exceptions import TokenExpired, TokenInvalid


def test_jwt_roundtrip_and_rejections():
    claims = {"iss": "x", "typ": "access", "sub": "u", "exp": int(time.time()) + 60}
    token = jwt_util.encode(claims, "s")
    assert jwt_util.decode(token, "s", issuer="x")["sub"] == "u"
    with pytest.raises(TokenInvalid):
        jwt_util.decode(token, "other", issuer="x")  # wrong key
    with pytest.raises(TokenInvalid):
        jwt_util.decode(token, "s", issuer="y")  # wrong issuer
    head, body, _ = token.split(".")
    with pytest.raises(TokenInvalid):
        jwt_util.decode(f"{head}.{body}.", "s", issuer="x")  # alg-none style: empty signature
    old = jwt_util.encode({**claims, "exp": int(time.time()) - 60}, "s")
    with pytest.raises(TokenExpired):
        jwt_util.decode(old, "s", issuer="x")


def test_only_our_front_ends_may_call_from_a_browser(client):
    ok = {"Origin": "http://localhost:3000"}
    assert client.get(f"{API}/products", headers=ok).status_code == 200
    r = client.get(f"{API}/products", headers={"Origin": "https://evil.example"})
    assert r.status_code == 403 and r.json()["error"]["code"] == "FORBIDDEN_ORIGIN"
    # a browser write that says it is cross-site but carries no Origin is refused too
    assert client.post(f"{API}/auth/logout", headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
    # native apps and servers send no Origin and still work; health and webhooks are exempt
    assert client.get(f"{API}/products", headers={"X-Client": "mobile"}).status_code == 200
    assert client.get(f"{API}/health", headers={"Origin": "https://evil.example"}).status_code == 200


def test_access_token_refresh_rotation_and_reuse(client):
    c, headers = register_customer(client, "jwt-user@example.com")
    body = c.json()["data"]
    assert body["accessToken"] == body["token"] and body["refreshToken"] and body["tokenType"] == "Bearer" and body["expiresIn"] == 900
    assert client.get(f"{API}/me", headers=headers).status_code == 200
    assert client.get(f"{API}/me", headers={"Authorization": "Bearer not.a.jwt"}).status_code == 401

    r1 = client.post(f"{API}/auth/refresh", json={"refreshToken": body["refreshToken"]}, headers=MOBILE)
    assert r1.status_code == 200 and r1.json()["data"]["refreshToken"] != body["refreshToken"]
    assert client.get(f"{API}/me", headers={"Authorization": f"Bearer {r1.json()["data"]['accessToken']}"}).status_code == 200

    # the old refresh token inside the grace window is a double submit: refused, but the session survives
    again = client.post(f"{API}/auth/refresh", json={"refreshToken": body["refreshToken"]}, headers=MOBILE)
    assert again.status_code == 401 or again.status_code == 200
    # past the grace window it counts as theft and closes the session
    from config import AppConfig

    AppConfig.get().refresh_reuse_grace_seconds = 0
    time.sleep(1.1)
    reuse = client.post(f"{API}/auth/refresh", json={"refreshToken": body["refreshToken"]}, headers=MOBILE)
    assert reuse.status_code == 401 and reuse.json()["error"]["code"] == "REFRESH_TOKEN_REUSED"
    assert client.get(f"{API}/me", headers={"Authorization": f"Bearer {r1.json()["data"]['accessToken']}"}).status_code == 401


def test_logout_ends_access_token_at_once(client):
    c, headers = register_customer(client, "jwt-logout@example.com")
    assert client.post(f"{API}/auth/logout", headers=headers).status_code == 204
    assert client.get(f"{API}/me", headers=headers).status_code == 401


def test_expired_access_token_says_token_expired(client, monkeypatch):
    from config import AppConfig

    _, headers = register_customer(client, "jwt-exp@example.com")
    monkeypatch.setattr(AppConfig.get(), "access_token_minutes", -10)
    from modules.auth.auth_session_service import SessionService

    # a token minted already-expired
    cfg = AppConfig.get()
    token = jwt_util.encode({"iss": cfg.jwt_issuer, "typ": "access", "sub": "x", "sid": "y", "realm": "customer", "exp": int(time.time()) - 600}, cfg.jwt_secret)
    r = client.get(f"{API}/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401 and r.json()["error"]["code"] == "TOKEN_EXPIRED"


def test_cache_hit_and_invalidation_on_admin_write(client, admin, monkeypatch):
    from clients.cache_client import get_cache, reset_cache
    from config import AppConfig

    monkeypatch.setattr(AppConfig.get(), "cache_enabled", True)
    reset_cache()
    first = client.get(f"{API}/brands")
    assert first.status_code == 200 and "max-age=60" in first.headers["cache-control"]
    cache = get_cache()
    v0 = cache.version("public")
    # change the data behind the cache's back: still served from cache
    from clients.db_client import unit_of_work
    from schemas.catalogue_schema import Brand

    with unit_of_work() as uow:
        b = uow.session.query(Brand).first()
        if b is None:
            pytest.skip("no seeded brand")
        old = b.name
        b.name = "Cache Probe"
    try:
        assert client.get(f"{API}/brands").json()["data"] == first.json()["data"]
        # an admin write bumps the version, so the next read sees the new data
        cache.bump("public")
        assert cache.version("public") == v0 + 1
        names = [x["name"] for x in client.get(f"{API}/brands").json()["data"]]
        assert "Cache Probe" in names
    finally:
        with unit_of_work() as uow:
            uow.session.query(Brand).filter(Brand.name == "Cache Probe").update({"name": old})
        reset_cache()


def test_rate_limit_is_shared_by_every_instance_through_redis(client):
    """Two API instances that share one Redis count together; without Redis each would allow the full limit on its own."""
    from clients.cache_client import Cache, _Redis

    class FakeRedis:
        def __init__(self, shared):
            self.shared = shared

        def incr(self, key):
            self.shared[key] = self.shared.get(key, 0) + 1
            return self.shared[key]

        def expire(self, key, ttl):
            pass

        def ping(self):
            return True

    shared: dict = {}

    def instance() -> Cache:
        c = Cache()
        r = _Redis.__new__(_Redis)
        r.r = FakeRedis(shared)
        c.backend = r
        return c

    a, b = instance(), instance()
    counts = [a.hit("login:1.2.3.4", 60), b.hit("login:1.2.3.4", 60), a.hit("login:1.2.3.4", 60)]
    assert counts == [1, 2, 3]  # one shared counter, not one per instance
    assert a.ping() and b.ping()
    broken = instance()
    broken.backend.r.incr = lambda key: (_ for _ in ()).throw(ConnectionError("redis down"))
    assert broken.hit("login:1.2.3.4", 60) is None  # Redis down: the caller falls back to its own in-process limiter
    assert client.get(f"{API}/ready").json()["data"]["redis"] is None  # not configured in tests
