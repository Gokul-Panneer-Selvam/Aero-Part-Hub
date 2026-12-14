"""Errors of the shipping package. Raise these; `utils/exception_handlers.py` turns them into the response envelope."""
from __future__ import annotations

from utils.exceptions import UnprocessableError


class InvalidPincode(UnprocessableError):
    code = 'INVALID_PINCODE'
    message = 'Enter a valid 6-digit PIN code.'
