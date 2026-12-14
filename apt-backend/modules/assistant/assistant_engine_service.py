"""The shopping assistant (FR-053, FR-054). `RulesEngine` answers only from the knowledge snapshot and live price and stock: it
looks products up, it never writes free text about them, so it cannot invent a product, spec or availability. It asks up to two
clarifying questions, then recommends 1-3 products; anything it cannot answer, or anything that needs a person, becomes a handoff.

A language-model engine would be another adapter behind `AssistantEngine` (provider, privacy, safety and evaluation are open
decisions in the backend requirements). It would still be given only this snapshot and the same live validation.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Callable, Protocol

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
    ("shipping", re.compile(r"\b(courier|dtdc|not delivered|late delivery|delayed|awb)\b")),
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


class AssistantEngineFactory:
    _registry = {"rules": lambda: RulesEngine()}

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
