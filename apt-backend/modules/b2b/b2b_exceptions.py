"""Errors of the b2b package. Raise these; `utils/exception_handlers.py` turns them into the response envelope."""
from __future__ import annotations

from utils.exceptions import UnprocessableError


class InvalidTiers(UnprocessableError):
    code = 'INVALID_TIERS'
    message = 'Please correct the price tiers.'


CONSTRAINT_ERRORS = {"uq_price_tiers_product_qty": (InvalidTiers, "tiers")}
