"""Assistant conversations: guests and customers chat; a customer's unresolved or staff-only question becomes a support ticket."""
from __future__ import annotations

import re
import secrets
from collections.abc import Iterator
from typing import Any

from sqlalchemy.orm import Session

from config import AppConfig
from clients.bedrock_client import BedrockClientFactory
from clients.db_client import UnitOfWork
from utils.id_util import new_id
from utils.security_util import CustomerContext
from schemas.support_schema import ChatConversation, ChatMessage
from modules.assistant.assistant_repo import AssistantRepo
from modules.assistant.assistant_engine_service import AssistantEngineFactory, BedrockEngine, Doc, Reply, _staff_match
from modules.catalogue import catalogue_repo as catalogue_queries
from modules.catalogue.catalogue_service import CatalogueService
from modules.checkout.checkout_cart_service import token_hash
from modules.order.order_workflow_service import utcnow
from modules.support.support_service import TicketService
from modules.assistant.assistant_exceptions import ConversationFull, ConversationNotFound, MessageRequired, MessageTooLong
from modules.assistant.assistant_dto import SendOut
from modules.assistant.assistant_dto import TranscriptOut
from modules.assistant.assistant_dto import HandoffOut

GREETING = "Hi! I'm the AeroPartHub product guide. Tell me what you're looking for, what you'll use it for, or your budget, and I'll suggest products from our catalogue."
UNRESOLVED_LIMIT = 2
CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def clean_text(raw: str, limit: int) -> str:
    text = CONTROL.sub("", raw).strip()
    if not text:
        raise MessageRequired(details=[{"field": "text", "code": "REQUIRED", "message": "Required"}])
    if len(text) > limit:
        raise MessageTooLong(f"Messages can be up to {limit} characters.", details=[{"field": "text", "code": "TOO_LONG", "message": f"At most {limit} characters"}])
    return text


class AssistantService:
    def __init__(self, uow: UnitOfWork) -> None:
        self.uow = uow
        self.s: Session = uow.session
        self.repo = AssistantRepo(self.s)
        self.cfg = AppConfig.get()
        self.catalogue = CatalogueService(self.s)

    # ── ownership ────────────────────────────────────────────────────────────
    def create(self, me: CustomerContext | None) -> tuple[ChatConversation, str | None]:
        token = None if me else secrets.token_urlsafe(32)
        conv = ChatConversation(id=new_id("conversation"), customer_id=me.id if me else None, guest_token_hash=token_hash(token) if token else None, context={})
        self.repo.add_conversation(conv)
        self._add(conv, "assistant", "text", GREETING)
        return conv, token

    def find(self, conversation_id: str, me: CustomerContext | None, token: str | None, lock: bool = False) -> ChatConversation:
        """Someone else's conversation is simply "not found"."""
        conv = self.repo.get_conversation(conversation_id, lock=lock)
        mine = conv is not None and ((me is not None and conv.customer_id == me.id) or (token and conv.guest_token_hash and conv.guest_token_hash == token_hash(token)))
        if not mine:
            raise ConversationNotFound()
        return conv

    # ── messages ─────────────────────────────────────────────────────────────
    def _add(self, conv: ChatConversation, role: str, kind: str, text: str, product_ids: list[str] | None = None) -> ChatMessage:
        conv.message_count += 1
        conv.last_activity_at = utcnow()
        msg = ChatMessage(id=new_id("chat_message"), conversation_id=conv.id, seq=conv.message_count, role=role, kind=kind, text=text, product_ids=product_ids or [])
        return self.repo.add_message(msg)

    def _live(self, ids: list[str]) -> dict[str, dict]:
        return {r["id"]: r for r in catalogue_queries.rows_by_ids(self.s, ids, public=True)}  # saleable right now, or absent

    def _docs(self) -> list[Doc]:
        return [Doc(k.product_id, k.fields) for k in self.repo.knowledge_items()]

    def _docs_for_query(self, text: str) -> list[Doc]:
        if self.cfg.knowledge_indexer.lower() == "pgvector" and not _staff_match(text):
            vec = BedrockClientFactory.create().embed(text, dimensions=self.cfg.bedrock_embed_dimensions)
            hits = self.repo.search_knowledge_by_embedding(vec, limit=self.cfg.bedrock_top_k)
            if hits:
                return [Doc(k.product_id, k.fields) for k in hits]
        return self._docs()

    def _history(self, conversation_id: str) -> list[dict[str, str]]:
        return [{"role": m.role, "text": m.text} for m in self.repo.messages(conversation_id)[-10:]]

    def message_view(self, m: ChatMessage) -> dict[str, Any]:
        products = []
        if m.product_ids:
            rows = self._live(m.product_ids)  # re-validated every time: a product stopped since is not shown as buyable
            cards = {c.id: c for c in self.catalogue.summaries(list(rows.values()))}
            base = self.cfg.store_base_url.rstrip("/")
            products = [{**cards[pid].model_dump(by_alias=True, mode="json"), "canonicalUrl": f"{base}/products/{cards[pid].slug}"} for pid in m.product_ids if pid in cards]
        return {"id": m.id, "seq": m.seq, "role": m.role, "kind": m.kind, "text": m.text, "products": products, "createdAt": m.created_at}

    def _finalize_reply(self, conv: ChatConversation, user_text: str, result: Reply) -> dict[str, Any]:
        phone = self.cfg.support_phone
        context = dict(result.context)
        context["unresolved"] = (conv.context.get("unresolved", 0) + 1) if result.kind == "no_answer" and not result.needs_staff else 0
        conv.context = context
        needs_ticket = result.needs_staff or context["unresolved"] >= UNRESOLVED_LIMIT
        if not needs_ticket:
            reply = self._add(conv, "assistant", result.kind, result.text, result.product_ids)
            return {"message": self.message_view(reply), "handoff": None, "signInRequired": False, "conversationStatus": conv.status}
        if conv.customer_id is None:  # a ticket needs someone to contact: ask the guest to sign in, and always give the phone number
            reply = self._add(conv, "assistant", "no_answer", f"{result.text} Sign in and ask again so I can raise a support ticket for you, or call us on {phone}.")
            return {"message": self.message_view(reply), "handoff": None, "signInRequired": True, "conversationStatus": conv.status}
        ticket = self._handoff(conv, result.staff_category if result.needs_staff else "product_question", user_text)
        reply = self._add(conv, "assistant", "handoff", self._handoff_text(ticket.reference))
        return {"message": self.message_view(reply), "handoff": {"ticketReference": ticket.reference, "contactPhone": phone}, "signInRequired": False, "conversationStatus": conv.status}

    def send(self, conv: ChatConversation, raw_text: str) -> SendOut:
        text = clean_text(raw_text, self.cfg.chat_message_max_chars)
        if conv.message_count >= self.cfg.chat_max_messages:
            raise ConversationFull()
        history = self._history(conv.id)
        self._add(conv, "user", "text", text)
        phone = self.cfg.support_phone
        if conv.status == "handed_off":
            ticket = self.repo.get_ticket(conv.ticket_id)
            reply = self._add(conv, "assistant", "text", f"Your request is with our support team as {ticket.reference}. Start a new chat to ask me something else, or call {phone}.")
            return SendOut.of({"message": self.message_view(reply), "handoff": None, "signInRequired": False, "conversationStatus": conv.status})

        engine = AssistantEngineFactory.create()
        docs = self._docs_for_query(text)
        if isinstance(engine, BedrockEngine):
            result = engine.reply_with_history(text, dict(conv.context), docs, self._live, phone, history=history)
        else:
            result = engine.reply(text, dict(conv.context), docs, self._live, phone)
        return SendOut.of(self._finalize_reply(conv, text, result))

    def prepare_stream(self, conv: ChatConversation, raw_text: str) -> dict[str, Any]:
        """Validate turn & load prompt context before streaming so DB locks are never held across LLM HTTP calls."""
        text = clean_text(raw_text, self.cfg.chat_message_max_chars)
        if conv.message_count >= self.cfg.chat_max_messages:
            raise ConversationFull()
        if conv.status == "handed_off":
            ticket = self.repo.get_ticket(conv.ticket_id)
            return {"text": text, "handedOffRef": ticket.reference if ticket else None}
        return {
            "text": text,
            "handedOffRef": None,
            "context": dict(conv.context),
            "history": self._history(conv.id),
            "docs": self._docs_for_query(text),
        }

    def stream_events(
        self,
        conversation_id: str,
        me: CustomerContext | None,
        token: str | None,
        prepared: dict[str, Any],
    ) -> Iterator[tuple[str, dict[str, Any]]]:
        """Execute streaming generation without holding a DB transaction, then commit and emit `done`."""
        text = prepared["text"]
        phone = self.cfg.support_phone
        if prepared["handedOffRef"] is not None:
            ref = prepared["handedOffRef"]
            msg_text = f"Your request is with our support team as {ref}. Start a new chat to ask me something else, or call {phone}."
            yield "delta", {"text": msg_text}
            with UnitOfWork() as uow:
                svc = AssistantService(uow)
                conv = svc.find(conversation_id, me, token, lock=True)
                svc._add(conv, "user", "text", text)
                reply = svc._add(conv, "assistant", "text", msg_text)
                payload = SendOut.of({"message": svc.message_view(reply), "handoff": None, "signInRequired": False, "conversationStatus": conv.status}).model_dump(by_alias=True, exclude_unset=True, mode="json")
            yield "done", payload
            return

        def live_reader(ids: list[str]) -> dict[str, dict]:
            with UnitOfWork() as read_uow:
                return {r["id"]: r for r in catalogue_queries.rows_by_ids(read_uow.session, ids, public=True)}

        engine = AssistantEngineFactory.create()
        final_reply: Reply | None = None
        if isinstance(engine, BedrockEngine):
            for delta, rep in engine.stream_reply(text, prepared["context"], prepared["docs"], live_reader, phone, history=prepared["history"]):
                if delta:
                    yield "delta", {"text": delta}
                if rep is not None:
                    final_reply = rep
        else:
            final_reply = engine.reply(text, prepared["context"], prepared["docs"], live_reader, phone)
            if final_reply.text:
                yield "delta", {"text": final_reply.text}

        assert final_reply is not None
        with UnitOfWork() as uow:
            svc = AssistantService(uow)
            conv = svc.find(conversation_id, me, token, lock=True)
            svc._add(conv, "user", "text", text)
            payload = SendOut.of(svc._finalize_reply(conv, text, final_reply)).model_dump(by_alias=True, exclude_unset=True, mode="json")
        yield "done", payload

    def _handoff_text(self, reference: str) -> str:
        return f"I've passed this to our support team. Your ticket reference is {reference}. You can also call us on {self.cfg.support_phone} and quote that number."

    def _handoff(self, conv: ChatConversation, category: str, last_question: str, summary: str = ""):
        if conv.ticket_id:
            return self.repo.get_ticket(conv.ticket_id)
        first = self.repo.first_user_message(conv.id)
        ticket = TicketService(self.uow).create(
            conv.customer_id, source="assistant", category=category, subject=(first or last_question), message=summary or last_question, conversation=conv,
        )
        conv.ticket_id, conv.status = ticket.id, "handed_off"
        return ticket

    def handoff(self, conv: ChatConversation, me: CustomerContext, summary: str) -> HandoffOut:
        """The customer asks for a person. Repeating it returns the same ticket."""
        if conv.customer_id is None:  # a guest chat started before signing in: claim it with the guest token the caller proved
            conv.customer_id, conv.guest_token_hash = me.id, None
        existing = conv.ticket_id is not None
        ticket = self._handoff(conv, "other", "Customer asked for support", clean_text(summary, 1000) if summary.strip() else "")
        if not existing:
            self._add(conv, "assistant", "handoff", self._handoff_text(ticket.reference))
        return HandoffOut.of({"ticketReference": ticket.reference, "contactPhone": self.cfg.support_phone, "conversationStatus": conv.status})

    def transcript(self, conv: ChatConversation) -> TranscriptOut:
        rows = self.repo.messages(conv.id)
        return TranscriptOut.of({"id": conv.id, "status": conv.status, "messages": [self.message_view(m) for m in rows]})

