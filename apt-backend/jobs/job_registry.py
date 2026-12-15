"""Every command the CLI offers. To add a job: write a `Job` subclass in the module's job file and list it here."""
from __future__ import annotations

from jobs.assistant_job import RunKnowledgeSyncJob
from jobs.auth_job import CreateOwnerJob
from jobs.base_job import Job
from jobs.dev_job import MarkPaidJob
from jobs.marketing_job import DetectAbandonedJob
from jobs.notification_job import PurgeNotificationsJob, SendBroadcastsJob, SendNotificationsJob
from jobs.order_job import ExpireUnpaidJob, RefreshSalesStatsJob
from jobs.payment_job import ReconcilePaymentsJob
from jobs.seed_job import SeedJob
from jobs.shipping_job import PollShipmentsJob

JOBS: list[Job] = [
    CreateOwnerJob(), ExpireUnpaidJob(), SendNotificationsJob(), SendBroadcastsJob(), ReconcilePaymentsJob(), RunKnowledgeSyncJob(),
    DetectAbandonedJob(), PollShipmentsJob(), RefreshSalesStatsJob(), PurgeNotificationsJob(), MarkPaidJob(), SeedJob(),
]


def by_name() -> dict[str, Job]:
    return {j.name: j for j in JOBS}


def schedule_table() -> str:
    """One line per job with its suggested schedule (for docs and for setting up cron / Task Scheduler)."""
    return "\n".join(f"{j.name:<22} {j.schedule:<18} {j.help}" for j in JOBS)
