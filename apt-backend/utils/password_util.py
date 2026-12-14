"""Password hashing (Argon2id) and the password strength policy (FR-020)."""
from __future__ import annotations

import re
from typing import Protocol

from argon2 import PasswordHasher as _Argon2
from argon2.exceptions import InvalidHashError, VerificationError

from config import AppConfig
from utils.exceptions import WeakPassword


class PasswordHasher(Protocol):
    def hash(self, plain: str) -> str: ...
    def verify(self, plain: str, hashed: str) -> bool: ...


class Argon2Hasher:
    def __init__(self, time_cost: int, memory_kib: int) -> None:
        self._h = _Argon2(time_cost=time_cost, memory_cost=memory_kib, parallelism=2)

    def hash(self, plain: str) -> str:
        return self._h.hash(plain)

    def verify(self, plain: str, hashed: str) -> bool:
        try:
            return self._h.verify(hashed, plain)
        except (VerificationError, InvalidHashError):
            return False


_hasher: Argon2Hasher | None = None
_dummy: str | None = None


def get_hasher() -> Argon2Hasher:
    global _hasher
    if _hasher is None:
        s = AppConfig.get()
        _hasher = Argon2Hasher(s.argon2_time_cost, s.argon2_memory_kib)
    return _hasher


def reset_hasher() -> None:
    global _hasher, _dummy
    _hasher = _dummy = None


def burn_verify(plain: str) -> None:
    """Verify against a dummy hash so unknown accounts take as long as known ones (timing-equalised login)."""
    global _dummy
    if _dummy is None:
        _dummy = get_hasher().hash("not-a-real-password")
    get_hasher().verify(plain, _dummy)


PASSWORD_RULES = "At least 8 characters with 1 uppercase letter, 1 digit and 1 special character."


def password_problems(password: str) -> list[str]:
    problems = []
    if len(password) < 8:
        problems.append("MIN_LENGTH")
    if len(password) > 128:
        problems.append("MAX_LENGTH")
    if not re.search(r"[A-Z]", password):
        problems.append("UPPERCASE")
    if not re.search(r"\d", password):
        problems.append("DIGIT")
    if not re.search(r"[^A-Za-z0-9]", password):
        problems.append("SPECIAL")
    return problems


def assert_strong(password: str, field: str = "password") -> None:
    problems = password_problems(password)
    if problems:
        raise WeakPassword(PASSWORD_RULES, details=[{"field": field, "code": p, "message": PASSWORD_RULES} for p in problems])
