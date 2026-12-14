"""Object storage (R2 + local), signed file links, CDN URLs."""
from __future__ import annotations

import time

import pytest

from conftest import API


class FakeS3:
    """Just enough of boto3's S3 client to check what the R2 adapter sends."""

    def __init__(self):
        self.puts, self.deleted, self.objects = [], [], {}

    def put_object(self, **kw):
        self.puts.append(kw)
        self.objects[(kw["Bucket"], kw["Key"])] = kw["Body"]

    def get_object(self, Bucket, Key):
        import io

        return {"Body": io.BytesIO(self.objects[(Bucket, Key)])}

    def delete_object(self, Bucket, Key):
        self.deleted.append((Bucket, Key))

    def list_objects_v2(self, Bucket, Prefix):
        return {"Contents": [{"Key": k} for (b, k) in self.objects if b == Bucket and k.startswith(Prefix)]}

    def generate_presigned_url(self, op, Params, ExpiresIn):
        return f"https://r2.example/{Params['Bucket']}/{Params['Key']}?exp={ExpiresIn}&cd={Params['ResponseContentDisposition']}"


def test_r2_adapter_buckets_urls_and_signing(monkeypatch):
    from clients.storage_client import R2Storage, asset_url, set_storage
    from config import AppConfig

    cfg = AppConfig.get()
    monkeypatch.setattr(cfg, "r2_public_bucket", "pub")
    monkeypatch.setattr(cfg, "r2_private_bucket", "priv")
    monkeypatch.setattr(cfg, "cdn_base_url", "https://cdn.example.com/")
    s3 = FakeS3()
    set_storage(R2Storage(s3))
    try:
        from clients.storage_client import get_storage

        st = get_storage()
        st.put("products/a.png", b"x", "image/png")
        st.put("invoices/f/inv.pdf", b"y", "application/pdf", private=True)
        assert s3.puts[0]["Bucket"] == "pub" and "immutable" in s3.puts[0]["CacheControl"]
        assert s3.puts[1]["Bucket"] == "priv" and "CacheControl" not in s3.puts[1]
        assert asset_url("products/a.png") == "https://cdn.example.com/products/a.png"
        assert asset_url("static/images/x.webp").endswith("/static/images/x.webp") and asset_url("https://h/x.png") == "https://h/x.png"
        url, exp = st.signed_url("invoices/f/inv.pdf", filename="inv 1.pdf", content_type="application/pdf", ttl=60)
        assert url.startswith("https://r2.example/priv/invoices/f/inv.pdf?exp=60") and "attachment" in url and exp > time.time()
        with pytest.raises(ValueError):
            st.put("../etc/passwd", b"", "text/plain")
    finally:
        set_storage(None)


def test_file_links_are_signed_expire_and_cannot_be_forged(client, admin):
    r = client.get(f"{API}/admin/products/import/template", headers=admin)
    body = r.json()["data"] if "data" in r.json()["data"] else r.json()["data"]
    assert r.status_code == 200 and body["filename"] == "aeroparthub-products-template.csv" and body["url"].startswith("http://testserver/api/v1/files/")
    ok = client.get(body["url"])
    assert ok.status_code == 200 and ok.headers["content-type"].startswith("text/csv") and "attachment" in ok.headers["content-disposition"]
    assert client.get(body["url"][:-3] + "abc").status_code == 401  # tampered signature
    from config import AppConfig
    from utils import jwt_util

    cfg = AppConfig.get()
    old = jwt_util.encode({"iss": cfg.jwt_issuer, "typ": "file", "key": "x", "fn": "x", "ct": "text/plain", "exp": int(time.time()) - 60}, cfg.jwt_secret)
    assert client.get(f"{API}/files/{old}").json()["error"]["code"] == "TOKEN_EXPIRED"
    access = jwt_util.encode({"iss": cfg.jwt_issuer, "typ": "access", "key": "x", "exp": int(time.time()) + 60}, cfg.jwt_secret)
    assert client.get(f"{API}/files/{access}").status_code == 401  # an access token is not a file link


def test_secrets_manager_values_win_only_when_configured(monkeypatch):
    import json

    from clients import secrets_client
    from config import Settings

    monkeypatch.delenv("AWS_SECRET_NAME", raising=False)
    calls = []
    monkeypatch.setattr(secrets_client, "fetcher", lambda *a: calls.append(a) or "{}")
    assert Settings().jwt_secret.startswith("dev-") and calls == []  # not configured: nothing is fetched, the environment is used

    monkeypatch.setenv("AWS_SECRET_NAME", "aeroparthub/prod")
    monkeypatch.setenv("AWS_REGION", "ap-south-1")
    monkeypatch.setenv("JWT_SECRET", "from-env")
    monkeypatch.setattr(secrets_client, "fetcher", lambda *a: calls.append(a) or json.dumps({"JWT_SECRET": "from-secrets-manager", "CORS_ORIGINS": '["https://a.example"]', "UNKNOWN_KEY": "x"}))
    s = Settings()
    assert s.jwt_secret == "from-secrets-manager" and s.cors_origins == ["https://a.example"] and calls[-1][:2] == ("aeroparthub/prod", "ap-south-1")

    def broken(*a):
        raise RuntimeError("denied")

    monkeypatch.setattr(secrets_client, "fetcher", broken)
    assert Settings().jwt_secret == "from-env"  # development: warn and fall back to the environment
    monkeypatch.setenv("APP_ENV", "production")
    with pytest.raises(RuntimeError, match="Secrets Manager"):
        Settings()  # production: refuse to start without the secrets
