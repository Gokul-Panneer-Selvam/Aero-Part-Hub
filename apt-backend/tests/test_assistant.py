"""M08 — shopping assistant and knowledge sync (FR-053, FR-054, FR-055, FR-057)."""
import time
from uuid import uuid4

import pytest
from conftest import register_customer, staff_login
from helpers import API, make_product, uid
from sqlalchemy import text
from test_orders import mails

MOBILE = {"X-Client": "mobile"}


def start_chat(client, h=None):
    """Returns (conversation id, headers that keep the conversation). Guests get a token to send back."""
    r = client.post(f"{API}/assistant/conversations", headers={**(h or {}), **MOBILE})
    assert r.status_code == 201, r.text
    body = r.json()["data"]
    return body["id"], (h or {"X-Chat-Token": body["chatToken"]}), body


def say(client, cid, h, text_, expect=200):
    r = client.post(f"{API}/assistant/conversations/{cid}/messages", json={"text": text_}, headers=h)
    assert r.status_code == expect, r.text
    return r.json()["data"] if r.status_code < 400 else r.json()


def signed_in(client, name="Chat Customer"):
    email = f"{uid('ch')}@example.com"
    return email, register_customer(client, email, name)[1]


def wait_job(client, admin, job_id, timeout=20):
    end = time.time() + timeout
    while time.time() < end:
        job = client.get(f"{API}/admin/knowledge-sync/jobs/{job_id}", headers=admin).json()["data"]
        if job["status"] in ("completed", "failed"):
            return job
        time.sleep(0.2)
    raise AssertionError("sync did not finish")


def preview(client, admin):
    r = client.get(f"{API}/admin/knowledge-sync/preview", headers=admin)
    assert r.status_code == 200, r.text
    return r.json()["data"]


def run_sync(client, admin):
    pv = preview(client, admin)
    r = client.post(f"{API}/admin/knowledge-sync/jobs", json={"catalogueVersion": pv["catalogueVersion"]}, headers=admin)
    assert r.status_code == 202, r.text
    return wait_job(client, admin, r.json()["data"]["id"])


def rand_word(n=9):
    value, out = uuid4().int, ""
    while len(out) < n:
        value, r = divmod(value, 26)
        out += chr(97 + r)
    return out


def unique_product(client, admin, **over):
    """A product whose name nothing else in the catalogue shares. Returns (product, the words that find it)."""
    a, b = rand_word(), rand_word()
    p = make_product(client, admin, name=f"{a} {b} Cell", description=f"The {a} {b} quantum cell for test benches.", **over)
    return p, f"{a} {b}"


# ───────────────────────── cold start & chat ─────────────────────────
def test_the_seeded_catalogue_is_indexed_for_the_assistant(client, admin):
    pv = preview(client, admin)
    assert pv["snapshotSize"] == 48 and pv["lastCompletedSync"]["status"] == "completed"


def test_guest_gets_one_to_three_real_products_within_budget(client):
    cid, h, first = start_chat(client)
    assert first["messages"][0]["role"] == "assistant" and "product guide" in first["messages"][0]["text"]
    r = say(client, cid, h, "I need a 4S battery under 3000")
    m = r["message"]
    assert m["kind"] == "recommend" and 1 <= len(m["products"]) <= 3 and r["handoff"] is None and r["signInRequired"] is False
    for p in m["products"]:
        assert "4S" in p["name"] and p["category"]["name"] == "Batteries" and p["price"]["sellingPaise"] <= 300000
        assert p["canonicalUrl"].endswith(f"/products/{p['slug']}") and p["availability"]["state"] != "out_of_stock" and p["id"] and p["primaryImage"]
        assert p["name"] in m["text"]
    t = client.get(f"{API}/assistant/conversations/{cid}", headers=h).json()["data"]
    assert [x["role"] for x in t["messages"]] == ["assistant", "user", "assistant"] and t["status"] == "open"


def test_spec_questions_are_answered_from_the_product_and_kinds_of_product_are_not(client):
    cid, h, _ = start_chat(client)
    r = say(client, cid, h, "What is the capacity of the VoltEdge 4S 1500mAh LiPo Battery?")["message"]
    assert r["kind"] == "text" and "1500mAh" in r["text"] and [p["name"] for p in r["products"]] == ["VoltEdge 4S 1500mAh LiPo Battery"]
    r = say(client, cid, h, "I want a camera drone under 15000")["message"]
    assert r["kind"] == "recommend" and all(p["category"]["name"] == "Drones" and p["price"]["sellingPaise"] <= 1500000 for p in r["products"])


def test_a_new_product_type_replaces_the_old_one_and_head_noun_wins(client):
    cid, h, _ = start_chat(client)
    names = lambda r: {p["category"]["name"] for p in r["message"]["products"]}
    assert names(say(client, cid, h, "charger for 6S batteries")) == {"Chargers"}
    assert names(say(client, cid, h, "now a drone battery")) == {"Batteries"}


def test_it_asks_clarifying_questions_then_recommends_using_what_it_learned(client):
    cid, h, _ = start_chat(client)
    first = say(client, cid, h, "beginner")["message"]
    assert first["kind"] == "clarify" and first["products"] == [] and "?" in first["text"]
    second = say(client, cid, h, "a rover kit")["message"]
    assert second["kind"] == "recommend" and all("Rover" in p["name"] or "Kit" in p["name"] for p in second["products"])


def test_budget_below_every_option_shows_the_closest_and_says_so(client):
    cid, h, _ = start_chat(client)
    m = say(client, cid, h, "battery under 500")["message"]
    assert m["kind"] == "recommend" and m["text"].startswith("Nothing matching is under ₹500") and 1 <= len(m["products"]) <= 3


def test_greetings_and_thanks_do_not_trigger_search(client):
    cid, h, _ = start_chat(client)
    assert say(client, cid, h, "hello")["message"]["kind"] == "text"
    assert say(client, cid, h, "thanks")["message"]["products"] == []


# ───────────────────────── handoff to support (FR-055) ─────────────────────────
def test_guest_cannot_get_a_ticket_but_is_told_how_to_reach_support(client):
    from config import AppConfig

    cid, h, _ = start_chat(client)
    r = say(client, cid, h, "where is my order")
    assert r["signInRequired"] is True and r["handoff"] is None and AppConfig.get().support_phone in r["message"]["text"] and "Sign in" in r["message"]["text"]
    assert client.get(f"{API}/assistant/conversations/{cid}", headers=h).json()["data"]["status"] == "open"


def test_a_signed_in_customer_gets_a_ticket_with_reference_and_phone(client, admin, db):
    from config import AppConfig

    email, me = signed_in(client)
    cid, _, _ = start_chat(client, me)
    r = say(client, cid, me, "I want to talk to a human about a payment")
    ref = r["handoff"]["ticketReference"]
    assert ref.startswith("TKT-") and r["handoff"]["contactPhone"] == AppConfig.get().support_phone
    assert ref in r["message"]["text"] and AppConfig.get().support_phone in r["message"]["text"] and r["message"]["kind"] == "handoff" and r["conversationStatus"] == "handed_off"
    assert ref in mails(email, "ticket_ack")[-1].subject and mails(AppConfig.get().support_email, "ticket_new")
    again = say(client, cid, me, "hello?")["message"]
    assert ref in again["text"] and again["kind"] == "text"  # no second ticket, no pretending to be a person
    _, support = staff_login(client, "support@aeroparthub.co")
    d = client.get(f"{API}/admin/tickets/{ref}", headers=support).json()["data"]
    assert d["status"] == "new" and d["category"] == "payment" and d["source"] == "assistant" and [m["role"] for m in d["transcript"]][:2] == ["assistant", "user"]
    assert "payment" in d["transcript"][1]["text"]
    assert db.execute(text("SELECT count(*) FROM support_tickets WHERE conversation_id = :c"), {"c": cid}).scalar_one() == 1


def test_two_unanswered_questions_raise_a_ticket_for_a_customer(client):
    _, me = signed_in(client)
    cid, _, _ = start_chat(client, me)
    first = say(client, cid, me, "xyzzy plugh")
    assert first["message"]["kind"] == "no_answer" and first["handoff"] is None
    second = say(client, cid, me, "quux frobnicate")
    assert second["handoff"] and second["message"]["kind"] == "handoff"
    _, support = staff_login(client, "support@aeroparthub.co")
    assert client.get(f"{API}/admin/tickets/{second['handoff']['ticketReference']}", headers=support).json()["data"]["category"] == "product_question"


def test_a_good_answer_resets_the_unanswered_count(client):
    _, me = signed_in(client)
    cid, _, _ = start_chat(client, me)
    assert say(client, cid, me, "xyzzy plugh")["handoff"] is None
    assert say(client, cid, me, "a 6S battery")["message"]["kind"] == "recommend"
    assert say(client, cid, me, "quux frobnicate")["handoff"] is None  # the count started again


def test_explicit_handoff_claims_a_guest_chat_and_is_idempotent(client):
    cid, guest, _ = start_chat(client)
    say(client, cid, guest, "a 4S battery")
    ep = f"{API}/assistant/conversations/{cid}/handoff"
    assert client.post(ep, json={}, headers=guest).status_code == 401  # a ticket needs an account
    email, me = signed_in(client)
    r = client.post(ep, json={"summary": "Need help with compatibility"}, headers={**me, **guest})
    assert r.status_code == 201 and r.json()["data"]["ticketReference"].startswith("TKT-")
    assert client.post(ep, json={}, headers={**me, **guest}).json()["data"]["ticketReference"] == r.json()["data"]["ticketReference"]
    assert client.get(f"{API}/assistant/conversations/{cid}", headers=me).json()["data"]["status"] == "handed_off"  # the customer owns it now
    assert client.get(f"{API}/assistant/conversations/{cid}", headers=guest).status_code == 404  # the guest token no longer opens it
    _, other = signed_in(client)
    assert client.post(ep, json={}, headers=other).status_code == 404


# ───────────────────────── ownership & limits ─────────────────────────
def test_conversations_belong_to_their_owner(client):
    cid, guest, _ = start_chat(client)
    _, stranger, _ = start_chat(client)
    _, me = signed_in(client)
    for h in ({}, stranger, me, {"X-Chat-Token": "nope"}):
        assert client.get(f"{API}/assistant/conversations/{cid}", headers=h).status_code == 404
        assert client.post(f"{API}/assistant/conversations/{cid}/messages", json={"text": "hi"}, headers=h).status_code == 404
    mine, _, _ = start_chat(client, me)
    assert client.get(f"{API}/assistant/conversations/{mine}", headers=guest).status_code == 404
    assert client.get(f"{API}/assistant/conversations/{mine}", headers=me).status_code == 200


def test_web_guests_keep_their_chat_in_a_cookie(web):
    r = web.post(f"{API}/assistant/conversations")
    assert r.status_code == 201 and "chatToken" not in r.json()["data"] and "zp_chat" in r.headers["set-cookie"] and "HttpOnly" in r.headers["set-cookie"]
    assert web.post(f"{API}/assistant/conversations/{r.json()["data"]['id']}/messages", json={"text": "a motor"}).json()["data"]["message"]["kind"] in ("recommend", "clarify")


def test_message_rules(client, monkeypatch):
    from config import AppConfig

    cid, h, _ = start_chat(client)
    assert say(client, cid, h, "   ", 422)["error"]["code"] == "MESSAGE_REQUIRED"
    assert say(client, cid, h, "x" * 1001, 422)["error"]["code"] == "MESSAGE_TOO_LONG"
    assert client.post(f"{API}/assistant/conversations/{cid}/messages", json={"text": "hi", "extra": 1}, headers=h).status_code == 422
    ok = say(client, cid, h, "hi\x00 there\x07")
    assert client.get(f"{API}/assistant/conversations/{cid}", headers=h).json()["data"]["messages"][-2]["text"] == "hi there"
    monkeypatch.setattr(AppConfig.get(), "chat_max_messages", 4)
    say(client, cid, h, "a drone")
    assert say(client, cid, h, "another", 409)["error"]["code"] == "CONVERSATION_FULL"
    assert ok


def test_the_assistant_never_discloses_account_or_order_data(client, admin):
    email, me = signed_in(client, "Secretive Person")
    cid, _, _ = start_chat(client, me)
    r = say(client, cid, me, "what is my address and what did I pay")
    assert "Secretive" not in r["message"]["text"] and email not in r["message"]["text"]


# ───────────────────────── knowledge sync (FR-057) ─────────────────────────
def test_preview_sync_and_the_assistant_learns_new_products(client, admin, db):
    p, word = unique_product(client, admin)
    cid, h, _ = start_chat(client)
    assert say(client, cid, h, word)["message"]["kind"] == "no_answer"  # not in its knowledge yet
    pv = preview(client, admin)
    item = next(i for i in pv["items"] if i["productId"] == p["id"])
    assert pv["upToDate"] is False and pv["counts"]["new"] >= 1 and item["changeType"] == "new" and "description" in item["changedFields"]
    job = run_sync(client, admin)
    assert job["status"] == "completed" and job["counts"]["failed"] == 0 and job["progress"]["total"] == job["progress"]["done"] and job["error"] is None
    assert any(i["productId"] == p["id"] and i["result"] == "indexed" for i in job["items"])
    assert preview(client, admin)["upToDate"] is True
    m = say(client, cid, h, word)["message"]
    assert m["kind"] == "recommend" and m["products"][0]["id"] == p["id"]


def test_updates_and_removals_are_detected_and_applied(client, admin, db):
    p, word = unique_product(client, admin)
    run_sync(client, admin)
    r = client.patch(f"{API}/admin/products/{p['id']}", json={"description": "A completely different description."}, headers={**admin, "If-Match": f'"{p["version"]}"'})
    assert r.status_code == 200, r.text
    pv = preview(client, admin)
    item = next(i for i in pv["items"] if i["productId"] == p["id"])
    assert item["changeType"] == "updated" and item["changedFields"] == ["description"]
    run_sync(client, admin)
    db.rollback()
    assert db.execute(text("SELECT fields->>'description' FROM knowledge_items WHERE product_id = :p"), {"p": p["id"]}).scalar_one() == "A completely different description."
    assert client.post(f"{API}/admin/products/{p['id']}/stop-sale", headers=admin).status_code == 200
    pv = preview(client, admin)
    assert next(i for i in pv["items"] if i["productId"] == p["id"])["changeType"] == "removed"
    run_sync(client, admin)
    db.rollback()
    assert db.execute(text("SELECT count(*) FROM knowledge_items WHERE product_id = :p"), {"p": p["id"]}).scalar_one() == 0


def test_a_product_stopped_after_sync_is_no_longer_recommended_or_shown_as_buyable(client, admin):
    p, word = unique_product(client, admin)
    run_sync(client, admin)
    cid, h, _ = start_chat(client)
    first = say(client, cid, h, word)["message"]
    assert [x["id"] for x in first["products"]] == [p["id"]]
    assert client.post(f"{API}/admin/products/{p['id']}/stop-sale", headers=admin).status_code == 200  # no sync yet: the snapshot is stale
    again = say(client, cid, h, word)["message"]
    assert again["products"] == [] and again["kind"] == "no_answer"  # live validation, not the snapshot, decides
    old = client.get(f"{API}/assistant/conversations/{cid}", headers=h).json()["data"]["messages"][2]
    assert old["products"] == []  # the earlier card is dropped too
    run_sync(client, admin)


def test_out_of_stock_products_are_not_recommended(client, admin, db):
    p, word = unique_product(client, admin, stock=0)
    run_sync(client, admin)
    cid, h, _ = start_chat(client)
    m = say(client, cid, h, word)["message"]
    assert m["products"] == [] and m["kind"] == "no_answer"


def test_sync_guards_stale_previews_empty_syncs_and_overlap(client, admin, db):
    unique_product(client, admin)
    pv = preview(client, admin)
    ep = f"{API}/admin/knowledge-sync/jobs"
    assert client.post(ep, json={"catalogueVersion": "0" * 24}, headers=admin).json()["error"]["code"] == "CATALOGUE_CHANGED"
    assert client.post(ep, json={}, headers=admin).status_code == 422
    unique_product(client, admin)  # the catalogue moves on after the review
    assert client.post(ep, json={"catalogueVersion": pv["catalogueVersion"]}, headers=admin).json()["error"]["code"] == "CATALOGUE_CHANGED"
    from clients.db_client import UnitOfWork
    from modules.assistant.assistant_knowledge_service import KnowledgeSyncService, process_job

    version = preview(client, admin)["catalogueVersion"]
    with UnitOfWork() as uow:
        queued = KnowledgeSyncService(uow.session).create_job(version, None)  # a job is waiting but has not started
        queued_id = queued.id
    r = client.post(ep, json={"catalogueVersion": version}, headers=admin)
    assert r.status_code == 409 and r.json()["error"]["code"] == "SYNC_RUNNING"
    assert preview(client, admin)["activeJob"]["id"] == queued_id
    assert process_job(queued_id) == "completed" and process_job(queued_id) == "completed"  # a finished job is not run twice
    assert client.post(ep, json={"catalogueVersion": preview(client, admin)["catalogueVersion"]}, headers=admin).json()["error"]["code"] == "NOTHING_TO_SYNC"
    history = client.get(ep, headers=admin).json()["data"]
    assert history[0]["id"] == queued_id and history[0]["status"] == "completed"


def test_failed_items_are_retried_on_their_own(client, admin, db, monkeypatch):
    from config import AppConfig
    from modules.assistant.assistant_knowledge_service import KnowledgeIndexerFactory, LocalIndexer

    bad, _ = unique_product(client, admin)
    good, _ = unique_product(client, admin)
    broken = {"on": True}

    class Flaky(LocalIndexer):
        def index(self, session, product_id, sku, fields, content_hash, job_id):
            if broken["on"] and product_id == bad["id"]:
                raise RuntimeError("index service unavailable")
            super().index(session, product_id, sku, fields, content_hash, job_id)

    KnowledgeIndexerFactory.register("flaky", lambda: Flaky())
    monkeypatch.setattr(AppConfig.get(), "knowledge_indexer", "flaky")
    try:
        job = run_sync(client, admin)
        assert job["status"] == "failed" and job["counts"]["failed"] == 1 and "1 item" in job["error"]
        states = {i["productId"]: (i["result"], i["error"]) for i in job["items"]}
        assert states[bad["id"]] == ("failed", "index service unavailable") and states[good["id"]][0] == "indexed"
        assert client.post(f"{API}/admin/knowledge-sync/jobs/{good and 'ksj_nope'}/retry", headers=admin).status_code == 404
        broken["on"] = False
        r = client.post(f"{API}/admin/knowledge-sync/jobs/{job['id']}/retry", headers=admin)
        assert r.status_code == 202 and r.json()["data"]["retryOf"] == job["id"]
        retry = wait_job(client, admin, r.json()["data"]["id"])
        assert retry["status"] == "completed" and [i["productId"] for i in retry["items"]] == [bad["id"]]  # only what was left
        assert client.post(f"{API}/admin/knowledge-sync/jobs/{retry['id']}/retry", headers=admin).json()["error"]["code"] == "JOB_NOT_FAILED"
        db.rollback()
        assert db.execute(text("SELECT count(*) FROM knowledge_items WHERE product_id IN (:a, :b)"), {"a": bad["id"], "b": good["id"]}).scalar_one() == 2
    finally:
        KnowledgeIndexerFactory.unregister("flaky")


def test_a_job_stuck_running_is_failed_so_a_new_sync_can_start(client, admin, db):
    from clients.db_client import UnitOfWork
    from modules.assistant.assistant_knowledge_service import KnowledgeSyncService, fail_stale_jobs

    unique_product(client, admin)
    with UnitOfWork() as uow:
        job = KnowledgeSyncService(uow.session).create_job(preview(client, admin)["catalogueVersion"], None)
        job_id = job.id
    db.execute(text("UPDATE knowledge_sync_jobs SET status = 'running', started_at = now() - interval '1 hour' WHERE id = :i"), {"i": job_id})
    db.commit()
    assert client.post(f"{API}/admin/knowledge-sync/jobs", json={"catalogueVersion": preview(client, admin)["catalogueVersion"]}, headers=admin).json()["error"]["code"] == "SYNC_RUNNING"
    assert fail_stale_jobs() == 1
    job = client.get(f"{API}/admin/knowledge-sync/jobs/{job_id}", headers=admin).json()["data"]
    assert job["status"] == "failed" and "Interrupted" in job["error"]
    retry = client.post(f"{API}/admin/knowledge-sync/jobs/{job_id}/retry", headers=admin)
    assert retry.status_code == 202 and wait_job(client, admin, retry.json()["data"]["id"])["status"] == "completed"
    assert preview(client, admin)["upToDate"] is True


def test_run_queued_jobs_command(client, admin):
    from clients.db_client import UnitOfWork
    from modules.assistant.assistant_knowledge_service import KnowledgeSyncService, run_queued_jobs

    unique_product(client, admin)
    with UnitOfWork() as uow:
        KnowledgeSyncService(uow.session).create_job(preview(client, admin)["catalogueVersion"], None)
    assert run_queued_jobs() == 1 and preview(client, admin)["upToDate"] is True


def test_only_the_owner_can_sync_and_it_is_audited(client, admin, db):
    unique_product(client, admin)
    for who in ("support@aeroparthub.co", "inventory@aeroparthub.co", "orders@aeroparthub.co"):
        _, staff = staff_login(client, who)
        assert client.get(f"{API}/admin/knowledge-sync/preview", headers=staff).status_code == 403
        assert client.post(f"{API}/admin/knowledge-sync/jobs", json={"catalogueVersion": "x" * 12}, headers=staff).status_code == 403
        assert client.get(f"{API}/admin/knowledge-sync/jobs", headers=staff).status_code == 403
    assert client.get(f"{API}/admin/knowledge-sync/preview").status_code == 401
    job = run_sync(client, admin)
    db.rollback()
    assert db.execute(text("SELECT count(*) FROM audit_events WHERE action = 'knowledge_sync.requested' AND entity_id = :i"), {"i": job["id"]}).scalar_one() == 1


def test_provider_factories_reject_unknown_names(monkeypatch):
    from config import AppConfig
    from modules.assistant.assistant_engine_service import AssistantEngineFactory, RulesEngine
    from modules.assistant.assistant_knowledge_service import KnowledgeIndexerFactory

    assert isinstance(AssistantEngineFactory.create(), RulesEngine)
    monkeypatch.setattr(AppConfig.get(), "assistant_provider", "gpt")
    with pytest.raises(RuntimeError, match="Unknown ASSISTANT_PROVIDER"):
        AssistantEngineFactory.create()
    monkeypatch.setattr(AppConfig.get(), "knowledge_indexer", "elastic")
    with pytest.raises(RuntimeError, match="Unknown KNOWLEDGE_INDEXER"):
        KnowledgeIndexerFactory.create()


def test_engine_unit_behaviour():
    from modules.assistant.assistant_engine_service import head_category, parse_budget, stem

    assert [parse_budget(t) for t in ("under 5k", "below ₹3,000", "budget of 2500", "2000 rupees", "a 4S pack", "under 20")] == [500000, 300000, 250000, 200000, None, None]
    assert [stem(w) for w in ("batteries", "drones", "chargers", "4s", "glass", "box")] == ["battery", "drone", "charger", "4s", "glass", "box"]
    cats = {"chargers": {"charger"}, "batteries": {"battery"}, "drones": {"drone"}}
    assert head_category("charger for 6S batteries", cats) == {"chargers"} and head_category("a drone battery", cats) == {"batteries"}


# ───────────────────────── AWS Bedrock + Titan Embeddings + pgvector ─────────────────────────
def _unit_vec(hot_idx: int, second_idx: int | None = None, dims: int = 1024) -> list[float]:
    v = [0.0] * dims
    v[hot_idx] = 1.0
    if second_idx is not None:
        v[second_idx] = 0.25
    norm = sum(x * x for x in v) ** 0.5
    return [x / norm for x in v]


def test_boto3_bedrock_client_adapter_and_errors():
    import io
    import json

    from clients.bedrock_client import Boto3BedrockClient
    from clients.exceptions import AssistantProviderTimeout, AssistantProviderUnavailable

    class FakeRuntime:
        def __init__(self, fail=None):
            self.fail = fail
            self.calls = []

        def invoke_model(self, **kw):
            self.calls.append(("embed", kw))
            if self.fail:
                raise self.fail
            return {"body": io.BytesIO(json.dumps({"embedding": [0.1] * 1024}).encode())}

        def converse(self, **kw):
            self.calls.append(("converse", kw))
            if self.fail:
                raise self.fail
            return {"output": {"message": {"content": [{"text": "Hello from Claude Haiku"}]}}}

        def converse_stream(self, **kw):
            self.calls.append(("stream", kw))
            if self.fail:
                raise self.fail
            return {"stream": [{"contentBlockDelta": {"delta": {"text": "Hello "}}}, {"contentBlockDelta": {"delta": {"text": "world"}}}]}

    rt = FakeRuntime()
    client = Boto3BedrockClient(runtime=rt)
    vec = client.embed("4S battery")
    assert len(vec) == 1024 and rt.calls[0][1]["modelId"] == "amazon.titan-embed-text-v2:0"
    assert json.loads(rt.calls[0][1]["body"]) == {"inputText": "4S battery", "dimensions": 1024, "normalize": True}
    assert client.converse("sys", [{"role": "user", "content": [{"text": "hi"}]}]) == "Hello from Claude Haiku"
    assert list(client.converse_stream("sys", [{"role": "user", "content": [{"text": "hi"}]}])) == ["Hello ", "world"]

    with pytest.raises(AssistantProviderTimeout):
        Boto3BedrockClient(runtime=FakeRuntime(TimeoutError("read timed out"))).embed("x")
    with pytest.raises(AssistantProviderUnavailable):
        Boto3BedrockClient(runtime=FakeRuntime(RuntimeError("service error"))).converse("s", [])


def test_pgvector_sync_bedrock_engine_sse_stream_and_semantic_search(client, admin, db, monkeypatch):
    import json

    from clients.bedrock_client import BedrockClientFactory
    from config import AppConfig

    p_match = make_product(client, admin, name="AeroMax Quantum 4S Pack", description="Long endurance 4S pack for cinema drones.")
    p_oos = make_product(client, admin, name="AeroMax Depleted Pack", description="Temporarily out of stock pack.", stock=0)

    class FakeBedrock:
        def __init__(self):
            self.embed_calls = []
            self.converse_calls = []
            self.stream_calls = []

        def embed(self, text, *, dimensions=None):
            self.embed_calls.append(text)
            low = text.lower()
            if "aeromax quantum" in low or "long endurance" in low or "cinema" in low or "filmmaking" in low:
                return _unit_vec(0)
            if "depleted" in low:
                return _unit_vec(1)
            if "4s" in low or "battery" in low:
                return _unit_vec(2)
            return _unit_vec(3)

        def converse(self, system, messages, *, max_tokens=None, temperature=0.2):
            self.converse_calls.append((system, messages))
            # Deliberately include an out-of-stock ID and a fake ID to verify server-side live validation filters them out.
            return json.dumps({
                "kind": "recommend",
                "text": "I recommend the AeroMax Quantum 4S Pack for cinema drones.",
                "productIds": [p_match["id"], p_oos["id"], "prd_nonexistent"],
                "needsStaff": False,
                "staffCategory": "other",
            })

        def converse_stream(self, system, messages, *, max_tokens=None, temperature=0.2):
            self.stream_calls.append((system, messages))
            meta = json.dumps({"kind": "recommend", "productIds": [p_match["id"], p_oos["id"]], "needsStaff": False, "staffCategory": "other"})
            # Split across chunk boundaries including inside [[META: to verify trailer buffering.
            full = f"Top pick: AeroMax Quantum 4S Pack.\n[[ME" + f"TA:{meta}]]"
            for i in range(0, len(full), 7):
                yield full[i : i + 7]

    fake = FakeBedrock()
    cfg = AppConfig.get()
    BedrockClientFactory.override(fake)
    monkeypatch.setattr(cfg, "knowledge_indexer", "pgvector")
    monkeypatch.setattr(cfg, "assistant_provider", "bedrock")
    try:
        # 1. Knowledge sync writes 1024-dim vectors to knowledge_items via pgvector.
        job = run_sync(client, admin)
        assert job["status"] == "completed" and len(fake.embed_calls) >= 2
        db.rollback()
        dim = db.execute(text("SELECT vector_dims(embedding) FROM knowledge_items WHERE product_id = :p"), {"p": p_match["id"]}).scalar_one()
        assert dim == 1024

        # 2. Assistant /messages uses pgvector retrieval + BedrockEngine + live stock filtering.
        cid, h, _ = start_chat(client)
        r = say(client, cid, h, "cinema drone long endurance")
        msg = r["message"]
        assert msg["kind"] == "recommend"
        assert [p["id"] for p in msg["products"]] == [p_match["id"]]  # p_oos and prd_nonexistent stripped by live check
        assert "AeroMax Quantum" in msg["text"]
        assert fake.converse_calls and "AeroMax Quantum" in fake.converse_calls[-1][0]

        # 3. Staff topic still hands off directly without calling Bedrock.
        before = len(fake.converse_calls)
        staff_r = say(client, cid, h, "where is my order")
        assert staff_r["signInRequired"] is True and len(fake.converse_calls) == before

        # 4. Assistant SSE streaming endpoint streams deltas without leaking [[META: and ends with validated SendOut.
        stream_resp = client.post(f"{API}/assistant/conversations/{cid}/messages/stream", json={"text": "cinema drone"}, headers=h)
        assert stream_resp.status_code == 200 and stream_resp.headers["content-type"].startswith("text/event-stream")
        raw_sse = stream_resp.text
        assert "[[META:" not in raw_sse and "event: delta" in raw_sse and "event: done" in raw_sse
        done_line = [ln for ln in raw_sse.splitlines() if ln.startswith("data: ")][-1]
        done_payload = json.loads(done_line[len("data: "):])
        assert done_payload["message"]["kind"] == "recommend"
        assert [p["id"] for p in done_payload["message"]["products"]] == [p_match["id"]]
        assert done_payload["message"]["text"] == "Top pick: AeroMax Quantum 4S Pack."

        # 5. Catalogue /products?q=... falls back to pgvector semantic search when keyword search has no literal match.
        sem_resp = client.get(f"{API}/products", params={"q": "filmmaking"})
        assert sem_resp.status_code == 200
        sem_ids = [p["id"] for p in sem_resp.json()["data"]]
        assert p_match["id"] in sem_ids
    finally:
        BedrockClientFactory.reset()
