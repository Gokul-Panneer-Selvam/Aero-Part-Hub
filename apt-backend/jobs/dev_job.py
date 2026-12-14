"""Development-only helpers. They refuse to run in production."""
from __future__ import annotations

import argparse

from clients.db_client import UnitOfWork
from config import AppConfig
from jobs.base_job import Job


def mark_paid(order_number: str) -> str:
    """Skips the payment provider entirely. Real payments are confirmed only by the provider."""
    if AppConfig.get().is_production:
        raise SystemExit("mark-paid is disabled in production.")
    from modules.order.order_service import OrderWorkflowService

    with UnitOfWork() as uow:
        order = OrderWorkflowService(uow).confirm_payment(order_number)
        return f"{order.order_number}: payment {order.payment_status}"


class MarkPaidJob(Job):
    name = "mark-paid"
    help = "DEVELOPMENT ONLY: mark an order paid without going through the payment provider"

    def add_arguments(self, parser: argparse.ArgumentParser) -> None:
        parser.add_argument("order_number")

    def run(self, args: argparse.Namespace) -> str:
        return mark_paid(args.order_number)
