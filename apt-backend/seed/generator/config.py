"""Profiles, run configuration, stable identifiers and seeded randomness."""
from __future__ import annotations

import hashlib
import random
from dataclasses import asdict, dataclass
from datetime import date, datetime, time, timedelta, timezone

from utils.id_util import PREFIXES

GENERATOR_VERSION = "1.1.0"  # bump whenever the same configuration would produce different data
NAMESPACE = "aeroparthub-seed"
SEED_MARK = "_sd0"  # in every generated id. A ULID starts with a digit and has no "_", so no application id can contain it
EMAIL_DOMAIN = "seed.example.com"  # reserved for documentation: mail to it can never reach a person
MANIFEST_KEY = "seed.manifest"  # site_settings row recording which dataset is loaded
IMAGE_PREFIX = "seed"  # object-storage folder owned by the generator
HISTORY_DAYS = 365


@dataclass(frozen=True)
class Profile:
    name: str
    categories: int
    subcategories: int
    brands: int
    products: int
    customers: int
    orders: int
    reviews: int
    coupons: int


PROFILES = {
    "minimal": Profile("minimal", 5, 10, 5, 25, 10, 20, 25, 5),
    "standard": Profile("standard", 15, 40, 25, 500, 200, 1000, 2000, 25),
    "stress": Profile("stress", 30, 100, 100, 50_000, 10_000, 100_000, 200_000, 100),
}
DEFAULT_PROFILE = "standard"
DEFAULT_RANDOM_SEED = 42


@dataclass(frozen=True)
class SeedConfig:
    profile: Profile
    random_seed: int
    reference_date: date

    @property
    def now(self) -> datetime:
        """The dataset's "now": noon IST on the reference date. No generated event happens after it."""
        return datetime.combine(self.reference_date, time(6, 30), tzinfo=timezone.utc)

    @property
    def window_start(self) -> datetime:
        return self.now - timedelta(days=HISTORY_DAYS)

    def rng(self, label: str) -> random.Random:
        return random.Random(f"{self.random_seed}:{GENERATOR_VERSION}:{label}")

    def manifest(self) -> dict:
        return {"generatorVersion": GENERATOR_VERSION, "profile": self.profile.name, "randomSeed": self.random_seed, "referenceDate": self.reference_date.isoformat(), "counts": asdict(self.profile)}


def sid(kind: str, *key: object) -> str:
    """Stable id: the same kind and key give the same id on every run."""
    digest = hashlib.sha1(f"{NAMESPACE}:{kind}:{':'.join(map(str, key))}".encode()).hexdigest()[:23]
    return f"{PREFIXES[kind]}{SEED_MARK}{digest}"


def like_seed(column):
    """SQL condition: the column holds a generated id."""
    return column.like("%\\_sd0%", escape="\\")
