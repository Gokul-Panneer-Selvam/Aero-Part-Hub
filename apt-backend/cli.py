"""Operational commands. Run `python -m cli --help` for the list; `python -m cli schedule` prints how often each job should run.

    python -m cli create-owner --email owner@aeroparthub.co --name "Full Name"

The jobs themselves live in `jobs/`, one file per module.
"""
from __future__ import annotations

import argparse
import logging
import sys
import time

from clients.db_client import Database
from jobs.auth_job import create_owner  # noqa: F401  (kept importable from here)
from jobs.dev_job import mark_paid  # noqa: F401
from jobs.job_registry import JOBS, by_name, schedule_table
import uuid

from utils.logger_util import get_logger, request_id_var

log = get_logger("cli")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="python -m cli")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for job in JOBS:
        job.add_arguments(sub.add_parser(job.name, help=f"{job.help} (run {job.schedule})" if job.schedule != "on demand" else job.help))
    sub.add_parser("schedule", help="print how often each job should be run")
    args = ap.parse_args(argv)
    if args.cmd == "schedule":
        print(schedule_table())
        return
    run_id = f"run_{uuid.uuid4().hex[:20]}"  # one id per job run, on every log line it writes and sent to providers like a request id
    request_id_var.set(run_id)
    log.info("job %s started", args.cmd, extra={"job": args.cmd})
    started = time.monotonic()
    try:
        result = by_name()[args.cmd].run(args)
    except SystemExit:
        raise
    except Exception:
        log.exception("job %s failed", args.cmd)
        raise
    finally:
        Database.get_instance().close()
    print(result)
    log.info("job %s finished in %.1fs: %s", args.cmd, time.monotonic() - started, result)


if __name__ == "__main__":
    main(sys.argv[1:])
