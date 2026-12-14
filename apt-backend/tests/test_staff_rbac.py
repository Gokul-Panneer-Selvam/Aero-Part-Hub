"""M03 — staff login, onboarding, roles, RBAC enforcement, lockout, audit (FR-026, FR-029, FR-081…086)."""
from datetime import timedelta
from uuid import uuid4

import pytest
from conftest import GOOD_PASSWORD, MOBILE, STAFF_PASSWORD, last_email, link_token, register_customer, staff_login
from sqlalchemy import text

API = "/api/v1"


def staff_email():
    return f"qa-{uuid4().hex[:8]}@aeroparthub.co"


def sql(db, q, **p):
    db.execute(text(q), p)
    db.commit()


def make_staff(client, H, roles, password=GOOD_PASSWORD, name="QA Person"):
    """Invite -> read the emailed link -> set password. Returns (id, email, auth headers)."""
    e = staff_email()
    r = client.post(f"{API}/admin/staff/invitations", json={"fullName": name, "email": e, "roles": roles}, headers=H)
    assert r.status_code == 201, r.text
    s = client.post(f"{API}/auth/staff/setup", json={"token": link_token(e, "staff_invite"), "password": password}, headers=MOBILE)
    assert s.status_code == 200, s.text
    return r.json()["data"]["id"], e, {"Authorization": f"Bearer {s.json()["data"]['token']}"}


def section_keys(client, email_):
    r, _ = staff_login(client, email_)
    assert r.status_code == 200, r.text
    return {n["key"] for n in r.json()["data"]["user"]["navigation"]}


# ───────────────────────── login (FR-026) ─────────────────────────
def test_staff_login_returns_roles_permissions_and_sections(client):
    r, h = staff_login(client, "owner@aeroparthub.co")
    u = r.json()["data"]["user"]
    assert r.json()["data"]["realm"] == "staff" and u["roles"] == ["owner_admin"] and "staff.manage" in u["permissions"]
    assert [n["key"] for n in u["navigation"]] == ["storefront", "dashboard", "catalogue", "inventory", "orders", "customers", "b2b", "marketing", "support", "staff"]
    # FR-086: each role sees only its own sections
    assert section_keys(client, "inventory@aeroparthub.co") == {"storefront", "inventory", "b2b"}
    assert section_keys(client, "orders@aeroparthub.co") == {"orders"}
    assert section_keys(client, "support@aeroparthub.co") == {"support"}
    # FR-085: multi-role members get the merged dashboard
    assert section_keys(client, "ops@aeroparthub.co") == {"storefront", "inventory", "b2b", "orders"}
    me = client.get(f"{API}/auth/session", headers=h).json()["data"]
    assert me["realm"] == "staff" and me["user"]["email"] == "owner@aeroparthub.co"


def test_staff_login_is_email_and_password_only_and_generic_on_failure(client):
    bad = client.post(f"{API}/auth/staff/login", json={"email": "owner@aeroparthub.co", "password": "Wrong!Pass1"})
    ghost = client.post(f"{API}/auth/staff/login", json={"email": staff_email(), "password": "Wrong!Pass1"})
    assert bad.status_code == ghost.status_code == 401 and bad.json()["error"] == ghost.json()["error"]
    assert client.post(f"{API}/auth/staff/login", json={"staffId": "S-1", "password": "x"}).status_code == 422  # no separate Staff ID, no role picker
    # customers cannot sign in through the staff door, nor staff through the customer door
    e = f"cust-{uuid4().hex[:6]}@example.com"
    register_customer(client, e)
    assert client.post(f"{API}/auth/staff/login", json={"email": e, "password": GOOD_PASSWORD}).status_code == 401
    assert client.post(f"{API}/auth/login", json={"email": "owner@aeroparthub.co", "password": STAFF_PASSWORD}).status_code == 401


def test_customer_cannot_use_admin_and_anonymous_gets_401(client):
    _, cust = register_customer(client, f"c-{uuid4().hex[:6]}@example.com")
    for path in ("/admin/products", "/admin/staff", "/admin/audit", "/admin/customers"):
        assert client.get(f"{API}{path}").status_code == 401
        r = client.get(f"{API}{path}", headers=cust)
        assert r.status_code == 403 and r.json()["error"]["code"] == "FORBIDDEN"  # FR-026: customer cannot access the admin panel
    _, staff = staff_login(client, "support@aeroparthub.co")
    assert client.get(f"{API}/me", headers=staff).status_code == 401  # a staff session is not a customer session


def test_staff_lockout_after_five_failures_and_audit_trail(client, admin, db):
    _, e, _ = make_staff(client, admin, ["support"])
    for _ in range(5):
        assert client.post(f"{API}/auth/staff/login", json={"email": e, "password": "Nope!Nope1"}).status_code == 401
    r = client.post(f"{API}/auth/staff/login", json={"email": e, "password": GOOD_PASSWORD})
    assert r.status_code == 429 and r.json()["error"]["code"] == "TOO_MANY_ATTEMPTS" and int(r.headers["Retry-After"]) > 14 * 60
    actions = [a for (a,) in db.execute(text("SELECT action FROM audit_events WHERE entity_ref = :e AND module = 'auth' ORDER BY at, id"), {"e": e})]
    assert actions.count("staff.login_failed") == 4 and actions[-1] == "staff.locked"
    sql(db, "UPDATE login_attempts SET locked_until = now() - interval '1 second'")
    ok = client.post(f"{API}/auth/staff/login", json={"email": e, "password": GOOD_PASSWORD}, headers=MOBILE)
    assert ok.status_code == 200
    row = db.execute(text("SELECT action, outcome, ip FROM audit_events WHERE entity_ref = :e ORDER BY at DESC, id DESC LIMIT 1"), {"e": e}).one()
    assert row.action == "staff.login_succeeded" and row.outcome == "success" and row.ip


def test_staff_session_idle_timeout_is_30_minutes(client, admin, db):
    _, e, h = make_staff(client, admin, ["support"])
    sid = client.get(f"{API}/auth/sessions", headers=h).json()["data"][0]["id"]
    ttl = db.execute(text("SELECT expires_at - created_at FROM sessions WHERE id = :i"), {"i": sid}).scalar_one()
    assert timedelta(minutes=29) < ttl <= timedelta(minutes=31)  # FR-025: 30 minutes for admin
    sql(db, "UPDATE sessions SET expires_at = now() - interval '1 second' WHERE id = :i", i=sid)
    assert client.get(f"{API}/auth/session", headers=h).status_code == 401


# ───────────────────────── RBAC enforcement (FR-026, 082–084, 086) ─────────────────────────
@pytest.mark.parametrize(
    "who,allowed,denied",
    [
        # Inventory Manager: inventory/alerts + catalogue read; no staff, customers, pricing/catalogue writes, marketing
        ("inventory@aeroparthub.co", [("get", "/admin/products")], [("get", "/admin/staff"), ("get", "/admin/customers"), ("get", "/admin/deals"), ("get", "/admin/audit"), ("post", "/admin/brands"), ("post", "/admin/products")]),
        # Order Manager: no catalogue, staff, customers, marketing
        ("orders@aeroparthub.co", [], [("get", "/admin/products"), ("get", "/admin/staff"), ("get", "/admin/customers"), ("get", "/admin/deals"), ("post", "/admin/products")]),
        # Support: nothing in catalogue/inventory/staff
        ("support@aeroparthub.co", [], [("get", "/admin/products"), ("get", "/admin/staff"), ("get", "/admin/customers"), ("get", "/admin/audit"), ("put", "/admin/storefront/popular-products")]),
        # Owner/Admin: everything
        ("owner@aeroparthub.co", [("get", "/admin/products"), ("get", "/admin/staff"), ("get", "/admin/customers"), ("get", "/admin/deals"), ("get", "/admin/audit")], []),
    ],
)
def test_server_side_authorization_per_role(client, who, allowed, denied):
    _, h = staff_login(client, who)
    for method, path in allowed:
        assert getattr(client, method)(f"{API}{path}", headers=h).status_code == 200, (who, path)
    for method, path in denied:
        r = getattr(client, method)(f"{API}{path}", headers=h, **({"json": {}} if method in ("post", "put") else {}))
        assert r.status_code == 403 and r.json()["error"]["code"] == "FORBIDDEN", (who, path, r.status_code)  # FR-086: direct URL access -> 403


def test_inventory_manager_can_manage_storefront_content_but_not_catalogue(client):
    _, h = staff_login(client, "inventory@aeroparthub.co")
    assert client.put(f"{API}/admin/storefront/popular-products", json={"orderedProductIds": []}, headers=h).status_code == 200  # storefront.draft.write
    assert client.get(f"{API}/admin/storefront/drafts/home_categories", headers=h).status_code == 200
    r = client.post(f"{API}/admin/storefront/drafts/home_categories/apply/request", headers=h)  # storefront.apply is also theirs
    assert r.status_code == 202 and last_email("inventory@aeroparthub.co", "otp").params["purpose"] == "storefront_apply"  # OTP goes to the acting staff member
    assert client.post(f"{API}/admin/products", json={}, headers=h).status_code == 403  # but catalogue writes are not


def test_multi_role_permissions_are_the_union(client, admin):
    _, e, h = make_staff(client, admin, ["order_manager"])
    assert client.get(f"{API}/admin/products", headers=h).status_code == 403
    assert client.get(f"{API}/auth/session", headers=h).json()["data"]["user"]["roles"] == ["order_manager"]
    _, ops = staff_login(client, "ops@aeroparthub.co")  # inventory_manager + order_manager
    assert client.get(f"{API}/admin/products", headers=ops).status_code == 200  # from inventory_manager
    assert client.get(f"{API}/admin/staff", headers=ops).status_code == 403  # in neither role


# ───────────────────────── onboarding (FR-081) ─────────────────────────
def test_invite_validation(client, admin):
    inv = lambda **b: client.post(f"{API}/admin/staff/invitations", json={"fullName": "New Person", "email": staff_email(), "roles": ["support"], **b}, headers=admin)
    assert inv(email="someone@gmail.com").json()["error"]["code"] == "INVALID_STAFF_EMAIL"  # company email only
    assert inv(email="x@aeroparthub.co.evil.com").json()["error"]["code"] == "INVALID_STAFF_EMAIL"
    assert inv(roles=[]).status_code == 422
    assert inv(roles=["janitor"]).json()["error"]["code"] == "INVALID_ROLES"
    both = inv(roles=["owner_admin", "support"])
    assert both.status_code == 422 and both.json()["error"]["details"][0]["code"] == "OWNER_STANDALONE"  # Owner/Admin is standalone
    assert inv(fullName="X").status_code == 422
    first = inv(email="dupe.user@aeroparthub.co")
    assert first.status_code == 201 and first.json()["data"]["state"] == "invited" and first.json()["data"]["setupLinkPending"] is True
    assert inv(email="DUPE.user@aeroparthub.co").json()["error"]["code"] == "EMAIL_TAKEN"
    assert inv(email="owner@aeroparthub.co").status_code == 409
    assert first.headers["ETag"] == '"1"'
    # only Owner/Admin can invite
    _, inv_mgr = staff_login(client, "inventory@aeroparthub.co")
    assert client.post(f"{API}/admin/staff/invitations", json={"fullName": "N P", "email": staff_email(), "roles": ["support"]}, headers=inv_mgr).status_code == 403


def test_invite_email_setup_link_72h_and_first_login(client, admin, db):
    e = staff_email()
    r = client.post(f"{API}/admin/staff/invitations", json={"fullName": "Nina Patel", "email": e.upper(), "roles": ["support", "order_manager"]}, headers=admin)
    assert r.status_code == 201 and r.json()["data"]["email"] == e  # registered lower-cased; no Staff ID anywhere
    assert "staffId" not in r.json()["data"]
    mail = last_email(e, "staff_invite")
    assert "Nina" in mail.text and "order_manager" in mail.text and "support" in mail.text and "72 hours" in mail.text and e in mail.text
    ttl = db.execute(text("SELECT expires_at - created_at FROM auth_tokens WHERE email = :e AND kind = 'staff_setup'"), {"e": e}).scalar_one()
    assert timedelta(hours=71, minutes=59) < ttl <= timedelta(hours=72, minutes=1)
    # cannot sign in before setting a password
    assert client.post(f"{API}/auth/staff/login", json={"email": e, "password": GOOD_PASSWORD}).status_code == 401
    tok = link_token(e, "staff_invite")
    assert client.post(f"{API}/auth/staff/setup", json={"token": tok, "password": "weak"}).status_code == 422
    ok = client.post(f"{API}/auth/staff/setup", json={"token": tok, "password": GOOD_PASSWORD}, headers=MOBILE)
    assert ok.status_code == 200 and ok.json()["data"]["user"]["roles"] == ["order_manager", "support"] and {n["key"] for n in ok.json()["data"]["user"]["navigation"]} == {"orders", "support"}
    assert client.post(f"{API}/auth/staff/setup", json={"token": tok, "password": GOOD_PASSWORD}).json()["error"]["code"] == "TOKEN_INVALID"  # single use
    assert client.post(f"{API}/auth/staff/login", json={"email": e, "password": GOOD_PASSWORD}).status_code == 200
    st = client.get(f"{API}/admin/staff/{r.json()["data"]['id']}", headers=admin).json()["data"]
    assert st["state"] == "active" and st["passwordSetAt"] and st["setupLinkPending"] is False and st["invitedBy"]


def test_resend_invitation_invalidates_old_link_and_expiry(client, admin, db):
    sid = client.post(f"{API}/admin/staff/invitations", json={"fullName": "Resend Me", "email": (e := staff_email()), "roles": ["support"]}, headers=admin).json()["data"]["id"]
    old = link_token(e, "staff_invite")
    assert client.post(f"{API}/admin/staff/{sid}/resend-invitation", headers=admin).status_code == 204
    new = link_token(e, "staff_invite")
    assert old != new
    assert client.post(f"{API}/auth/staff/setup", json={"token": old, "password": GOOD_PASSWORD}).json()["error"]["code"] == "TOKEN_INVALID"
    sql(db, "UPDATE auth_tokens SET expires_at = now() - interval '1 second' WHERE email = :e AND used_at IS NULL", e=e)
    assert client.post(f"{API}/auth/staff/setup", json={"token": new, "password": GOOD_PASSWORD}).status_code == 410  # expired after 72 h
    assert client.post(f"{API}/admin/staff/{sid}/resend-invitation", headers=admin).status_code == 204  # admin can resend again
    assert client.post(f"{API}/auth/staff/setup", json={"token": link_token(e, "staff_invite"), "password": GOOD_PASSWORD}, headers=MOBILE).status_code == 200
    assert client.post(f"{API}/admin/staff/{sid}/resend-invitation", headers=admin).json()["error"]["code"] == "NOT_INVITED"


# ───────────────────────── role changes (FR-085) ─────────────────────────
def test_role_changes_apply_on_next_request_and_are_independent(client, admin, db):
    sid, e, h = make_staff(client, admin, ["support"])
    assert client.get(f"{API}/admin/products", headers=h).status_code == 403
    v = client.get(f"{API}/admin/staff/{sid}", headers=admin).json()["data"]["version"]
    # a PATCH without If-Match is refused; with a stale one too
    assert client.patch(f"{API}/admin/staff/{sid}", json={"roles": ["support", "inventory_manager"]}, headers=admin).status_code == 428
    assert client.patch(f"{API}/admin/staff/{sid}", json={"roles": ["support", "inventory_manager"]}, headers={**admin, "If-Match": f'"{v + 5}"'}).status_code == 412
    r = client.patch(f"{API}/admin/staff/{sid}", json={"roles": ["support", "inventory_manager"]}, headers={**admin, "If-Match": f'"{v}"'})
    assert r.status_code == 200 and r.json()["data"]["roles"] == ["inventory_manager", "support"]
    assert client.get(f"{API}/admin/products", headers=h).status_code == 200  # the same live session gained the permission immediately
    assert {n["key"] for n in client.get(f"{API}/auth/session", headers=h).json()["data"]["user"]["navigation"]} == {"storefront", "inventory", "b2b", "support"}
    # removing one role leaves the other untouched
    r = client.patch(f"{API}/admin/staff/{sid}", json={"roles": ["support"]}, headers={**admin, "If-Match": r.headers["ETag"]})
    assert r.json()["data"]["roles"] == ["support"] and client.get(f"{API}/admin/products", headers=h).status_code == 403
    assert db.execute(text("SELECT count(*) FROM staff_roles WHERE staff_id = :s"), {"s": sid}).scalar_one() == 1
    ev = db.execute(text("SELECT before, after FROM audit_events WHERE action = 'staff.roles_changed' AND entity_id = :s ORDER BY at, id"), {"s": sid}).all()
    assert [(b["roles"], a["roles"]) for b, a in ev] == [(["support"], ["inventory_manager", "support"]), (["inventory_manager", "support"], ["support"])]
    # invalid combinations
    assert client.patch(f"{API}/admin/staff/{sid}", json={"roles": ["owner_admin", "support"]}, headers={**admin, "If-Match": r.headers["ETag"]}).status_code == 422
    assert client.patch(f"{API}/admin/staff/{sid}", json={"roles": []}, headers={**admin, "If-Match": r.headers["ETag"]}).status_code == 422


def test_cannot_remove_or_deactivate_the_last_owner_or_yourself(client, admin):
    owners = client.get(f"{API}/admin/staff", params={"role": "owner_admin", "state": "active"}, headers=admin).json()["data"]
    assert len(owners) == 1
    me = owners[0]
    r = client.patch(f"{API}/admin/staff/{me['id']}", json={"roles": ["support"]}, headers={**admin, "If-Match": f'"{me["version"]}"'})
    assert r.status_code == 409 and r.json()["error"]["code"] == "LAST_OWNER"  # the only Owner/Admin cannot be demoted
    assert client.post(f"{API}/admin/staff/{me['id']}/deactivate", headers=admin).json()["error"]["code"] == "CANNOT_DEACTIVATE_SELF"
    # with extra owners the rules relax: one owner can deactivate another, but never themselves
    a_id, _, ha = make_staff(client, admin, ["owner_admin"])
    b_id, _, hb = make_staff(client, admin, ["owner_admin"])
    assert client.post(f"{API}/admin/staff/{b_id}/deactivate", headers=ha).status_code == 200
    assert client.get(f"{API}/auth/session", headers=hb).status_code == 401  # B was signed out at once
    assert client.post(f"{API}/admin/staff/{a_id}/deactivate", headers=ha).json()["error"]["code"] == "CANNOT_DEACTIVATE_SELF"
    # an owner can step down once another active owner exists
    v = client.get(f"{API}/admin/staff/{a_id}", headers=admin).json()["data"]["version"]
    assert client.patch(f"{API}/admin/staff/{a_id}", json={"roles": ["support"]}, headers={**admin, "If-Match": f'"{v}"'}).status_code == 200


def test_deactivate_signs_out_immediately_and_reactivate(client, admin):
    sid, e, h = make_staff(client, admin, ["support"])
    assert client.get(f"{API}/auth/session", headers=h).status_code == 200
    d = client.post(f"{API}/admin/staff/{sid}/deactivate", headers=admin)
    assert d.status_code == 200 and d.json()["data"]["state"] == "deactivated"
    assert client.get(f"{API}/auth/session", headers=h).status_code == 401  # sessions revoked at once
    r = client.post(f"{API}/auth/staff/login", json={"email": e, "password": GOOD_PASSWORD})
    assert r.status_code == 403 and r.json()["error"]["code"] == "ACCOUNT_DEACTIVATED"
    assert client.post(f"{API}/auth/staff/login", json={"email": e, "password": "Wrong!Pass1"}).status_code == 401  # no hint without the right password
    assert client.post(f"{API}/admin/staff/{sid}/deactivate", headers=admin).json()["error"]["code"] == "INVALID_STATE"
    a = client.post(f"{API}/admin/staff/{sid}/activate", headers=admin)
    assert a.json()["data"]["state"] == "active"
    assert client.post(f"{API}/auth/staff/login", json={"email": e, "password": GOOD_PASSWORD}).status_code == 200
    # a never-activated invitee goes back to 'invited' (with a fresh link) rather than 'active'
    inv = client.post(f"{API}/admin/staff/invitations", json={"fullName": "Never Active", "email": staff_email(), "roles": ["support"]}, headers=admin).json()["data"]
    client.post(f"{API}/admin/staff/{inv['id']}/deactivate", headers=admin)
    assert client.post(f"{API}/admin/staff/{inv['id']}/activate", headers=admin).json()["data"]["state"] == "invited"


def test_admin_reset_password_and_self_service_forgot(client, admin):
    sid, e, h = make_staff(client, admin, ["support"])
    assert client.post(f"{API}/admin/staff/{sid}/reset-password", headers=admin).status_code == 204
    mail = last_email(e, "staff_password_reset")
    assert "/reset-password?token=" in mail.text and "1 hour" in mail.text
    assert client.post(f"{API}/auth/staff/reset", json={"token": link_token(e, "staff_password_reset"), "newPassword": "weak"}).status_code == 422
    assert client.post(f"{API}/auth/staff/reset", json={"token": link_token(e, "staff_password_reset"), "newPassword": "Reset!Pass12"}).status_code == 204
    assert client.get(f"{API}/auth/session", headers=h).status_code == 401  # old sessions revoked
    assert client.post(f"{API}/auth/staff/login", json={"email": e, "password": GOOD_PASSWORD}).status_code == 401
    assert staff_login(client, e, "Reset!Pass12")[0].status_code == 200
    # forgot-password: always 202, mail only for real active accounts
    from clients.email_client import MemoryEmailChannel

    ghost = staff_email()
    assert client.post(f"{API}/auth/staff/forgot", json={"email": ghost}).status_code == 202 and MemoryEmailChannel.to(ghost) == []
    assert client.post(f"{API}/auth/staff/forgot", json={"email": e}).status_code == 202
    assert "reset-password?token=" in last_email(e, "password_reset").text
    # reset only for active accounts; self-service change signs out other sessions
    inv = client.post(f"{API}/admin/staff/invitations", json={"fullName": "Not Yet", "email": staff_email(), "roles": ["support"]}, headers=admin).json()["data"]
    assert client.post(f"{API}/admin/staff/{inv['id']}/reset-password", headers=admin).json()["error"]["code"] == "NOT_ACTIVE"
    _, hh = staff_login(client, e, "Reset!Pass12")
    _, h2 = staff_login(client, e, "Reset!Pass12")
    assert client.post(f"{API}/auth/staff/password/change", json={"currentPassword": "bad", "newPassword": "Changed!Pass1"}, headers=hh).status_code == 400
    assert client.post(f"{API}/auth/staff/password/change", json={"currentPassword": "Reset!Pass12", "newPassword": "Changed!Pass1"}, headers=hh).status_code == 204
    assert client.get(f"{API}/auth/session", headers=hh).status_code == 200 and client.get(f"{API}/auth/session", headers=h2).status_code == 401


def test_staff_list_filters_and_unknown_ids(client, admin):
    all_staff = client.get(f"{API}/admin/staff", headers=admin).json()["data"]
    assert {"owner@aeroparthub.co", "inventory@aeroparthub.co", "orders@aeroparthub.co", "support@aeroparthub.co", "ops@aeroparthub.co"} <= {s["email"] for s in all_staff}
    assert all("passwordHash" not in s and "password_hash" not in s for s in all_staff)  # hashes never leave the server
    ops = next(s for s in all_staff if s["email"] == "ops@aeroparthub.co")
    assert ops["roles"] == ["inventory_manager", "order_manager"] and ops["state"] == "active"
    assert {s["email"] for s in client.get(f"{API}/admin/staff", params={"role": "support"}, headers=admin).json()["data"]} >= {"support@aeroparthub.co"}
    assert all(s["state"] == "active" for s in client.get(f"{API}/admin/staff", params={"state": "active"}, headers=admin).json()["data"])
    assert [s["email"] for s in client.get(f"{API}/admin/staff", params={"q": "kavya"}, headers=admin).json()["data"]] == ["owner@aeroparthub.co"]
    assert client.get(f"{API}/admin/staff/stf_nope", headers=admin).status_code == 404
    assert client.get(f"{API}/admin/staff", params={"state": "weird"}, headers=admin).status_code == 422


# ───────────────────────── activity log (FR-081 AC) ─────────────────────────
def test_staff_activity_log_records_every_change(client, admin):
    sid, e, _ = make_staff(client, admin, ["support"], name="Audit Subject")
    v = client.get(f"{API}/admin/staff/{sid}", headers=admin).json()["data"]["version"]
    client.patch(f"{API}/admin/staff/{sid}", json={"roles": ["order_manager"]}, headers={**admin, "If-Match": f'"{v}"'})
    client.post(f"{API}/admin/staff/{sid}/deactivate", headers=admin)
    client.post(f"{API}/admin/staff/{sid}/activate", headers=admin)
    ev = client.get(f"{API}/admin/audit", params={"entityId": sid, "limit": 50}, headers=admin).json()["data"]
    actions = [x["action"] for x in reversed(ev)]
    assert actions == ["staff.invited", "staff.activated", "staff.roles_changed", "staff.deactivated", "staff.activated"]
    inv = ev[-1]
    assert inv["actor"]["name"] == "Kavya Nair" and inv["roleAtTime"] == ["owner_admin"] and inv["entity"]["reference"] == e and inv["at"] and inv["requestId"]
    detail = client.get(f"{API}/admin/audit/{next(x for x in ev if x['action'] == 'staff.roles_changed')['id']}", headers=admin).json()["data"]
    assert detail["before"]["roles"] == ["support"] and detail["after"]["roles"] == ["order_manager"]
    assert client.get(f"{API}/admin/audit", params={"action": "staff.deactivated", "entityId": sid}, headers=admin).json()["data"][0]["entity"]["id"] == sid
    assert client.get(f"{API}/admin/audit", params={"q": e}, headers=admin).json()["data"]
    assert client.get(f"{API}/admin/audit", params={"from": "not-a-date"}, headers=admin).status_code == 400
    assert client.get(f"{API}/admin/audit/aud_nope", headers=admin).status_code == 404
    # secrets never appear in audit payloads
    blob = str(client.get(f"{API}/admin/audit", params={"limit": 100}, headers=admin).json()["data"])
    assert GOOD_PASSWORD not in blob and "argon2" not in blob


def test_state_machine_and_role_validation_units():
    from modules.staff.staff_service import assert_transition, validate_roles
    from utils.exceptions import AppException

    assert_transition("invited", "deactivated")
    assert_transition("active", "deactivated")
    assert_transition("deactivated", "active")
    for src, dst in (("invited", "active"), ("active", "invited"), ("active", "active"), ("deactivated", "deactivated")):
        with pytest.raises(AppException):
            assert_transition(src, dst)
    assert validate_roles(["support", "support", "order_manager"]) == ["order_manager", "support"]
    with pytest.raises(AppException):
        validate_roles(["owner_admin", "support"])


def test_otp_resend_endpoint_cannot_be_used_for_staff_challenges(client, admin):
    base = f"{API}/admin/storefront/drafts/hero"
    client.get(base, headers=admin)
    cid = client.post(f"{base}/apply/request", headers=admin).json()["data"]["challenge"]["challengeId"]
    assert client.post(f"{API}/auth/otp/resend", json={"challengeId": cid}).status_code == 400
