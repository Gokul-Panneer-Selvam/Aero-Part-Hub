"""Assistant jobs."""
from __future__ import annotations

import argparse

from jobs.base_job import Job


class RunKnowledgeSyncJob(Job):
    name = "run-knowledge-sync"
    help = "run queued assistant knowledge syncs and fail stuck ones"
    schedule = "every minute"

    def run(self, args: argparse.Namespace) -> str:
        from modules.assistant.assistant_knowledge_service import run_queued_jobs

        return f"ran {run_queued_jobs()} sync job(s)"
