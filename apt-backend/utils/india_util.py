"""India-specific validation: GST state codes, PIN codes, phone numbers, GSTIN (with checksum)."""
from __future__ import annotations

import re

GST_STATES: dict[str, str] = {
    "Jammu and Kashmir": "01", "Himachal Pradesh": "02", "Punjab": "03", "Chandigarh": "04", "Uttarakhand": "05", "Haryana": "06", "Delhi": "07",
    "Rajasthan": "08", "Uttar Pradesh": "09", "Bihar": "10", "Sikkim": "11", "Arunachal Pradesh": "12", "Nagaland": "13", "Manipur": "14",
    "Mizoram": "15", "Tripura": "16", "Meghalaya": "17", "Assam": "18", "West Bengal": "19", "Jharkhand": "20", "Odisha": "21", "Chhattisgarh": "22",
    "Madhya Pradesh": "23", "Gujarat": "24", "Dadra and Nagar Haveli and Daman and Diu": "26", "Maharashtra": "27", "Karnataka": "29", "Goa": "30",
    "Lakshadweep": "31", "Kerala": "32", "Tamil Nadu": "33", "Puducherry": "34", "Andaman and Nicobar Islands": "35", "Telangana": "36",
    "Andhra Pradesh": "37", "Ladakh": "38",
}
_BY_LOWER = {k.lower(): (k, v) for k, v in GST_STATES.items()}
_CODES = set(GST_STATES.values())


def resolve_state(name: str) -> tuple[str, str] | None:
    """('Karnataka', '29') for any casing of a known state/UT name, else None."""
    return _BY_LOWER.get(" ".join(name.split()).lower())


PIN_RE = re.compile(r"^[1-9][0-9]{5}$")
PHONE_RE = re.compile(r"^\+?[0-9]{10,13}$")


def normalise_phone(raw: str) -> str | None:
    digits = re.sub(r"[\s\-()]", "", raw or "")
    if not PHONE_RE.match(digits):
        return None
    if digits.startswith("+"):
        return digits
    return "+91" + digits[-10:] if len(digits) in (10, 11, 12) and digits[-10:][0] in "6789" else None


_ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
GSTIN_RE = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")


def gstin_checksum(first14: str) -> str:
    total = 0
    for i, ch in enumerate(first14):
        product = _ALPHABET.index(ch) * (1 if i % 2 == 0 else 2)
        total += product // 36 + product % 36
    return _ALPHABET[(36 - total % 36) % 36]


def is_valid_gstin(gstin: str) -> bool:
    """15 chars: state code · PAN · entity · 'Z' · checksum (FR-028)."""
    g = (gstin or "").strip().upper()
    return bool(GSTIN_RE.match(g)) and g[:2] in _CODES and gstin_checksum(g[:14]) == g[14]
