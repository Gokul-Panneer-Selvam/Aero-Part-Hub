"""Errors of the storefront package. Raise these; `utils/exception_handlers.py` turns them into the response envelope."""
from __future__ import annotations

from utils.exceptions import PreconditionFailedError, ConflictError, NotFoundError, UnprocessableError


class DraftChanged(ConflictError):
    code = 'DRAFT_CHANGED'
    message = 'The draft was edited after you loaded it. Review it again before applying.'

class InvalidContent(UnprocessableError):
    code = 'INVALID_CONTENT'
    message = "Hero content must be an object with a 'cards' list."

class UnknownStorefrontType(NotFoundError):
    code = 'UNKNOWN_STOREFRONT_TYPE'
    message = "Type must be 'hero' or 'home_categories'."


class DraftVersionMismatch(PreconditionFailedError):
    message = "The draft was changed by someone else. Reload and try again."
