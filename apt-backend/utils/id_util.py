"""Prefixed ULID identifiers (prd_…, cat_…, brd_…) and slug helpers."""
from __future__ import annotations

import re
import unicodedata

from ulid import ULID

PREFIXES = {
    "product": "prd",
    "category": "cat",
    "spec_field": "spf",
    "brand": "brd",
    "media": "med",
    "deal": "dl",
    "review": "rev",
    "ledger": "led",
    "audit": "aud",
    "storefront": "sfv",
    "customer": "usr",
    "staff": "stf",
    "address": "adr",
    "session": "ses",
    "otp": "otc",
    "token": "tok",
    "notification": "ntf",
    "cart": "crt",
    "cart_item": "cli",
    "coupon": "cpn",
    "redemption": "rdm",
    "order": "ord",
    "order_line": "orl",
    "reservation": "res",
    "offer": "cof",
    "abandoned": "acr",
    "quote": "bqt",
    "quoteitem": "bqi",
    "reviewmedia": "rvm",
    "price_tier": "ptr",
    "policy": "pol",
    "privacy_request": "prq",
    "order_event": "ore",
    "order_note": "orn",
    "invoice": "inv",
    "shipment": "shp",
    "shipment_event": "she",
    "replacement": "rpl",
    "evidence": "evd",
    "file": "fil",
    "payment": "pay",
    "payment_event": "pev",
    "conversation": "cnv",
    "chat_message": "msg",
    "ticket": "tkt",
    "ticket_note": "tkn",
    "knowledge_job": "ksj",
    "knowledge_item": "ksi",
    "incoming": "inc",
    "stock_alert": "alt",
    "subscription": "bis",
    "product_import": "imp",
    "consent": "con",
    "device": "dev",
    "broadcast": "bro",
}


def new_id(kind: str) -> str:
    return f"{PREFIXES[kind]}_{str(ULID()).lower()}"


def slugify(value: str) -> str:
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    value = re.sub(r"[^a-zA-Z0-9]+", "-", value).strip("-").lower()
    return value or "item"
