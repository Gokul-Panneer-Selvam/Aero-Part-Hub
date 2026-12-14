"""Spec value parsing and search-text construction."""
from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

_NUM = re.compile(r"^\s*(-?\d[\d,]*(?:\.\d+)?)")


def parse_numeric(value: str) -> Decimal | None:
    """'1500mAh' -> 1500, '1,750KV' -> 1750, '45A continuous' -> 45, 'Beginner' -> None."""
    m = _NUM.match(value or "")
    if not m:
        return None
    try:
        return Decimal(m.group(1).replace(",", ""))
    except InvalidOperation:
        return None


def build_search_text(
    *, name: str, brand: str, sku: str, model_number: str, mpn: str, category_names: list[str], specs: list[tuple[str, str]]
) -> str:
    """Lower-cased haystack for FR-001: name, brand, category, sku/model and technical specs (e.g. 'motor kv 1750kv')."""
    parts = [name, brand, sku, model_number, mpn, *category_names]
    for label, value in specs:
        parts.append(f"{label} {value}")
    return " ".join(p for p in parts if p).lower()
