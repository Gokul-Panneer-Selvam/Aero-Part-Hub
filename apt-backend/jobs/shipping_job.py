"""Shipping jobs."""
from __future__ import annotations

import argparse

from jobs.base_job import Job


class PollShipmentsJob(Job):
    name = "poll-shipments"
    help = "pull tracking scans from the courier for open shipments"
    schedule = "every 30 minutes"

    def run(self, args: argparse.Namespace) -> str:
        from modules.shipping.shipping_tracking_service import poll_open_shipments

        return f"recorded {poll_open_shipments()} new scan(s)"
