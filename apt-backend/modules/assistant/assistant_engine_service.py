"""The shopping assistant (FR-053, FR-054). `RulesEngine` answers only from the knowledge snapshot and live price and stock: it
looks products up, it never writes free text about them, so it cannot invent a product, spec or availability. It asks up to two
clarifying questions, then recommends 1-3 products; anything it cannot answer, or anything that needs a person, becomes a handoff.

A language-model engine would be another adapter behind `AssistantEngine` (provider, privacy, safety and evaluation are open
decisions in the backend requirements). It would still be given only this snapshot and the same live validation.
"""
from __future__ import annotations

import json
import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any, Callable, Protocol

from clients.bedrock_client import BedrockClientFactory

MAX_RECOMMENDATIONS = 3
MAX_CLARIFICATIONS = 2

STOP = set(
    "a an and are as at be but by can do does for from get give has have help how i if in is it its me my need needs of on or our please show some suggest tell that the there this to "
    "want wants was we what which who will with would you your about any also best good looking like looking recommend something thing one ones buy find".split()
)
GREETING = {"hi", "hello", "hey", "hii", "namaste", "morning", "evening", "afternoon", "good", "yo", "there"}
THANKS = {"thanks", "thank", "thx", "ty", "bye", "goodbye", "ok", "okay", "cool"}
TECH = re.compile(r"^\d+(s|mah|kv|v|a|w|g|km|mp|p)$")
BUDGET = re.compile(r"(?:under|below|less than|within|upto|up to|budget(?: of| is)?|around|about|max(?:imum)?|not more than)\s*(?:rs\.?|inr|₹)?\s*(\d[\d,]*(?:\.\d+)?)\s*(k)?|(?:rs\.?|inr|₹)\s*(\d[\d,]*(?:\.\d+)?)\s*(k)?|(\d[\d,]*)\s*(?:rupees|rs\b)")
STAFF_TOPICS: list[tuple[str, re.Pattern[str]]] = [
    ("payment", re.compile(r"\b(payment|paid|refund|charged|transaction|money back)\b")),
    ("replacement", re.compile(r"\b(replace|replacement|damaged|faulty|defective|broken|not working|wrong item|return)\b")),
    ("shipping", re.compile(r"\b(courier|not delivered|late delivery|delayed|awb)\b")),
    ("order_help", re.compile(r"\b(where is my order|track(?:ing)? (?:my )?order|order status|my order|cancel (?:my )?order|invoice)\b")),
    ("account", re.compile(r"\b(password|log ?in|sign ?in|account|otp)\b")),
    ("other", re.compile(r"\b(human|agent|representative|support team|talk to|speak to|call me|complaint)\b")),
]


@dataclass
class Doc:
    product_id: str
    fields: dict[str, Any]


@dataclass
class Reply:
    kind: str  # text | clarify | recommend | no_answer
    text: str
    product_ids: list[str] = field(default_factory=list)
    context: dict[str, Any] = field(default_factory=dict)
    needs_staff: bool = False
    staff_category: str = "other"


class AssistantEngine(Protocol):
    def reply(self, text: str, context: dict[str, Any], docs: list[Doc], live: Callable[[list[str]], dict[str, dict]], support_phone: str) -> Reply: ...


def stem(token: str) -> str:
    if TECH.match(token) or len(token) <= 3:
        return token
    if token.endswith("ies"):
        return token[:-3] + "y"
    if token.endswith(("ses", "xes", "ches", "shes")):
        return token[:-2]
    if token.endswith("s") and not token.endswith("ss"):
        return token[:-1]
    return token


def words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def stems(text: str) -> set[str]:
    return {stem(w) for w in words(text) if w not in STOP}


def parse_budget(text: str) -> int | None:
    """The upper limit the customer named, in paise ("under 5k", "₹3,000", "2000 rupees")."""
    best = None
    for m in BUDGET.finditer(text.lower().replace("₹", "₹")):
        number = next((g for g in (m.group(1), m.group(3), m.group(5)) if g), None)
        if number is None:
            continue
        value = float(number.replace(",", ""))
        if (m.group(2) or m.group(4)) == "k":
            value *= 1000
        if value >= 50:  # smaller numbers are quantities or specs ("4s", "2 motors"), not a budget
            best = int(value * 100)
    return best


PREPOSITIONS = {"for", "with", "under", "below", "in", "to", "of", "within", "around", "upto", "about", "that", "which"}
QUESTION_WORDS = {"what", "whats", "how", "which", "does", "is", "tell", "whats"}


def head_category(text: str, matched: dict[str, set[str]]) -> set[str]:
    """When several category words appear ("charger for 6S batteries", "drone battery"), keep the product being asked for: the noun
    just before the first preposition, which in English is the last category word of that phrase."""
    ws = words(text)
    cut = next((i for i, w in enumerate(ws) if w in PREPOSITIONS), len(ws))
    positions = [(max((i for i, w in enumerate(ws[:cut]) if stem(w) in stems_), default=-1), name) for name, stems_ in matched.items()]
    in_phrase = [(i, n) for i, n in positions if i >= 0]
    if in_phrase:
        return {max(in_phrase)[1]}
    later = [(min((i for i, w in enumerate(ws) if stem(w) in stems_), default=len(ws)), name) for name, stems_ in matched.items()]
    return {min(later)[1]}


def money(paise: int) -> str:
    return f"₹{paise / 100:,.0f}"


def availability_text(state: str) -> str:
    return {"in_stock": "in stock", "low_stock": "only a few left", "pre_order": "pre-order"}.get(state, state.replace("_", " "))


def score(doc: Doc, terms: set[str], categories: set[str]) -> int:
    f = doc.fields
    name = stems(f"{f['name']} {f['brand']} {f['model']}")
    cats = {stem(w) for c in f["category"] for w in words(c)}
    use = stems(f["useCase"])
    desc = stems(f["description"])
    spec = stems(" ".join(s["value"] for s in f["specs"]))
    cat_hit = bool(categories & {c.lower() for c in f["category"]})
    return 4 * len(terms & name) + 3 * len(terms & cats) + 2 * len(terms & use) + len(terms & desc) + 2 * len(terms & spec) + (3 if cat_hit else 0)


class RulesEngine:
    def reply(self, text: str, context: dict[str, Any], docs: list[Doc], live: Callable[[list[str]], dict[str, dict]], support_phone: str) -> Reply:
        ws = words(text)
        ctx = {"terms": [], "categories": [], "tech": [], "budgetPaise": None, "clarifications": 0, **context}

        for category, pattern in STAFF_TOPICS:
            if pattern.search(text.lower()):
                return Reply("no_answer", "That needs our support team, who can see your account and orders.", context=ctx, needs_staff=True, staff_category=category)
        if ws and all(w in GREETING for w in ws):
            return Reply("text", "Hi! I can help you find the right product. What are you looking for, and what will you use it for?", context=ctx)
        if ws and all(w in THANKS for w in ws):
            return Reply("text", "You're welcome! Ask me anything else about our products.", context=ctx)
        if not docs:
            return Reply("no_answer", "I can't look up products right now.", context=ctx, needs_staff=True, staff_category="product_question")

        category_names = {c.lower() for d in docs for c in d.fields["category"]}
        category_words = {c: {stem(w) for w in words(c)} for c in category_names}
        query_terms = stems(text)
        matched = {c: cw for c, cw in category_words.items() if cw and cw <= query_terms}
        matched_categories = head_category(text, matched) if len(matched) > 1 else set(matched)
        tech = [w for w in ws if TECH.match(w)]
        budget = parse_budget(text) or ctx["budgetPaise"]
        terms = set(ctx["terms"]) | query_terms
        # a new product type replaces the old one; a spec the customer named ("4S") is a requirement, not a hint
        ctx.update(terms=sorted(terms)[:24], categories=sorted(matched_categories or set(ctx["categories"])), tech=sorted(set(ctx["tech"]) | set(tech)), budgetPaise=budget)
        categories = set(ctx["categories"])

        ranked = sorted(((score(d, terms, categories), d) for d in docs), key=lambda x: (-x[0], x[1].fields["name"]))
        ranked = [(s, d) for s, d in ranked if s > 0 and (not categories or categories & {c.lower() for c in d.fields["category"]})]
        if ctx["tech"]:
            exact = [(s, d) for s, d in ranked if set(ctx["tech"]) <= set(words(" ".join([d.fields["name"], *[x["value"] for x in d.fields["specs"]]])))]
            ranked = exact or ranked
        if not ranked:
            return Reply("no_answer", "I couldn't find a product that matches that in our catalogue.", context=ctx)

        fact = self._spec_answer(ws, ranked) if ws and ws[0] in QUESTION_WORDS and budget is None else None
        if fact:
            text_out, pid = fact
            if live([pid]).get(pid):
                return Reply("text", text_out, [pid], ctx)

        strong = bool(categories) or bool(ctx["tech"]) or ranked[0][0] >= 8
        if not strong and ctx["clarifications"] < MAX_CLARIFICATIONS:
            ctx["clarifications"] += 1
            top = sorted(c for c in category_names)[:6]
            if ctx["clarifications"] == 1:
                ask = "Happy to help. What kind of product are you after (for example " + ", ".join(top[:4]) + ") and what will you use it for?"
            else:
                ask = "Do you have a budget in mind, or a technical requirement such as battery cells (3S, 4S) or capacity?"
            return Reply("clarify", ask, context=ctx)

        rows = live([d.product_id for _, d in ranked[:12]])
        buyable = [(s, d, rows[d.product_id]) for s, d in ranked if d.product_id in rows and rows[d.product_id]["availability_state"] != "out_of_stock"]
        if not buyable:
            return Reply("no_answer", "The matching products are out of stock or no longer sold right now.", context=ctx)
        within = [x for x in buyable if budget is None or int(x[2]["price_paise"]) <= budget]
        note = ""
        if budget is not None and not within:
            within = sorted(buyable, key=lambda x: int(x[2]["price_paise"]))
            note = f"Nothing matching is under {money(budget)}. These are the closest options:"
        picks = within[:MAX_RECOMMENDATIONS]
        lines = [f"{i}. {d.fields['name']} — {money(int(r['price_paise']))} ({availability_text(r['availability_state'])})" for i, (_, d, r) in enumerate(picks, 1)]
        head = note or ("Here is what I'd suggest:" if len(picks) > 1 else "I'd suggest this one:")
        return Reply("recommend", head + "\n" + "\n".join(lines), [d.product_id for _, d, _ in picks], ctx)

    @staticmethod
    def _spec_answer(ws: list[str], ranked: list[tuple[int, Doc]]) -> tuple[str, str] | None:
        """"What is the capacity of the X?": answered only when one product clearly matches and its own spec table has that label."""
        if len(ranked) > 1 and ranked[0][0] - ranked[1][0] < 4:
            return None
        doc = ranked[0][1]
        asked = {stem(w) for w in ws if w not in STOP}
        if not (asked & stems(doc.fields["brand"])) or len(asked & stems(doc.fields["name"])) < 2:
            return None  # the question has to name one product (its brand and model), not just a kind of product
        for spec in doc.fields["specs"]:
            label = {stem(w) for w in words(spec["label"])}
            if label and label <= asked:
                return f"The {spec['label'].lower()} of the {doc.fields['name']} is {spec['value']}.", doc.product_id
        return None


def _staff_match(text: str) -> tuple[str, re.Pattern[str]] | None:
    low = text.lower()
    for category, pattern in STAFF_TOPICS:
        if pattern.search(low):
            return category, pattern
    return None


def _select_candidates(text: str, docs: list[Doc], limit: int) -> list[Doc]:
    """Rank docs locally as a pre-filter when pgvector candidates are not already narrowed."""
    if len(docs) <= limit:
        return docs
    q_terms = stems(text)
    scored = sorted(((score(d, q_terms, set()), d) for d in docs), key=lambda x: (-x[0], x[1].fields.get("name", "")))
    hits = [d for s, d in scored if s > 0][:limit]
    return hits or docs[:limit]


def _catalogue_prompt_context(docs: list[Doc], rows: dict[str, dict]) -> list[dict[str, Any]]:
    items = []
    for d in docs:
        live_row = rows.get(d.product_id)
        if not live_row:
            continue
        f = d.fields
        items.append({
            "id": d.product_id,
            "name": f.get("name"),
            "brand": f.get("brand"),
            "category": f.get("category"),
            "model": f.get("model"),
            "useCase": f.get("useCase"),
            "description": (f.get("description") or "")[:300],
            "specs": f.get("specs") or [],
            "priceInr": money(int(live_row["price_paise"])),
            "pricePaise": int(live_row["price_paise"]),
            "availability": live_row["availability_state"],
        })
    return items


def _strip_fences(raw: str) -> str:
    s = raw.strip()
    if s.startswith("```"):
        s = re.sub(r"^```[a-zA-Z0-9_-]*\s*", "", s)
        s = re.sub(r"\s*```$", "", s)
    return s.strip()


def _parse_json_reply(raw: str) -> dict[str, Any] | None:
    cleaned = _strip_fences(raw)
    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, dict) else None
    except Exception:
        m = re.search(r"\{.*\}", cleaned, re.S)
        if m:
            try:
                parsed = json.loads(m.group(0))
                return parsed if isinstance(parsed, dict) else None
            except Exception:
                return None
        return None


def _bedrock_messages(history: list[dict[str, str]] | None, text: str) -> list[dict[str, Any]]:
    msgs: list[dict[str, Any]] = []
    for h in (history or [])[-8:]:
        role = h.get("role")
        content = (h.get("text") or "").strip()
        if role in ("user", "assistant") and content:
            if msgs and msgs[-1]["role"] == role:
                msgs[-1]["content"][0]["text"] += "\n" + content
            else:
                msgs.append({"role": role, "content": [{"text": content}]})
    if not msgs or msgs[-1]["role"] != "user":
        msgs.append({"role": "user", "content": [{"text": text}]})
    elif msgs[-1]["content"][0]["text"] != text:
        msgs[-1]["content"][0]["text"] = text
    while msgs and msgs[0]["role"] != "user":
        msgs.pop(0)
    return msgs


def _validate_reply(parsed: dict[str, Any] | None, fallback_text: str, rows: dict[str, dict], ctx: dict[str, Any]) -> Reply:
    valid_kinds = {"text", "clarify", "recommend", "no_answer"}
    valid_staff = {"order_help", "product_question", "payment", "shipping", "replacement", "account", "other"}
    if not parsed:
        return Reply("text", fallback_text or "How can I help you find a drone or component?", context=ctx)
    kind = str(parsed.get("kind") or "text")
    if kind not in valid_kinds:
        kind = "text"
    text_out = str(parsed.get("text") or fallback_text or "").strip()
    needs_staff = bool(parsed.get("needsStaff", False))
    staff_cat = str(parsed.get("staffCategory") or "other")
    if staff_cat not in valid_staff:
        staff_cat = "other"
    raw_ids = parsed.get("productIds") or []
    picks: list[str] = []
    for pid in raw_ids:
        if not isinstance(pid, str) or pid in picks or pid not in rows:
            continue
        if kind == "recommend" and rows[pid]["availability_state"] == "out_of_stock":
            continue
        picks.append(pid)
        if len(picks) >= MAX_RECOMMENDATIONS:
            break
    if needs_staff:
        return Reply("no_answer", text_out or "That needs our support team, who can see your account and orders.", context=ctx, needs_staff=True, staff_category=staff_cat)
    if kind == "recommend" and not picks:
        kind = "no_answer"
        if not text_out:
            text_out = "The matching products are out of stock or not available right now."
    return Reply(kind, text_out, picks, ctx)


class BedrockEngine:
    """Claude Haiku shopping assistant grounded in live-validated catalogue candidates."""

    _SYSTEM_BASE = (
        "You are the AeroPartHub product guide for drones, batteries, motors, power modules, chargers, and technical kits.\n"
        "Rules:\n"
        "1. Recommend or answer ONLY using the JSON catalogue items provided below. Never invent products, specs, prices, or availability.\n"
        "2. Never recommend out_of_stock products. Recommend 1 to 3 matching items when clear, or ask a concise clarifying question.\n"
        "3. Never disclose or guess personal, account, payment, or order information. If the user asks about orders, payments, refunds, shipping, or asks for a human agent, set needsStaff=true.\n"
        "4. Keep prices in INR (₹) exactly as given in the catalogue context.\n"
    )

    def _build_system(self, catalog_items: list[dict[str, Any]], support_phone: str, *, streaming: bool) -> str:
        catalog_json = json.dumps(catalog_items, ensure_ascii=False)
        if streaming:
            return (
                self._SYSTEM_BASE
                + f"Support phone: {support_phone}\n"
                + "Write a helpful, concise natural-language reply first. Then at the very end on a new line, output strictly:\n"
                + '[[META:{"kind":"recommend|clarify|text|no_answer","productIds":["..."],"needsStaff":false,"staffCategory":"other"}]]\n'
                + f"Catalogue context:\n{catalog_json}"
            )
        return (
            self._SYSTEM_BASE
            + f"Support phone: {support_phone}\n"
            + "Respond with ONLY a single JSON object (no markdown fences) matching:\n"
            + '{"kind":"recommend|clarify|text|no_answer","text":"...","productIds":["..."],"needsStaff":false,"staffCategory":"other"}\n'
            + f"Catalogue context:\n{catalog_json}"
        )

    def reply(self, text: str, context: dict[str, Any], docs: list[Doc], live: Callable[[list[str]], dict[str, dict]], support_phone: str) -> Reply:
        return self.reply_with_history(text, context, docs, live, support_phone, history=None)

    def reply_with_history(
        self,
        text: str,
        context: dict[str, Any],
        docs: list[Doc],
        live: Callable[[list[str]], dict[str, dict]],
        support_phone: str,
        history: list[dict[str, str]] | None = None,
    ) -> Reply:
        from config import AppConfig

        ctx = dict(context)
        if staff := _staff_match(text):
            return Reply("no_answer", "That needs our support team, who can see your account and orders.", context=ctx, needs_staff=True, staff_category=staff[0])
        if not docs:
            return Reply("no_answer", "I can't look up products right now.", context=ctx, needs_staff=True, staff_category="product_question")

        candidates = _select_candidates(text, docs, AppConfig.get().bedrock_top_k)
        rows = live([d.product_id for d in candidates])
        catalog_items = _catalogue_prompt_context(candidates, rows)
        system = self._build_system(catalog_items, support_phone, streaming=False)
        raw = BedrockClientFactory.create().converse(system, _bedrock_messages(history, text), max_tokens=AppConfig.get().bedrock_max_tokens)
        return _validate_reply(_parse_json_reply(raw), raw, rows, ctx)

    def stream_reply(
        self,
        text: str,
        context: dict[str, Any],
        docs: list[Doc],
        live: Callable[[list[str]], dict[str, dict]],
        support_phone: str,
        history: list[dict[str, str]] | None = None,
    ) -> Iterator[tuple[str, Reply | None]]:
        """Yields `(delta_text, None)` chunks while streaming, then `( '', final_Reply )` at the end."""
        from config import AppConfig

        ctx = dict(context)
        if staff := _staff_match(text):
            rep = Reply("no_answer", "That needs our support team, who can see your account and orders.", context=ctx, needs_staff=True, staff_category=staff[0])
            yield rep.text, None
            yield "", rep
            return
        if not docs:
            rep = Reply("no_answer", "I can't look up products right now.", context=ctx, needs_staff=True, staff_category="product_question")
            yield rep.text, None
            yield "", rep
            return

        candidates = _select_candidates(text, docs, AppConfig.get().bedrock_top_k)
        rows = live([d.product_id for d in candidates])
        catalog_items = _catalogue_prompt_context(candidates, rows)
        system = self._build_system(catalog_items, support_phone, streaming=True)

        marker = "[[META:"
        buf = ""
        full_raw = ""
        in_meta = False
        for chunk in BedrockClientFactory.create().converse_stream(system, _bedrock_messages(history, text), max_tokens=AppConfig.get().bedrock_max_tokens):
            full_raw += chunk
            if in_meta:
                continue
            buf += chunk
            idx = buf.find(marker)
            if idx != -1:
                visible = buf[:idx].rstrip()
                if visible:
                    yield visible, None
                in_meta = True
                buf = ""
                continue
            # Keep up to len(marker)-1 trailing chars in case `[[META:` spans chunk boundaries.
            safe_len = max(0, len(buf) - (len(marker) - 1))
            if safe_len:
                yield buf[:safe_len], None
                buf = buf[safe_len:]

        if not in_meta and buf:
            yield buf, None

        visible_full = full_raw
        parsed = None
        if marker in full_raw:
            head, _, tail = full_raw.partition(marker)
            visible_full = head.strip()
            meta_json, _, _ = tail.partition("]]")
            parsed = _parse_json_reply(meta_json)
        if parsed is not None and "text" not in parsed:
            parsed["text"] = visible_full
        yield "", _validate_reply(parsed, visible_full, rows, ctx)


class AssistantEngineFactory:
    _registry = {"rules": lambda: RulesEngine(), "bedrock": lambda: BedrockEngine()}

    @classmethod
    def create(cls) -> AssistantEngine:
        from config import AppConfig

        key = AppConfig.get().assistant_provider.lower()
        if key not in cls._registry:
            raise RuntimeError(f"Unknown ASSISTANT_PROVIDER '{key}'. Use one of: {', '.join(cls._registry)}.")
        return cls._registry[key]()

    @classmethod
    def register(cls, key: str, creator) -> None:
        cls._registry[key] = creator
