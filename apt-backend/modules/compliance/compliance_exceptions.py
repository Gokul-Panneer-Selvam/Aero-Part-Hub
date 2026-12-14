"""Errors of the compliance package. Raise these; `utils/exception_handlers.py` turns them into the response envelope."""
from __future__ import annotations

from utils.exceptions import ConflictError, NotFoundError, UnprocessableError


class InvalidReviewDate(UnprocessableError):
    code = 'INVALID_REVIEW_DATE'
    message = 'The review date cannot be in the future.'

class NoDraftToPublish(ConflictError):
    code = 'NO_DRAFT'
    message = 'Write a draft before publishing.'

class OpenObligations(ConflictError):
    code = 'OPEN_OBLIGATIONS'
    message = 'Finish the open orders, replacements and tickets first, then erase the account.'

class PolicyNotFound(NotFoundError):
    code = 'POLICY_NOT_FOUND'
    message = 'There is no such policy page.'

class PolicyNotPublished(NotFoundError):
    code = 'POLICY_NOT_PUBLISHED'
    message = 'This policy page is not available yet.'

class PolicyVersionNotFound(NotFoundError):
    code = 'POLICY_VERSION_NOT_FOUND'
    message = 'No such version.'

class RequestClosed(ConflictError):
    code = 'REQUEST_CLOSED'
    message = 'This request is already closed.'

class RequestNotFound(NotFoundError):
    code = 'REQUEST_NOT_FOUND'
    message = 'Privacy request not found.'

class RequestOpen(ConflictError):
    code = 'REQUEST_OPEN'
    message = 'You already have an erasure request in progress.'

class UnknownCategory(UnprocessableError):
    code = 'UNKNOWN_CATEGORY'
    message = 'Some categories do not exist.'


CONSTRAINT_ERRORS = {"uq_privacy_one_open": (RequestOpen, None)}
