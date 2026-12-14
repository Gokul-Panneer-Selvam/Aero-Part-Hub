"""Object storage for uploads and generated files: Cloudflare R2 (S3 API) in production, a local folder in development.

Two kinds of object:
  * public  - product and category images. Stored once, served through the CDN at `CDN_BASE_URL/<key>`; the database keeps only the key.
  * private - invoices, exports, labels, customer evidence photos. Never public: handed out as short-lived signed URLs.

Switch with STORAGE_BACKEND=r2 (needs `boto3` and the R2_* settings). Local mode signs its own links (`/api/v1/files/<token>`) so the
same code path works on a laptop.
"""
from __future__ import annotations

import re
import time
from pathlib import Path
from typing import Any
from urllib.parse import quote

from config import API_PREFIX, AppConfig
from utils import jwt_util
from utils.logger_util import get_logger

log = get_logger("aeroparthub.storage")
ROOT = Path(__file__).resolve().parents[1]
SAFE_KEY = re.compile(r"^[A-Za-z0-9._\-/]{1,300}$")
PUBLIC_CACHE = "public, max-age=31536000, immutable"


def _check_key(key: str) -> str:
    if not SAFE_KEY.match(key) or ".." in key.split("/") or key.startswith("/"):
        raise ValueError(f"unsafe storage key: {key!r}")
    return key


def _disposition(filename: str) -> str:
    safe = re.sub(r'[^A-Za-z0-9._\- ]', "_", filename)[:120] or "download"
    return f'attachment; filename="{safe}"; filename*=UTF-8\'\'{quote(filename[:120])}'


class LocalStorage:
    kind = "local"

    @property
    def public_root(self) -> Path:
        up = Path(AppConfig.get().upload_dir)
        return up if up.is_absolute() else ROOT / up

    @property
    def private_root(self) -> Path:
        priv = Path(AppConfig.get().private_dir)
        return priv if priv.is_absolute() else ROOT / priv

    def _path(self, key: str, private: bool) -> Path:
        return (self.private_root if private else self.public_root) / _check_key(key)

    def put(self, key: str, data: bytes, content_type: str, *, private: bool = False) -> str:
        path = self._path(key, private)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return key

    def read(self, key: str, *, private: bool = True) -> bytes:
        return self._path(key, private).read_bytes()

    def delete(self, key: str, *, private: bool = False) -> None:
        self._path(key, private).unlink(missing_ok=True)

    def delete_prefix(self, prefix: str, *, private: bool = False) -> None:
        import shutil

        shutil.rmtree(self._path(prefix.rstrip("/"), private), ignore_errors=True)

    def public_url(self, key: str) -> str:
        cfg = AppConfig.get()
        return f"{cfg.public_base_url.rstrip('/')}/static/uploads/{_check_key(key)}"

    def signed_url(self, key: str, *, filename: str, content_type: str, ttl: int | None = None) -> tuple[str, int]:
        cfg = AppConfig.get()
        ttl = ttl or cfg.signed_url_ttl_seconds
        exp = int(time.time()) + ttl
        token = jwt_util.encode({"iss": cfg.jwt_issuer, "typ": "file", "key": _check_key(key), "fn": filename, "ct": content_type, "exp": exp}, cfg.jwt_secret)
        return f"{cfg.public_base_url.rstrip('/')}{API_PREFIX}/files/{token}", exp


class R2Storage:
    kind = "r2"

    def __init__(self, client: Any | None = None) -> None:
        cfg = AppConfig.get()
        if client is None:
            import boto3  # optional dependency, only needed with STORAGE_BACKEND=r2

            endpoint = cfg.r2_endpoint or f"https://{cfg.r2_account_id}.r2.cloudflarestorage.com"
            client = boto3.client("s3", endpoint_url=endpoint, aws_access_key_id=cfg.r2_access_key_id, aws_secret_access_key=cfg.r2_secret_access_key, region_name="auto")
        self.s3 = client
        self.public_bucket, self.private_bucket = cfg.r2_public_bucket, cfg.r2_private_bucket

    def put(self, key: str, data: bytes, content_type: str, *, private: bool = False) -> str:
        extra = {} if private else {"CacheControl": PUBLIC_CACHE}
        self.s3.put_object(Bucket=self.private_bucket if private else self.public_bucket, Key=_check_key(key), Body=data, ContentType=content_type, **extra)
        return key

    def read(self, key: str, *, private: bool = True) -> bytes:
        return self.s3.get_object(Bucket=self.private_bucket if private else self.public_bucket, Key=_check_key(key))["Body"].read()

    def delete(self, key: str, *, private: bool = False) -> None:
        self.s3.delete_object(Bucket=self.private_bucket if private else self.public_bucket, Key=_check_key(key))

    def delete_prefix(self, prefix: str, *, private: bool = False) -> None:
        bucket = self.private_bucket if private else self.public_bucket
        listing = self.s3.list_objects_v2(Bucket=bucket, Prefix=_check_key(prefix.rstrip("/")) + "/")
        for obj in listing.get("Contents", []):
            self.s3.delete_object(Bucket=bucket, Key=obj["Key"])

    def public_url(self, key: str) -> str:
        return f"{AppConfig.get().cdn_base_url.rstrip('/')}/{_check_key(key)}"

    def signed_url(self, key: str, *, filename: str, content_type: str, ttl: int | None = None) -> tuple[str, int]:
        ttl = ttl or AppConfig.get().signed_url_ttl_seconds
        url = self.s3.generate_presigned_url(
            "get_object", ExpiresIn=ttl,
            Params={"Bucket": self.private_bucket, "Key": _check_key(key), "ResponseContentDisposition": _disposition(filename), "ResponseContentType": content_type},
        )
        return url, int(time.time()) + ttl


_storage: LocalStorage | R2Storage | None = None


def get_storage() -> LocalStorage | R2Storage:
    global _storage
    if _storage is None:
        _storage = R2Storage() if AppConfig.get().storage_backend == "r2" else LocalStorage()
    return _storage


def set_storage(storage: LocalStorage | R2Storage | None) -> None:
    """Tests and start-up: replace (or clear, with None) the process-wide storage."""
    global _storage
    _storage = storage


def asset_url(path: str | None) -> str | None:
    """The public URL for an image path stored in the database (an object key, a legacy `static/...` path, or already a full URL)."""
    if not path:
        return path
    if path.startswith(("http://", "https://")):
        return path
    if path.startswith("static/") or path.startswith("/static/"):
        return AppConfig.get().public_base_url.rstrip("/") + "/" + path.lstrip("/")
    base, _, query = path.partition("?")
    url = get_storage().public_url(base)
    return f"{url}?{query}" if query else url
