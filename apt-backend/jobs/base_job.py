"""Shape shared by every background or admin job: a command name, help text, a suggested schedule and a `run()` that returns one line of output."""
from __future__ import annotations

import argparse
from abc import ABC, abstractmethod


class Job(ABC):
    name: str = ""
    help: str = ""
    schedule: str = "on demand"  # a hint for whoever sets up the scheduler, e.g. "every minute"

    def add_arguments(self, parser: argparse.ArgumentParser) -> None:
        """Override to declare command-line options."""

    @abstractmethod
    def run(self, args: argparse.Namespace) -> str:
        """Do the work (the services open their own units of work) and return a one-line summary."""
