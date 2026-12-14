"""Errors of the staff package. Raise these; `utils/exception_handlers.py` turns them into the response envelope."""
from __future__ import annotations

from utils.exceptions import EmailTaken, BadRequestError, ConflictError, NotFoundError, UnprocessableError


class AuditEventNotFound(NotFoundError):
    code = 'AUDIT_EVENT_NOT_FOUND'
    message = 'Event not found.'

class CannotDeactivateSelf(ConflictError):
    code = 'CANNOT_DEACTIVATE_SELF'
    message = 'You cannot deactivate your own account.'

class InvalidDate(BadRequestError):
    code = 'INVALID_DATE'

class InvalidRoles(UnprocessableError):
    code = 'INVALID_ROLES'
    message = 'Choose at least one valid role.'

class InvalidStaffEmail(UnprocessableError):
    code = 'INVALID_STAFF_EMAIL'
    message = 'Staff must use their AeroPartHub company email address.'

class InvalidState(ConflictError):
    code = 'INVALID_STATE'

class LastOwner(ConflictError):
    code = 'LAST_OWNER'
    message = 'At least one active Owner/Admin must remain.'

class NotActive(ConflictError):
    code = 'NOT_ACTIVE'
    message = 'Only active staff can have their password reset. Re-send the invitation instead.'

class NotInvited(ConflictError):
    code = 'NOT_INVITED'
    message = 'Only staff who have not set a password yet can be re-invited.'

class StaffNotFound(NotFoundError):
    code = 'STAFF_NOT_FOUND'
    message = 'Staff member not found.'


class StaffEmailTaken(EmailTaken):
    message = "A staff member with this email already exists."


CONSTRAINT_ERRORS = {"uq_staff_lower_email": (StaffEmailTaken, "email")}
