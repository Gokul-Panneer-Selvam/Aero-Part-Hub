"""Errors of the analytics package. Raise these; `utils/exception_handlers.py` turns them into the response envelope."""
from __future__ import annotations

from utils.exceptions import UnprocessableError


class ChartRequired(UnprocessableError):
    code = 'CHART_REQUIRED'
    message = 'Choose one chart for a CSV export, or export a PDF of all of them.'

class InvalidChart(UnprocessableError):
    code = 'INVALID_CHART'

class InvalidPeriod(UnprocessableError):
    code = 'INVALID_PERIOD'
    message = 'Use month, quarter, fy or custom.'
