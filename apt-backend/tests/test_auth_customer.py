"""M03 — customer authentication: sign-up, OTP rules, login, lockout, passwordless, Google, reset, sessions (FR-018…025)."""
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from conftest import GOOD_PASSWORD, MOBILE, customer_login, last_email, last_otp, link_token, register_customer
from sqlalchemy import text

API = "/api/v1"


def email():
    return f"user-{uuid4().hex[:10]}@example.com"


def mk(client):
    """A fresh signed-up customer; returns (email, headers)."""
    e = email()
    return e, register_customer(client, e)[1]


def challenge(client, addr):
    r = client.post(f"{API}/auth/register", json={"email": addr})
    assert r.status_code == 201
    return r.json()["data"]["challenge"]


def verify(client, cid, code):
    return client.post(f"{API}/auth/otp/verify", json={"challengeId": cid, "code": code})


def sql(db, q, **p):
    db.execute(text(q), p)
    db.commit()


# ───────────────────────── FR-018 / 019 / 020 sign-up ─────────────────────────
def test_signup_is_email_only(client):
    assert client.post(f"{API}/auth/register", json={"phone": "+919876543210"}).status_code == 422
    assert client.post(f"{API}/auth/register", json={"email": "not-an-email"}).status_code == 422
    both = client.post(f"{API}/auth/register", json={"email": email(), "phone": "+919876543210"})
    assert both.status_code == 201 and "phone" not in str(both.json()["data"])  # a stray phone is ignored: email is the only identifier


def test_signup_full_flow_and_auto_login(client, db):
    addr = email().upper()  # emails are case-insensitive
    ch = challenge(client, addr)
    assert ch["maskedRecipient"].endswith("@EXAMPLE.COM".lower()) and "expiresAt" in ch and "resendAvailableAt" in ch
    mail = last_email(addr.lower(), "otp")
    code = mail.params["code"]
    assert len(code) == 6 and code.isdigit() and code in mail.subject  # FR-019: 6 digits
    v = verify(client, ch["challengeId"], code)
    assert v.status_code == 200 and v.json()["data"]["email"] == addr.lower()
    # the OTP is single-use
    assert verify(client, ch["challengeId"], code).status_code == 400
    # FR-020: name required, password strength
    tok = v.json()["data"]["registrationToken"]
    complete = lambda **b: client.post(f"{API}/auth/register/complete", json={"registrationToken": tok, "fullName": "Arjun Mehta", "password": GOOD_PASSWORD, **b}, headers=MOBILE)
    assert complete(fullName="A").status_code == 422
    for bad, codes in {"short1!": {"MIN_LENGTH", "UPPERCASE"}, "alllowercase1!": {"UPPERCASE"}, "NoDigitsHere!": {"DIGIT"}, "NoSpecial123": {"SPECIAL"}}.items():
        r = complete(password=bad)
        assert r.status_code == 422 and r.json()["error"]["code"] == "WEAK_PASSWORD" and codes <= {d["code"] for d in r.json()["error"]["details"]}
    ok = complete()
    assert ok.status_code == 201
    body = ok.json()["data"]
    assert body["realm"] == "customer" and body["token"] and body["user"]["email"] == addr.lower() and body["user"]["emailVerified"] is True
    assert body["user"]["fullName"] == "Arjun Mehta" and body["user"]["accountType"] == "b2c"
    # auto-logged in: the returned token works
    assert client.get(f"{API}/me", headers={"Authorization": f"Bearer {body['token']}"}).json()["data"]["email"] == addr.lower()
    # registration token is single use; the email is now taken (clear error, FR-018)
    assert complete().json()["error"]["code"] == "TOKEN_INVALID"
    dup = client.post(f"{API}/auth/register", json={"email": addr.lower()})
    assert dup.status_code == 409 and dup.json()["error"]["code"] == "EMAIL_TAKEN"
    assert client.post(f"{API}/auth/register", json={"email": addr}).status_code == 409  # case-insensitive
    # password stored hashed, never in clear
    h = db.execute(text("SELECT password_hash FROM customers WHERE email = :e"), {"e": addr.lower()}).scalar_one()
    assert h.startswith("$argon2id$") and GOOD_PASSWORD not in h
    # the OTP was stored hashed and its queued email redacted after delivery
    assert db.execute(text("SELECT count(*) FROM otp_challenges WHERE code_hash = :c"), {"c": code}).scalar_one() == 0
    assert db.execute(text("SELECT params FROM notifications WHERE recipient = :e AND template = 'otp' LIMIT 1"), {"e": addr.lower()}).scalar_one() == {"redacted": True}


def test_otp_wrong_attempts_cooldown_and_expiry(client, db):
    addr = email()
    ch = challenge(client, addr)
    real = last_otp(addr)
    wrong = "000000" if real != "000000" else "111111"
    r1 = verify(client, ch["challengeId"], wrong).json()["error"]
    assert r1["code"] == "OTP_INVALID" and r1["details"][0] == {"field": "code", "code": "attemptsRemaining", "message": "2"}
    assert verify(client, ch["challengeId"], wrong).json()["error"]["details"][0]["message"] == "1"
    r3 = verify(client, ch["challengeId"], wrong).json()["error"]  # 3rd wrong attempt -> 60 s cooldown
    assert r3["details"][0]["message"] == "0" and r3["details"][1]["code"] == "cooldownSeconds"
    blocked = verify(client, ch["challengeId"], real)  # even the right code is refused during the cooldown
    assert blocked.status_code == 429 and blocked.json()["error"]["code"] == "OTP_COOLDOWN" and 1 <= int(blocked.headers["Retry-After"]) <= 60
    sql(db, "UPDATE otp_challenges SET cooldown_until = now() - interval '1 second' WHERE id = :i", i=ch["challengeId"])
    assert verify(client, ch["challengeId"], real).status_code == 200  # works after the cooldown

    # expiry after 5 minutes
    addr2 = email()
    ch2 = challenge(client, addr2)
    code2 = last_otp(addr2)
    exp = db.execute(text("SELECT expires_at - created_at FROM otp_challenges WHERE id = :i"), {"i": ch2["challengeId"]}).scalar_one()
    assert timedelta(minutes=4, seconds=55) < exp <= timedelta(minutes=5, seconds=5)
    sql(db, "UPDATE otp_challenges SET expires_at = now() - interval '1 second' WHERE id = :i", i=ch2["challengeId"])
    assert verify(client, ch2["challengeId"], code2).status_code == 410

    # too many total failures kills the challenge
    ch3 = challenge(client, email())
    sql(db, "UPDATE otp_challenges SET total_failures = 9 WHERE id = :i", i=ch3["challengeId"])
    assert verify(client, ch3["challengeId"], "123456").json()["error"]["code"] == "OTP_LOCKED"
    assert verify(client, "otc_missing", "123456").status_code == 400
    assert client.post(f"{API}/auth/otp/verify", json={"challengeId": ch3["challengeId"], "code": "12ab56"}).status_code == 422


def test_otp_resend_rules(client, db):
    addr = email()
    ch = challenge(client, addr)
    old = last_otp(addr)
    r = client.post(f"{API}/auth/otp/resend", json={"challengeId": ch["challengeId"]})
    assert r.status_code == 429 and r.json()["error"]["code"] == "OTP_RESEND_TOO_SOON" and int(r.headers["Retry-After"]) <= 30  # not before 30 s
    sql(db, "UPDATE otp_challenges SET resend_available_at = now() - interval '1 second' WHERE id = :i", i=ch["challengeId"])
    r = client.post(f"{API}/auth/otp/resend", json={"challengeId": ch["challengeId"]})
    assert r.status_code == 200
    new = last_otp(addr)
    if new != old:  # (1-in-a-million collision guard)
        assert verify(client, ch["challengeId"], old).status_code == 400  # the old code stops working
    assert verify(client, ch["challengeId"], new).status_code == 200
    assert client.post(f"{API}/auth/otp/resend", json={"challengeId": ch["challengeId"]}).status_code == 400  # consumed
    # per-address cap on challenges per hour
    addr2 = email()
    for _ in range(6):
        assert client.post(f"{API}/auth/register", json={"email": addr2}).status_code == 201
    r = client.post(f"{API}/auth/register", json={"email": addr2})
    assert r.status_code == 429 and r.json()["error"]["code"] == "OTP_RATE_LIMITED"


# ───────────────────────── FR-021 login ─────────────────────────
def test_login_generic_error_and_no_enumeration(client):
    e, _ = mk(client)
    bad_pw = client.post(f"{API}/auth/login", json={"email": e, "password": "Wrong!Pass1"})
    unknown = client.post(f"{API}/auth/login", json={"email": email(), "password": "Wrong!Pass1"})
    assert bad_pw.status_code == unknown.status_code == 401
    assert bad_pw.json()["error"]["code"] == unknown.json()["error"]["code"] == "INVALID_CREDENTIALS"
    assert bad_pw.json()["error"]["message"] == unknown.json()["error"]["message"] == "Invalid email or password."
    ok, headers = customer_login(client, e.upper())  # case-insensitive email
    assert ok.status_code == 200 and ok.json()["data"]["user"]["email"] == e
    assert client.get(f"{API}/me", headers=headers).status_code == 200


def test_login_lockout_after_five_failures_for_fifteen_minutes(client, db):
    e, _ = mk(client)
    for _ in range(4):
        assert client.post(f"{API}/auth/login", json={"email": e, "password": "Nope!Nope1"}).status_code == 401
    assert client.post(f"{API}/auth/login", json={"email": e, "password": "Nope!Nope1"}).status_code == 401  # 5th failure locks
    locked = client.post(f"{API}/auth/login", json={"email": e, "password": GOOD_PASSWORD})  # even the correct password is refused
    assert locked.status_code == 429 and locked.json()["error"]["code"] == "TOO_MANY_ATTEMPTS"
    assert 14 * 60 <= int(locked.headers["Retry-After"]) <= 15 * 60
    # an unknown address locks identically, so the lock reveals nothing about which accounts exist
    ghost = email()
    for _ in range(5):
        client.post(f"{API}/auth/login", json={"email": ghost, "password": "Nope!Nope1"})
    assert client.post(f"{API}/auth/login", json={"email": ghost, "password": "Nope!Nope1"}).status_code == 429
    # lock expires -> correct password works and the counter resets
    sql(db, "UPDATE login_attempts SET locked_until = now() - interval '1 second'")
    assert customer_login(client, e)[0].status_code == 200
    for _ in range(4):
        client.post(f"{API}/auth/login", json={"email": e, "password": "Nope!Nope1"})
    assert customer_login(client, e)[0].status_code == 200  # 4 failures then success: not locked
    for _ in range(4):
        client.post(f"{API}/auth/login", json={"email": e, "password": "Nope!Nope1"})
    assert customer_login(client, e)[0].status_code == 200  # success reset the counter again


# ───────────────────────── FR-022 passwordless ─────────────────────────
def test_login_with_email_otp(client):
    e, _ = mk(client)
    r = client.post(f"{API}/auth/login/otp", json={"email": e})
    assert r.status_code == 202
    cid = r.json()["data"]["challenge"]["challengeId"]
    assert verify(client, cid, "000000").status_code == 400
    ok = client.post(f"{API}/auth/otp/verify", json={"challengeId": cid, "code": last_otp(e)}, headers=MOBILE)
    assert ok.status_code == 200 and ok.json()["data"]["realm"] == "customer" and ok.json()["data"]["token"]
    # unknown address: identical response shape, nothing sent, nothing verifiable
    ghost = email()
    g = client.post(f"{API}/auth/login/otp", json={"email": ghost})
    assert g.status_code == 202 and set(g.json()["data"]["challenge"]) == set(r.json()["data"]["challenge"])
    from clients.email_client import MemoryEmailChannel

    assert MemoryEmailChannel.to(ghost) == []
    assert verify(client, g.json()["data"]["challenge"]["challengeId"], "123456").status_code == 400


# ───────────────────────── FR-023 password reset ─────────────────────────
def test_forgot_and_reset_password(client, db):
    e, headers = mk(client)
    from clients.email_client import MemoryEmailChannel

    ghost = email()
    assert client.post(f"{API}/auth/password/forgot", json={"email": ghost}).status_code == 202  # always 202
    assert MemoryEmailChannel.to(ghost) == []
    assert client.post(f"{API}/auth/password/forgot", json={"email": e}).status_code == 202
    tok = link_token(e, "password_reset")
    ttl = db.execute(text("SELECT expires_at - created_at FROM auth_tokens WHERE kind = 'password_reset' AND email = :e ORDER BY created_at DESC LIMIT 1"), {"e": e}).scalar_one()
    assert timedelta(minutes=59) < ttl <= timedelta(minutes=61)  # link valid for 1 hour
    assert client.post(f"{API}/auth/password/reset", json={"token": tok, "newPassword": "weak"}).status_code == 422
    new_pw = "Brand!New9pass"
    assert client.post(f"{API}/auth/password/reset", json={"token": tok, "newPassword": new_pw}).status_code == 204
    assert client.get(f"{API}/me", headers=headers).status_code == 401  # all sessions revoked
    assert customer_login(client, e)[0].status_code == 401
    assert customer_login(client, e, new_pw)[0].status_code == 200
    assert client.post(f"{API}/auth/password/reset", json={"token": tok, "newPassword": new_pw}).json()["error"]["code"] == "TOKEN_INVALID"  # single use
    assert last_email(e, "security_notice").subject == "Your AeroPartHub password was changed"
    # a newer request invalidates the previous link; expiry
    client.post(f"{API}/auth/password/forgot", json={"email": e})
    t1 = link_token(e, "password_reset")
    client.post(f"{API}/auth/password/forgot", json={"email": e})
    t2 = link_token(e, "password_reset")
    assert t1 != t2 and client.post(f"{API}/auth/password/reset", json={"token": t1, "newPassword": new_pw}).status_code == 400
    sql(db, "UPDATE auth_tokens SET expires_at = now() - interval '1 second' WHERE kind = 'password_reset' AND used_at IS NULL")
    assert client.post(f"{API}/auth/password/reset", json={"token": t2, "newPassword": new_pw}).status_code == 410
    assert client.post(f"{API}/auth/password/reset", json={"token": "garbage", "newPassword": new_pw}).status_code == 400


def test_reset_clears_lockout(client):
    e, _ = mk(client)
    for _ in range(5):
        client.post(f"{API}/auth/login", json={"email": e, "password": "Nope!Nope1"})
    assert client.post(f"{API}/auth/login", json={"email": e, "password": GOOD_PASSWORD}).status_code == 429
    client.post(f"{API}/auth/password/forgot", json={"email": e})
    client.post(f"{API}/auth/password/reset", json={"token": link_token(e, "password_reset"), "newPassword": "Fresh!Start1"})
    assert customer_login(client, e, "Fresh!Start1")[0].status_code == 200


def test_change_password_signs_out_other_devices(client):
    e, h1 = mk(client)
    _, h2 = customer_login(client, e)
    assert client.post(f"{API}/auth/password/change", json={"currentPassword": "Wrong!Pass1", "newPassword": "Newer!Pass12"}, headers=h1).status_code == 400
    assert client.post(f"{API}/auth/password/change", json={"currentPassword": GOOD_PASSWORD, "newPassword": "weak"}, headers=h1).status_code == 422
    assert client.post(f"{API}/auth/password/change", json={"currentPassword": GOOD_PASSWORD, "newPassword": "Newer!Pass12"}, headers=h1).status_code == 204
    assert client.get(f"{API}/me", headers=h1).status_code == 200  # this device stays signed in
    assert client.get(f"{API}/me", headers=h2).status_code == 401  # the other one is signed out
    assert client.post(f"{API}/auth/password/change", json={"newPassword": "Newer!Pass12"}).status_code == 401


# ───────────────────────── FR-024 Google ─────────────────────────
def test_google_signup_login_and_account_linking(client):
    g = lambda sub, mail, name="Gina Google", extra="": client.post(f"{API}/auth/google", json={"credential": f"mock|{sub}|{mail}|{name}{extra}"}, headers=MOBILE)
    # first use creates + links an account (no password)
    new_mail = email()
    sub = uuid4().hex
    r = g(sub, new_mail)
    assert r.status_code == 200 and r.json()["data"]["user"]["email"] == new_mail and r.json()["data"]["user"]["hasPassword"] is False and r.json()["data"]["user"]["emailVerified"] is True
    assert g(sub, new_mail).json()["data"]["user"]["id"] == r.json()["data"]["user"]["id"]  # subsequent sign-in
    # Google-only users can still add a password through "forgot password"
    client.post(f"{API}/auth/password/forgot", json={"email": new_mail})
    client.post(f"{API}/auth/password/reset", json={"token": link_token(new_mail, "password_reset"), "newPassword": "Added!Pass12"})
    assert customer_login(client, new_mail, "Added!Pass12")[0].status_code == 200
    # an existing account with the same email must confirm the link (OTP to its inbox)
    e, _ = mk(client)
    sub2 = uuid4().hex
    pending = g(sub2, e)
    assert pending.status_code == 202 and pending.json()["data"]["requiresLinkConfirmation"] is True and "token" not in pending.json()["data"]
    done = client.post(f"{API}/auth/otp/verify", json={"challengeId": pending.json()["data"]["challenge"]["challengeId"], "code": last_otp(e)}, headers=MOBILE)
    assert done.status_code == 200 and done.json()["data"]["user"]["email"] == e
    assert g(sub2, e).status_code == 200  # linked: now signs straight in
    # rejected credentials
    assert g(uuid4().hex, email(), extra="|unverified").status_code == 401
    assert client.post(f"{API}/auth/google", json={"credential": "garbage"}).status_code == 401


# ───────────────────────── FR-025 sessions ─────────────────────────
def test_session_lifecycle_list_revoke_logout(client, db):
    e, h1 = mk(client)
    _, h2 = customer_login(client, e)
    s = client.get(f"{API}/auth/sessions", headers=h1).json()["data"]
    assert len(s) == 2 and sum(x["current"] for x in s) == 1 and all(x["client"] == "mobile" for x in s)
    other = next(x for x in s if not x["current"])
    assert client.delete(f"{API}/auth/sessions/{other['id']}", headers=h1).status_code == 204
    assert client.get(f"{API}/me", headers=h2).status_code == 401
    assert client.delete(f"{API}/auth/sessions/{other['id']}", headers=h1).status_code == 404
    # cannot revoke somebody else's session
    _, other_user = mk(client)
    mine = client.get(f"{API}/auth/sessions", headers=h1).json()["data"][0]["id"]
    assert client.delete(f"{API}/auth/sessions/{mine}", headers=other_user).status_code == 404
    # logout invalidates the token server-side
    assert client.post(f"{API}/auth/logout", headers=h1).status_code == 204
    assert client.get(f"{API}/me", headers=h1).status_code == 401
    # logout-all
    _, a = customer_login(client, e)
    _, b = customer_login(client, e)
    assert client.post(f"{API}/auth/logout-all", headers=a).status_code == 204
    assert client.get(f"{API}/me", headers=b).status_code == 401
    assert client.post(f"{API}/auth/logout").status_code == 204  # idempotent without a session
    # tokens are stored only as hashes
    tok = a["Authorization"].split()[1]
    assert db.execute(text("SELECT count(*) FROM sessions WHERE token_hash = :t"), {"t": tok}).scalar_one() == 0


def test_idle_and_absolute_expiry_and_sliding_window(client, db):
    e, _ = mk(client)
    lg, h = customer_login(client, e)
    sid = client.get(f"{API}/auth/sessions", headers=h).json()["data"][0]["id"]
    # sliding: the idle window is extended when the refresh token is used
    sql(db, "UPDATE sessions SET last_seen_at = now() - interval '5 minutes', expires_at = now() + interval '1 minute' WHERE id = :i", i=sid)
    assert client.post(f"{API}/auth/refresh", json={"refreshToken": lg.json()["data"]["refreshToken"]}, headers=MOBILE).status_code == 200
    db.expire_all()
    assert db.execute(text("SELECT expires_at - now() FROM sessions WHERE id = :i"), {"i": sid}).scalar_one() > timedelta(days=20)  # mobile idle window = 30 days
    sql(db, "UPDATE sessions SET expires_at = now() - interval '1 second' WHERE id = :i", i=sid)
    assert client.get(f"{API}/me", headers=h).status_code == 401  # idle timeout
    _, h2 = customer_login(client, e)
    sid2 = client.get(f"{API}/auth/sessions", headers=h2).json()["data"][0]["id"]
    sql(db, "UPDATE sessions SET absolute_expires_at = now() - interval '1 second' WHERE id = :i", i=sid2)
    assert client.get(f"{API}/me", headers=h2).status_code == 401  # absolute lifetime


def test_web_access_token_in_header_refresh_in_cookie(web):
    e = email()
    r = web.post(f"{API}/auth/register", json={"email": e})
    v = web.post(f"{API}/auth/otp/verify", json={"challengeId": r.json()["data"]["challenge"]["challengeId"], "code": last_otp(e)})
    c = web.post(f"{API}/auth/register/complete", json={"registrationToken": v.json()["data"]["registrationToken"], "fullName": "Web User", "password": GOOD_PASSWORD})
    cookie = c.headers["set-cookie"].lower()
    # the refresh token rides in an HttpOnly, SameSite=Strict cookie that only the auth endpoints receive; the access token is in the body
    assert "zp_refresh=" in cookie and "httponly" in cookie and "samesite=strict" in cookie and "path=/api/v1/auth" in cookie and "max-age" not in cookie
    access = c.json()["data"]["accessToken"]
    auth = {"Authorization": f"Bearer {access}"}
    addr = {"recipient": "Web User", "phone": "9876543210", "line1": "12 MG Road", "city": "Bengaluru", "state": "Karnataka", "postalCode": "560001"}
    # no cookie credential is accepted on API calls: only the bearer header, so there is nothing to forge cross-site
    assert web.get(f"{API}/me").status_code == 401
    assert web.get(f"{API}/me", headers=auth).status_code == 200
    assert web.post(f"{API}/me/addresses", json=addr, headers=auth).status_code == 201
    # refresh with the cookie alone (no body) returns a new pair and rotates the cookie
    rf = web.post(f"{API}/auth/refresh")
    assert rf.status_code == 200 and rf.json()["data"]["accessToken"] and "zp_refresh=" in rf.headers["set-cookie"].lower()
    assert web.get(f"{API}/auth/session", headers={"Authorization": f"Bearer {rf.json()["data"]['accessToken']}"}).json()["data"]["user"]["email"] == e
    out = web.post(f"{API}/auth/logout", headers={"Authorization": f"Bearer {rf.json()["data"]['accessToken']}"})
    assert out.status_code == 204
    assert web.get(f"{API}/me", headers={"Authorization": f"Bearer {rf.json()["data"]['accessToken']}"}).status_code == 401


def test_remember_me_lengthens_the_session(web, client):
    e, _ = mk(client)
    r1 = web.post(f"{API}/auth/login", json={"email": e, "password": GOOD_PASSWORD, "remember": True})
    assert "max-age=604800" in r1.headers["set-cookie"].lower()  # 7 days (FR-025): the refresh cookie
    exp1 = datetime.fromisoformat(r1.json()["data"]["expiresAt"].replace("Z", "+00:00"))
    assert timedelta(days=6, hours=23) < exp1 - datetime.now(timezone.utc) <= timedelta(days=7, minutes=1)
    r2 = web.post(f"{API}/auth/login", json={"email": e, "password": GOOD_PASSWORD, "remember": False})
    assert "max-age" not in r2.headers["set-cookie"].lower()
    exp2 = datetime.fromisoformat(r2.json()["data"]["expiresAt"].replace("Z", "+00:00"))
    assert exp2 - datetime.now(timezone.utc) <= timedelta(days=1, minutes=1)


def test_endpoints_need_authentication(client):
    for method, path in (("get", "/me"), ("get", "/me/addresses"), ("get", "/me/wishlist"), ("get", "/auth/sessions"), ("get", "/auth/session")):
        assert getattr(client, method)(f"{API}{path}").status_code == 401
    assert client.get(f"{API}/me", headers={"Authorization": "Bearer nope"}).status_code == 401


def test_rate_limit_on_auth_endpoints(client):
    from config import AppConfig
    from utils.ratelimit_util import reset_rate_limits

    cfg = AppConfig.get()
    cfg.rate_limit_enabled = True
    reset_rate_limits()
    try:
        codes = [client.post(f"{API}/auth/login", json={"email": email(), "password": "x"}).status_code for _ in range(32)]
        assert codes[:30] == [401] * 30 and codes[30] == 429
        r = client.post(f"{API}/auth/login", json={"email": email(), "password": "x"})
        assert r.json()["error"]["code"] == "RATE_LIMITED" and int(r.headers["Retry-After"]) >= 1
    finally:
        cfg.rate_limit_enabled = False
        reset_rate_limits()
