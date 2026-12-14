"""M08 — support tickets and the chat-log audit export (FR-055, FR-056, FR-084)."""
import csv
import io
from datetime import date, timedelta

from conftest import staff_login
from helpers import API, uid, download
from sqlalchemy import text
from test_assistant import MOBILE, say, signed_in, start_chat
from test_orders import customer, mails, new_order, packed_order, ship


def raise_ticket(client, h, number, message="My parcel looks late, please check", category="shipping"):
    r = client.post(f"{API}/me/orders/{number}/support-ticket", json={"category": category, "message": message}, headers=h)
    assert r.status_code == 201, r.text
    return r.json()["data"]


def staff_row(db, email):
    from sqlalchemy import select

    from schemas.auth_schema import StaffMember

    return db.execute(select(StaffMember.id).where(StaffMember.email == email)).scalar_one()


def support(client):
    return staff_login(client, "support@aeroparthub.co")[1]


def owner(client):
    return staff_login(client, "owner@aeroparthub.co")[1]


# ───────────────────────── customer side ─────────────────────────
def test_a_customer_raises_a_ticket_from_an_order(client, admin):
    from config import AppConfig

    email, h, order, _ = new_order(client, admin)
    t = raise_ticket(client, h, order["orderNumber"])
    assert t["reference"].startswith("TKT-") and t["status"] == "new" and t["orderNumber"] == order["orderNumber"] and t["contactPhone"] == AppConfig.get().support_phone and t["source"] == "order"
    assert t["reference"] in mails(email, "ticket_ack")[-1].subject
    assert [x["reference"] for x in client.get(f"{API}/me/tickets", headers=h).json()["data"]] == [t["reference"]]
    assert client.get(f"{API}/me/tickets/{t['reference']}", headers=h).json()["data"]["subject"].startswith(f"Order {order['orderNumber']}")


def test_ticket_rules_and_ownership(client, admin):
    _, h, order, _ = new_order(client, admin)
    number = order["orderNumber"]
    assert client.post(f"{API}/me/orders/{number}/support-ticket", json={"message": "hey"}, headers=h).status_code == 422
    assert client.post(f"{API}/me/orders/{number}/support-ticket", json={"message": "long enough message", "category": "bogus"}, headers=h).status_code == 422
    assert client.post(f"{API}/me/orders/{number}/support-ticket", json={"message": "long enough message"}).status_code == 401
    _, other, _ = customer(client)
    assert client.post(f"{API}/me/orders/{number}/support-ticket", json={"message": "long enough message"}, headers=other).status_code == 404  # not their order
    t = raise_ticket(client, h, number)
    assert client.get(f"{API}/me/tickets/{t['reference']}", headers=other).status_code == 404
    assert client.get(f"{API}/me/tickets", headers=other).json()["data"] == []
    assert client.get(f"{API}/me/tickets").status_code == 401


# ───────────────────────── staff queue and detail ─────────────────────────
def test_support_reads_a_ticket_with_minimal_order_context_and_no_way_to_edit_it(client, admin):
    email, h, number, _ = packed_order(client, admin)
    ship(client, admin, number, awb="SUP-1001")
    t = raise_ticket(client, h, number)
    d = client.get(f"{API}/admin/tickets/{t['reference']}", headers=support(client)).json()["data"]
    assert d["customer"]["email"] == email and d["customer"]["fullName"] and "accountType" in d["customer"]
    o = d["order"]
    assert o["orderNumber"] == number and o["status"] == "shipped" and o["items"][0]["quantity"] == 1 and o["shipment"]["awb"] == "SUP-1001" and o["totalPaise"] > 0
    flat = str(d)
    for private in ("shippingAddress", "billingAddress", "line1", "postalCode", "gstin", "providerPaymentId", "providerOrderId", "paymentId", "method"):
        assert private not in flat, private
    assert d["transcript"] == [] and d["notes"] == [] and d["resolution"] is None


def test_queue_filters(client, admin):
    _, h1, o1, _ = new_order(client, admin)
    _, h2, o2, _ = new_order(client, admin)
    a = raise_ticket(client, h1, o1["orderNumber"], "Payment shows twice on my statement", "payment")
    b = raise_ticket(client, h2, o2["orderNumber"], "Where is the courier today?", "shipping")
    s = support(client)
    refs = lambda **params: [x["reference"] for x in client.get(f"{API}/admin/tickets", params=params, headers=s).json()["data"]]
    assert refs(category="payment", q=a["reference"]) == [a["reference"]] and refs(q="courier today") == [b["reference"]]
    assert {a["reference"], b["reference"]} <= set(refs(status="new")) and refs(q=a["reference"], status="resolved") == []
    assert refs(start=(date.today() + timedelta(days=2)).isoformat()) == []
    assert refs(q="nobody-has-this-email") == [] and refs(assignedTo="me", q=a["reference"]) == []
    first = client.get(f"{API}/admin/tickets", params={"limit": 1}, headers=s).json()
    assert len(first["data"]) == 1 and first["meta"]["pagination"]["hasMore"] is True
    assert client.get(f"{API}/admin/tickets", params={"status": "open"}, headers=s).status_code == 422


def test_assistant_ticket_shows_the_chat_through_the_ticket_only(client, admin):
    email, me = signed_in(client, "Chat Person")
    _, _, order, _ = new_order(client, admin)
    cid, _, _ = start_chat(client, me)
    say(client, cid, me, "a 4S battery please")
    ref = say(client, cid, me, "I want to speak to a human")["handoff"]["ticketReference"]
    d = client.get(f"{API}/admin/tickets/{ref}", headers=support(client)).json()["data"]
    assert [(m["role"], m["kind"]) for m in d["transcript"]] == [("assistant", "text"), ("user", "text"), ("assistant", "recommend"), ("user", "text"), ("assistant", "handoff")]
    assert d["order"] is None and d["source"] == "assistant"
    paths = client.get("/api/v1/openapi.json").json()["data"]["paths"]
    assert [p for p in paths if "chat" in p and p.startswith("/api/v1/admin")] == ["/api/v1/admin/chat-logs/export"]  # no browsing or searching of chats
    assert not [p for p in paths if p.startswith("/api/v1/admin/tickets") and "transcript" in p or ("message" in p and "admin" in p)]


def test_notes_and_assignment(client, admin, db):
    _, h, order, _ = new_order(client, admin)
    ref = raise_ticket(client, h, order["orderNumber"])["reference"]
    s = support(client)
    d = client.post(f"{API}/admin/tickets/{ref}/notes", json={"text": "INTERNAL: customer sounded upset"}, headers=s)
    assert d.status_code == 201 and d.json()["data"]["notes"][0]["body"].startswith("INTERNAL") and d.json()["data"]["notes"][0]["author"] == "Rohan Iyer"
    assert "INTERNAL" not in client.get(f"{API}/me/tickets/{ref}", headers=h).text
    staff_id = staff_row(db, "support@aeroparthub.co")
    a = client.post(f"{API}/admin/tickets/{ref}/assign", json={"staffId": staff_id}, headers=s)
    assert a.status_code == 200 and a.json()["data"]["assignedTo"]["name"] == "Rohan Iyer"
    assert [x["reference"] for x in client.get(f"{API}/admin/tickets", params={"assignedTo": "me"}, headers=s).json()["data"]] == [ref]
    inv_id = staff_row(db, "inventory@aeroparthub.co")
    bad = client.post(f"{API}/admin/tickets/{ref}/assign", json={"staffId": inv_id}, headers=s)
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "INVALID_ASSIGNEE"
    assert client.post(f"{API}/admin/tickets/{ref}/assign", json={"staffId": "stf_nope"}, headers=s).status_code == 422
    assert client.post(f"{API}/admin/tickets/{ref}/assign", json={"staffId": None}, headers=s).json()["data"]["assignedTo"] is None
    assert client.post(f"{API}/admin/tickets/{ref}/notes", json={"text": ""}, headers=s).status_code == 422
    assert client.get(f"{API}/admin/tickets/TKT-0", headers=s).status_code == 404


def test_resolving_needs_a_note_records_who_and_tells_the_customer_once(client, admin, db):
    email, h, order, _ = new_order(client, admin)
    ref = raise_ticket(client, h, order["orderNumber"])["reference"]
    s = support(client)
    r = client.post(f"{API}/admin/tickets/{ref}/resolve", json={"resolutionNote": " "}, headers=s)
    assert r.status_code == 422 and r.json()["error"]["code"] == "NOTE_REQUIRED"
    assert client.post(f"{API}/admin/tickets/{ref}/resolve", json={}, headers=s).status_code == 422
    r = client.post(f"{API}/admin/tickets/{ref}/resolve", json={"resolutionNote": "Checked with the courier; parcel is on its way."}, headers=s)
    assert r.status_code == 200 and r.json()["data"]["status"] == "resolved"
    res = r.json()["data"]["resolution"]
    assert res["resolvedBy"]["name"] == "Rohan Iyer" and res["resolvedBy"]["id"].startswith("stf_") and res["resolvedAt"] and res["note"].startswith("Checked")
    assert client.post(f"{API}/admin/tickets/{ref}/resolve", json={"resolutionNote": "again"}, headers=s).status_code == 200  # harmless repeat
    assert len(mails(email, "ticket_resolved")) == 1 and "Checked with the courier" not in mails(email, "ticket_resolved")[0].text
    assert client.get(f"{API}/me/tickets/{ref}", headers=h).json()["data"]["status"] == "resolved" and "Checked" not in client.get(f"{API}/me/tickets/{ref}", headers=h).text
    db.rollback()
    row = db.execute(text("SELECT resolved_by, resolved_by_name, resolved_at IS NOT NULL FROM support_tickets WHERE reference = :r"), {"r": ref}).one()
    assert row[0].startswith("stf_") and row[1] == "Rohan Iyer" and row[2] is True
    assert db.execute(text("SELECT count(*) FROM audit_events WHERE entity_ref = :r AND action = 'ticket.resolved'"), {"r": ref}).scalar_one() == 1


def test_only_the_owner_can_reopen(client, admin):
    _, h, order, _ = new_order(client, admin)
    ref = raise_ticket(client, h, order["orderNumber"])["reference"]
    s = support(client)
    assert client.post(f"{API}/admin/tickets/{ref}/reopen", json={"reason": "not resolved yet"}, headers=owner(client)).json()["error"]["code"] == "TICKET_NOT_RESOLVED"
    client.post(f"{API}/admin/tickets/{ref}/resolve", json={"resolutionNote": "Done for now."}, headers=s)
    assert client.post(f"{API}/admin/tickets/{ref}/reopen", json={"reason": "customer called back"}, headers=s).status_code == 403
    r = client.post(f"{API}/admin/tickets/{ref}/reopen", json={"reason": "customer called back"}, headers=owner(client))
    assert r.status_code == 200 and r.json()["data"]["status"] == "new" and r.json()["data"]["resolution"] is None
    assert [n["kind"] for n in r.json()["data"]["notes"]] == ["resolution", "reopened"]
    assert client.post(f"{API}/admin/tickets/{ref}/resolve", json={"resolutionNote": "Fixed properly."}, headers=s).json()["data"]["status"] == "resolved"


def test_ticket_permissions(client, admin):
    _, h, order, _ = new_order(client, admin)
    ref = raise_ticket(client, h, order["orderNumber"])["reference"]
    assert client.get(f"{API}/admin/tickets", headers=h).status_code == 403
    assert client.get(f"{API}/admin/tickets").status_code == 401
    for who in ("inventory@aeroparthub.co", "orders@aeroparthub.co"):
        staff = staff_login(client, who)[1]
        assert client.get(f"{API}/admin/tickets", headers=staff).status_code == 403
        assert client.get(f"{API}/admin/tickets/{ref}", headers=staff).status_code == 403
        assert client.post(f"{API}/admin/tickets/{ref}/resolve", json={"resolutionNote": "nope nope"}, headers=staff).status_code == 403
    s = support(client)
    for method, path, body in (("post", f"/admin/orders/{order['orderNumber']}/cancel", {"reason": "nope"}), ("get", f"/admin/orders/{order['orderNumber']}", None), ("get", "/admin/knowledge-sync/preview", None), ("get", "/admin/chat-logs/export?start=2026-01-01&end=2026-01-02", None)):
        assert getattr(client, method)(f"{API}{path}", headers=s, **({"json": body} if body else {})).status_code == 403  # Support cannot touch orders, knowledge or exports


# ───────────────────────── chat-log export (FR-056) ─────────────────────────
def test_chat_log_export_is_owner_only_audited_and_hides_identities(client, admin, db):
    email, me = signed_in(client, "Export Person")
    cid, _, _ = start_chat(client, me)
    say(client, cid, me, "=HYPERLINK(\"http://evil.example\",\"click\")")
    ref = say(client, cid, me, "speak to a human")["handoff"]["ticketReference"]
    today = date.today().isoformat()
    params = {"start": (date.today() - timedelta(days=1)).isoformat(), "end": (date.today() + timedelta(days=1)).isoformat()}
    r = download(client, client.get(f"{API}/admin/chat-logs/export", params=params, headers=admin))
    assert r.status_code == 200
    mine = [m for m in r.json()["data"]["data"] if m["conversationId"] == cid]
    assert [m["role"] for m in mine] == ["assistant", "user", "assistant", "user", "assistant"] and mine[-1]["ticketReference"] == ref and mine[0]["customerId"].startswith("usr_")
    assert email not in r.text and "Export Person" not in r.text
    c = download(client, client.get(f"{API}/admin/chat-logs/export", params={**params, "format": "csv"}, headers=admin))
    assert c.headers["content-type"].startswith("text/csv") and "attachment" in c.headers["content-disposition"]
    rows = list(csv.DictReader(io.StringIO(c.text)))
    cell = next(x["text"] for x in rows if x["conversationId"] == cid and x["role"] == "user" and "evil" in x["text"])
    assert cell.startswith("'=HYPERLINK")  # a spreadsheet will not run it as a formula
    for bad in ({"start": today, "end": (date.today() - timedelta(days=1)).isoformat()}, {"start": "2020-01-01", "end": today}, {**params, "format": "xml"}):
        assert client.get(f"{API}/admin/chat-logs/export", params=bad, headers=admin).status_code == 422
    assert client.get(f"{API}/admin/chat-logs/export", params=params, headers=support(client)).status_code == 403
    assert client.get(f"{API}/admin/chat-logs/export", params=params, headers=me).status_code == 403
    db.rollback()
    assert db.execute(text("SELECT count(*) FROM audit_events WHERE action = 'chat_logs.exported'")).scalar_one() >= 2
