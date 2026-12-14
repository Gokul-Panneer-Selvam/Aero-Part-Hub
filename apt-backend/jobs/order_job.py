"""Order jobs."""
from __future__ import annotations

import argparse

from clients.db_client import UnitOfWork
from jobs.base_job import Job


class ExpireUnpaidJob(Job):
    name = "expire-unpaid"
    help = "cancel unpaid orders past their payment window and release their stock"
    schedule = "every minute"

    def run(self, args: argparse.Namespace) -> str:
        from modules.checkout.checkout_service import expire_unpaid_orders

        return f"expired {expire_unpaid_orders()} order(s)"


class RefreshSalesStatsJob(Job):
    name = "refresh-sales-stats"
    help = "recount 30-day units sold for Popular Products"
    schedule = "daily"

    def run(self, args: argparse.Namespace) -> str:
        from modules.order.order_service import refresh_sales_stats

        with UnitOfWork() as uow:
            return f"updated {refresh_sales_stats(uow.session)} product(s)"
