"""Marketing jobs."""
from __future__ import annotations

import argparse

from jobs.base_job import Job


class DetectAbandonedJob(Job):
    name = "detect-abandoned"
    help = "flag idle carts"
    schedule = "every 15 minutes"

    def run(self, args: argparse.Namespace) -> str:
        from modules.marketing.marketing_abandoned_service import detect_abandoned_carts

        return f"flagged {detect_abandoned_carts()} cart(s)"
