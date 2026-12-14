"""Errors of the assistant package. Raise these; `utils/exception_handlers.py` turns them into the response envelope."""
from __future__ import annotations

from utils.exceptions import ConflictError, NotFoundError, UnprocessableError


class CatalogueChanged(ConflictError):
    code = 'CATALOGUE_CHANGED'
    message = 'The catalogue changed since you reviewed it. Review the changes again.'

class ConversationFull(ConflictError):
    code = 'CONVERSATION_FULL'
    message = 'This conversation is too long. Please start a new one.'

class ConversationNotFound(NotFoundError):
    code = 'CONVERSATION_NOT_FOUND'
    message = 'Conversation not found.'

class InvalidFormat(UnprocessableError):
    code = 'INVALID_FORMAT'
    message = 'Use json or csv.'

class JobNotFailed(ConflictError):
    code = 'JOB_NOT_FAILED'
    message = 'Only a failed sync can be retried.'

class JobNotFound(NotFoundError):
    code = 'JOB_NOT_FOUND'
    message = 'Sync job not found.'

class MessageRequired(UnprocessableError):
    code = 'MESSAGE_REQUIRED'
    message = 'Type a message.'

class MessageTooLong(UnprocessableError):
    code = 'MESSAGE_TOO_LONG'

class NothingToSync(UnprocessableError):
    code = 'NOTHING_TO_SYNC'
    message = 'The assistant already has the latest product data.'

class SyncRunning(ConflictError):
    code = 'SYNC_RUNNING'
    message = 'A knowledge sync is already in progress.'


CONSTRAINT_ERRORS = {"uq_knowledge_one_active_job": (SyncRunning, None)}
