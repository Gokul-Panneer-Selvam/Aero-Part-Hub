"""Notification jobs."""
from __future__ import annotations

import argparse

from config import AppConfig
from jobs.base_job import Job


class SendNotificationsJob(Job):
    name = "send-notifications"
    help = "deliver queued notifications that are due, retrying failures with backoff"
    schedule = "every minute"

    def run(self, args: argparse.Namespace) -> str:
        from modules.notification.notification_service import dispatch_pending

        return f"sent {dispatch_pending(AppConfig.get().notification_dispatch_batch)} notification(s)"


class SendBroadcastsJob(Job):
    name = "send-broadcasts"
    help = "start scheduled offer broadcasts that are due"
    schedule = "every minute"

    def run(self, args: argparse.Namespace) -> str:
        from modules.notification.notification_broadcast_service import dispatch_all, send_due_broadcasts

        started = send_due_broadcasts()
        return f"started {started} broadcast(s); sent {dispatch_all()} notification(s)"


class PurgeNotificationsJob(Job):
    name = "purge-notifications"
    help = "delete old delivered notifications"
    schedule = "daily"

    def run(self, args: argparse.Namespace) -> str:
        from modules.notification.notification_service import purge_old_notifications

        return f"deleted {purge_old_notifications()} notification(s)"
