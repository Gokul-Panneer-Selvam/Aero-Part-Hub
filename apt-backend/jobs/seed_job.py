"""`python -m cli seed`: synthetic data for development, testing and authorised staging."""
from __future__ import annotations

import argparse
from datetime import date

from jobs.base_job import Job


class SeedJob(Job):
    name = "seed"
    help = "DEVELOPMENT/TEST/STAGING ONLY: load, check or remove synthetic sample data"

    def add_arguments(self, parser: argparse.ArgumentParser) -> None:
        parser.add_argument("--profile", choices=("minimal", "standard", "stress"), help="dataset size (default: the loaded one, else standard); stress runs only when named here")
        parser.add_argument("--random-seed", type=int, help="default: that of the loaded dataset, else 42")
        parser.add_argument("--reference-date", type=date.fromisoformat, help="the dataset's 'today', YYYY-MM-DD (default: today, or that of the loaded dataset)")
        mode = parser.add_mutually_exclusive_group()
        mode.add_argument("--dry-run", action="store_true", help="report what would be generated; write nothing")
        mode.add_argument("--validate", action="store_true", help="check the loaded dataset; write nothing")
        mode.add_argument("--reset", action="store_true", help="remove seeded records only; needs --confirm-target")
        parser.add_argument("--confirm-target", metavar="DATABASE", help="the database name, typed to confirm a reset, a staging or a remote target")
        parser.add_argument("--purge-dependents", action="store_true", help="with --reset: also remove orders, tickets and deals you created that use seeded data")
        parser.add_argument("--allow-r2-upload", action="store_true", help="allow images to be written to the configured R2 bucket")

    def run(self, args: argparse.Namespace) -> str:
        from seed.generator import runner
        from seed.generator.reset import ResetBlocked

        try:
            if args.reset:
                report = runner.run_reset(confirm_target=args.confirm_target, purge_dependents=args.purge_dependents, allow_r2_upload=args.allow_r2_upload)
            elif args.validate:
                report = runner.run_validate(confirm_target=args.confirm_target)
            else:
                report = runner.run(profile=args.profile, random_seed=args.random_seed, reference_date=args.reference_date, dry_run=args.dry_run,
                                    confirm_target=args.confirm_target, allow_r2_upload=args.allow_r2_upload)
        except (runner.SeedRefused, runner.SeedError, ResetBlocked) as exc:
            raise SystemExit(f"seed: {exc}") from None
        # the report is printed here, not returned: the CLI logs what a job returns, and the report can carry a password
        print(report.text())
        if not report.ok:
            raise SystemExit("seed: validation failed")
        return f"seed {report.action} ok: {sum(report.inserted.values())} inserted, {sum(report.removed.values())} removed in {report.seconds:.1f}s"
