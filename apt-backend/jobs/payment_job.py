"""Payment jobs."""
from __future__ import annotations

import argparse

from jobs.base_job import Job


class ReconcilePaymentsJob(Job):
    name = "reconcile-payments"
    help = "ask the payment provider about attempts whose webhook never arrived"
    schedule = "every 2 minutes"

    def run(self, args: argparse.Namespace) -> str:
        from modules.payment.payment_service import run_reconcile_open

        return f"updated {run_reconcile_open()} payment(s)"
