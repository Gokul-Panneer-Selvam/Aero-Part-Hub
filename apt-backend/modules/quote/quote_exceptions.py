"""Errors of the quote package. Raise these; `utils/exception_handlers.py` turns them into the response envelope."""
from __future__ import annotations

from utils.exceptions import ConflictError, NotFoundError, UnprocessableError


class InvalidValidity(UnprocessableError):
    code = 'INVALID_VALIDITY'
    message = 'The quote must be valid until a future date.'

class QuoteClosed(ConflictError):
    code = 'QUOTE_CLOSED'
    message = 'This request is closed.'

class QuoteNotFound(NotFoundError):
    code = 'QUOTE_NOT_FOUND'
    message = 'Quote request not found.'
