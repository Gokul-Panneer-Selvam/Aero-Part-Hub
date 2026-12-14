"""Errors of the mobile package. Raise these; `utils/exception_handlers.py` turns them into the response envelope."""
from __future__ import annotations

from utils.exceptions import AppException, ServiceUnavailableError, UnprocessableError


class InvalidAppSettings(UnprocessableError):
    code = 'INVALID_APP_SETTINGS'
    message = 'Please correct the app settings.'


class MaintenanceMode(ServiceUnavailableError):
    code = "MAINTENANCE"
    message = "The shop is down for maintenance."


class AppUpdateRequired(AppException):
    status_code = 426
    code = "APP_UPDATE_REQUIRED"
    message = "Please update the AeroPartHub app to continue."
