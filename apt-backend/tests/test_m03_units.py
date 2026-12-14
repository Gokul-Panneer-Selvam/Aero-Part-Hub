"""M03 pure units + infrastructure behaviour (notifications queue, config guards, CLI, storefront OTP gate)."""
import pytest
from conftest import GOOD_PASSWORD, last_email, last_otp, link_token
from sqlalchemy import text

API = "/api/v1"


# ───────────────────────── pure units ─────────────────────────
@pytest.mark.parametrize(
    "pw,problems",
    [
        ("Str0ng!Pass", []),
        ("Ab1!abcd", []),
        ("short1!A", []),  # exactly 8
        ("Ab1!abc", ["MIN_LENGTH"]),
        ("alllower1!", ["UPPERCASE"]),
        ("NODIGITS!!a", ["DIGIT"]),
        ("NoSpecial12", ["SPECIAL"]),
        ("", ["MIN_LENGTH", "UPPERCASE", "DIGIT", "SPECIAL"]),
        ("A1!" + "a" * 130, ["MAX_LENGTH"]),
    ],
)
def test_password_policy(pw, problems):
    from utils.password_util import password_problems

    assert password_problems(pw) == problems


def test_argon2_hash_verify_roundtrip():
    from utils.password_util import get_hasher

    h = get_hasher()
    a, b = h.hash("Str0ng!Pass"), h.hash("Str0ng!Pass")
    assert a != b and a.startswith("$argon2id$")  # salted
    assert h.verify("Str0ng!Pass", a) and not h.verify("wrong", a) and not h.verify("x", "not-a-hash")


@pytest.mark.parametrize("g,ok", [("27AAPFU0939F1ZV", True), ("27aapfu0939f1zv", True), ("29AAGCB7383J1Z4", True), ("27AAPFU0939F1ZX", False), ("27AAPFU0939F1Z", False), ("99AAPFU0939F1ZV", False), ("ABAAPFU0939F1ZV", False), ("", False), ("27AAPFU0939F1AV", False)])
def test_gstin_validation(g, ok):
    from utils.india_util import is_valid_gstin

    assert is_valid_gstin(g) is ok


def test_gstin_checksum_matches_a_known_value():
    from utils.india_util import gstin_checksum

    assert gstin_checksum("27AAPFU0939F1Z") == "V"


def test_india_helpers():
    from utils.india_util import GST_STATES, PIN_RE, normalise_phone, resolve_state

    assert resolve_state("  tamil   NADU ") == ("Tamil Nadu", "33") and resolve_state("Narnia") is None
    assert len(set(GST_STATES.values())) == len(GST_STATES) == 36
    assert PIN_RE.match("560038") and not PIN_RE.match("060038") and not PIN_RE.match("56003")
    assert normalise_phone("98765 43210") == "+919876543210" and normalise_phone("+91 98765-43210") == "+919876543210"
    assert normalise_phone("+14155550123") == "+14155550123" and normalise_phone("5876543210") is None and normalise_phone("abc") is None


def test_navigation_sections():
    from utils.navigation_util import sections_for
    from utils.permission_util import ALL_PERMISSIONS, permissions_for

    assert len(sections_for(ALL_PERMISSIONS)) == 10
    assert sections_for(frozenset()) == []
    assert [s["key"] for s in sections_for(permissions_for(["support"]))] == ["support"]


def test_otp_challenge_view_masks_the_address():
    from datetime import datetime, timezone

    from schemas.auth_schema import OtpChallenge
    from modules.auth.auth_otp_service import challenge_view

    ch = OtpChallenge(id="otc_x", purpose="login", realm="customer", email="arjun.mehta@example.in", code_hash="x", expires_at=datetime.now(timezone.utc), resend_available_at=datetime.now(timezone.utc))
    assert challenge_view(ch)["maskedRecipient"] == "a" + "*" * 10 + "@example.in" and "code" not in str(challenge_view(ch)).lower().replace("challengeid", "")


def test_session_policy_matrix():
    from datetime import timedelta

    from modules.auth.auth_session_service import policy

    assert policy("staff", "web", False)[0] == timedelta(minutes=30)
    assert policy("customer", "web", True)[0] == timedelta(days=7)
    assert policy("customer", "web", False)[0] == timedelta(days=1)
    assert policy("customer", "mobile", False)[0] == timedelta(days=30)


def test_email_templates_render_and_unknown_template_fails():
    from modules.notification.notification_template_util import render

    subject, text_, html = render("otp", {"code": "123456", "purpose": "login"})
    assert "123456" in subject and "sign in" in text_ and html.startswith("<p>")
    assert "<script>" not in render("security_notice", {"subject": "x", "message": "<script>alert(1)</script>"})[2]  # HTML is escaped
    with pytest.raises(ValueError):
        render("nope", {})


def test_email_channel_factory_rules(monkeypatch):
    from config import AppConfig
    from clients.email_client import ConsoleEmailChannel, EmailChannelFactory, MemoryEmailChannel

    EmailChannelFactory.reset()
    assert isinstance(EmailChannelFactory.create("console"), ConsoleEmailChannel) and isinstance(EmailChannelFactory.create("memory"), MemoryEmailChannel)
    with pytest.raises(RuntimeError, match="Unknown EMAIL_PROVIDER"):
        EmailChannelFactory.create("carrier-pigeon")
    cfg = AppConfig.get()
    monkeypatch.setattr(cfg, "app_env", "production")
    with pytest.raises(RuntimeError, match="not allowed in production"):
        EmailChannelFactory.create("console")
    EmailChannelFactory.reset()


def test_production_config_check(monkeypatch):
    from config import AppConfig
    from main import _check_production_config

    cfg = AppConfig.get()
    _check_production_config(cfg)  # fine in test/dev
    monkeypatch.setattr(cfg, "app_env", "production")
    monkeypatch.setattr(cfg, "otp_pepper", "dev-otp-pepper-change-me")
    monkeypatch.setattr(cfg, "cookie_secure", False)
    monkeypatch.setattr(cfg, "social_provider", "mock")
    monkeypatch.setattr(cfg, "signing_secret", "dev-signing-secret-change-me")
    with pytest.raises(RuntimeError) as e:
        _check_production_config(cfg)
    assert "OTP_PEPPER" in str(e.value) and "COOKIE_SECURE" in str(e.value) and "mock" in str(e.value) and "SIGNING_SECRET" in str(e.value)
    monkeypatch.setattr(cfg, "otp_pepper", "x" * 40)
    monkeypatch.setattr(cfg, "signing_secret", "y" * 40)
    with pytest.raises(RuntimeError, match="JWT_SECRET"):
        _check_production_config(cfg)
    monkeypatch.setattr(cfg, "jwt_secret", "j" * 40)
    with pytest.raises(RuntimeError, match="REDIS_URL"):
        _check_production_config(cfg)
    monkeypatch.setattr(cfg, "redis_url", "redis://redis:6379/0")
    with pytest.raises(RuntimeError, match="STORAGE_BACKEND"):
        _check_production_config(cfg)
    monkeypatch.setattr(cfg, "storage_backend", "r2")
    with pytest.raises(RuntimeError, match="R2_PRIVATE_BUCKET"):
        _check_production_config(cfg)
    for k, v in dict(r2_account_id="acc", r2_access_key_id="k", r2_secret_access_key="s", r2_public_bucket="pub", r2_private_bucket="priv", cdn_base_url="https://cdn.example.com").items():
        monkeypatch.setattr(cfg, k, v)
    monkeypatch.setattr(cfg, "cookie_secure", True)
    monkeypatch.setattr(cfg, "social_provider", "google")
    with pytest.raises(RuntimeError, match="SELLER_GSTIN"):
        _check_production_config(cfg)
    monkeypatch.setattr(cfg, "seller_gstin", "29AAPFU0939F1ZR")
    monkeypatch.setattr(cfg, "seller_address", "1 Test Road, Bengaluru")
    with pytest.raises(RuntimeError, match="PAYMENT_PROVIDER"):
        _check_production_config(cfg)
    monkeypatch.setattr(cfg, "payment_provider", "razorpay")
    with pytest.raises(RuntimeError, match="RAZORPAY_WEBHOOK_SECRET"):
        _check_production_config(cfg)
    monkeypatch.setattr(cfg, "razorpay_key_id", "rzp_live_x")
    monkeypatch.setattr(cfg, "razorpay_key_secret", "s" * 20)
    monkeypatch.setattr(cfg, "razorpay_webhook_secret", "w" * 20)
    _check_production_config(cfg)


# ───────────────────────── notification queue ─────────────────────────
def test_failed_sends_are_retried_then_given_up(client, db):
    from clients.db_client import UnitOfWork
    from clients.email_client import EmailChannelFactory
    from modules.notification.notification_service import MAX_ATTEMPTS, NotificationService, dispatch_pending

    class Boom:
        def send(self, message):
            raise ConnectionError("smtp down")

    EmailChannelFactory.register("memory", lambda s: Boom())
    try:
        with UnitOfWork() as uow:
            nid = NotificationService(uow.session).enqueue_email("security_notice", "retry@example.com", {"subject": "s", "message": "m"})
        for attempt in range(1, MAX_ATTEMPTS + 1):
            db.execute(text("UPDATE notifications SET next_attempt_at = NULL WHERE id = :i"), {"i": nid})  # the backoff wait is tested in test_notifications.py
            db.commit()
            assert dispatch_pending() == 0
            db.expire_all()
            row = db.execute(text("SELECT status, attempts, last_error, next_attempt_at FROM notifications WHERE id = :i"), {"i": nid}).one()
            assert row.attempts == attempt and "smtp down" in row.last_error
            assert row.status == ("failed" if attempt == MAX_ATTEMPTS else "queued") and (row.next_attempt_at is None) == (attempt == MAX_ATTEMPTS)
        assert dispatch_pending() == 0  # failed rows are not picked up again
    finally:
        from clients.email_client import MemoryEmailChannel

        EmailChannelFactory.register("memory", lambda s: MemoryEmailChannel())


def test_email_is_sent_only_after_commit(client, db):
    """A request that fails (and rolls back) must not leave a queued or sent email behind."""
    from conftest import register_customer
    from clients.email_client import MemoryEmailChannel

    register_customer(client, "taken@example.com")
    before = len(MemoryEmailChannel.sent)
    assert client.post(f"{API}/auth/register", json={"email": "taken@example.com"}).status_code == 409  # fails before any OTP is queued
    assert client.post(f"{API}/admin/staff/invitations", json={"fullName": "No Auth", "email": "x@aeroparthub.co", "roles": ["support"]}).status_code == 401
    assert len(MemoryEmailChannel.sent) == before
    assert db.execute(text("SELECT count(*) FROM notifications WHERE recipient = 'x@aeroparthub.co'")).scalar_one() == 0


# ───────────────────────── CLI ─────────────────────────
def test_cli_create_owner(client, db):
    from cli import create_owner

    url = create_owner("founder@aeroparthub.co", "Founder One")
    assert "/setup-password?token=" in url
    with pytest.raises(SystemExit):
        create_owner("founder@aeroparthub.co", "Founder One")  # duplicate
    with pytest.raises(SystemExit):
        create_owner("someone@gmail.com", "Outsider")  # company email only
    token = url.split("token=")[1]
    r = client.post(f"{API}/auth/staff/setup", json={"token": token, "password": GOOD_PASSWORD}, headers={"X-Client": "mobile"})
    assert r.status_code == 200 and r.json()["data"]["user"]["roles"] == ["owner_admin"] and len(r.json()["data"]["user"]["navigation"]) == 10


# ───────────────────────── storefront publish is OTP-gated ─────────────────────────
def test_storefront_apply_otp_binding(client, admin):
    from conftest import staff_login
    from clients.email_client import MemoryEmailChannel

    base = f"{API}/admin/storefront/drafts/hero"
    hero = client.get(base, headers=admin).json()["data"]
    v = hero["version"]
    req = lambda h=admin: client.post(f"{base}/apply/request", headers=h)
    cid = req().json()["data"]["challenge"]["challengeId"]
    assert any(m.to == "owner@aeroparthub.co" and m.template == "otp" and m.params["purpose"] == "storefront_apply" for m in MemoryEmailChannel.sent)
    real = last_otp("owner@aeroparthub.co")
    wrong = "000000" if real != "000000" else "111111"
    r = client.post(f"{base}/apply", json={"expectedDraftVersion": v, "challengeId": cid, "code": wrong}, headers=admin)
    assert r.status_code == 400 and r.json()["error"]["code"] == "OTP_INVALID"
    # editing the draft after the code was requested invalidates that code: it authorises exactly what was reviewed
    edited = {**hero["content"], "cards": [{**hero["content"]["cards"][0], "headline": "Changed after OTP"}]}
    assert client.put(base, json={"content": edited}, headers=admin).status_code == 200
    r = client.post(f"{base}/apply", json={"expectedDraftVersion": v, "challengeId": cid, "code": real}, headers=admin)
    assert r.status_code == 409 and r.json()["error"]["code"] == "DRAFT_CHANGED"
    assert client.get(f"{API}/storefront/home").json()["data"]["hero"]["cards"][0]["headline"] != "Changed after OTP"  # nothing was published
    # a code issued to one staff member is useless for another
    cid2 = req().json()["data"]["challenge"]["challengeId"]
    code2 = last_otp("owner@aeroparthub.co")
    _, other = staff_login(client, "inventory@aeroparthub.co")
    stolen = client.post(f"{base}/apply", json={"expectedDraftVersion": v, "challengeId": cid2, "code": code2}, headers=other)
    assert stolen.status_code == 400 and stolen.json()["error"]["code"] == "OTP_INVALID"
    # the rightful owner, with a fresh code for the current content, can publish; the code is single-use
    ok = client.post(f"{base}/apply", json={"expectedDraftVersion": v, "challengeId": req().json()["data"]["challenge"]["challengeId"], "code": last_otp("owner@aeroparthub.co")}, headers=admin)
    assert ok.status_code == 200 and client.get(f"{API}/storefront/home").json()["data"]["hero"]["cards"][0]["headline"] == "Changed after OTP"
    assert client.post(f"{base}/apply", json={"expectedDraftVersion": v, "challengeId": cid2, "code": code2}, headers=admin).status_code in (400, 404)
    # inventory managers may publish their own request, support may not even ask
    _, support = staff_login(client, "support@aeroparthub.co")
    assert req(support).status_code == 403
