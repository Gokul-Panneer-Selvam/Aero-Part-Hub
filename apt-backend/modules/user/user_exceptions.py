"""Errors of the user package. Raise these; `utils/exception_handlers.py` turns them into the response envelope."""
from __future__ import annotations

from utils.exceptions import ConflictError, NotFoundError, UnprocessableError


class AddressLimit(ConflictError):
    code = 'ADDRESS_LIMIT'

class AddressNotFound(NotFoundError):
    code = 'ADDRESS_NOT_FOUND'
    message = 'Address not found.'

class InvalidAddress(UnprocessableError):
    code = 'INVALID_ADDRESS'
    message = 'Please correct the address.'

class InvalidPhone(UnprocessableError):
    code = 'INVALID_PHONE'
    message = 'Enter a valid phone number.'
