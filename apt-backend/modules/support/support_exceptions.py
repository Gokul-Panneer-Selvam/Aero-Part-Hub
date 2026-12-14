"""Errors of the support package. Raise these; `utils/exception_handlers.py` turns them into the response envelope."""
from __future__ import annotations

from utils.exceptions import ConflictError, NotFoundError, UnprocessableError


class InvalidAssignee(UnprocessableError):
    code = 'INVALID_ASSIGNEE'
    message = 'Choose an active staff member who works on support tickets.'

class TicketNotFound(NotFoundError):
    code = 'TICKET_NOT_FOUND'
    message = 'Ticket not found.'

class TicketNotResolved(ConflictError):
    code = 'TICKET_NOT_RESOLVED'
    message = 'Only a resolved ticket can be reopened.'
