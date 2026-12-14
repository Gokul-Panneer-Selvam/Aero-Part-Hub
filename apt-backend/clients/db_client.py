"""Database access: Singleton connection pool + Unit of Work.

`Database` owns the SQLAlchemy engine (and therefore the connection pool) for the whole
process. Repositories never create connections; they receive the `Session` of the active
`UnitOfWork`, so a service method == one transaction.
"""
from __future__ import annotations

import logging
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import TypeVar

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from config import AppConfig

T = TypeVar("T")


class Database:
    _instance: "Database | None" = None
    _lock = threading.Lock()

    def __init__(self, url: str, pool_size: int, max_overflow: int, statement_timeout_ms: int) -> None:
        # Private by convention: use Database.get_instance().
        self._engine: Engine = create_engine(
            url,
            pool_size=pool_size,
            max_overflow=max_overflow,
            pool_pre_ping=True,
            pool_recycle=1800,
            connect_args={"options": f"-c statement_timeout={statement_timeout_ms}"},
        )
        self._sessions = sessionmaker(bind=self._engine, expire_on_commit=False, autoflush=True)

    # --- singleton access -------------------------------------------------------------
    @classmethod
    def get_instance(cls) -> "Database":
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    s = AppConfig.get()
                    cls._instance = cls(s.database_url, s.db_pool_size, s.db_max_overflow, s.db_statement_timeout_ms)
        return cls._instance

    @classmethod
    def reset_for_tests(cls) -> None:
        with cls._lock:
            if cls._instance is not None:
                cls._instance.close()
            cls._instance = None

    # --- API --------------------------------------------------------------------------
    @property
    def engine(self) -> Engine:
        return self._engine

    def session(self) -> Session:
        return self._sessions()

    def health_check(self) -> bool:
        try:
            with self._engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return True
        except Exception:
            return False

    def close(self) -> None:
        self._engine.dispose()


class UnitOfWork:
    """One transaction across several repositories. Commits on success, rolls back on error."""

    def __init__(self, db: Database | None = None) -> None:
        self._db = db or Database.get_instance()
        self.session: Session = self._db.session()
        self._after_commit: list[Callable[[], object]] = []

    def after_commit(self, fn: Callable[[], object]) -> None:
        """Register work (e.g. sending queued email) that must only run once the transaction has committed."""
        if fn not in self._after_commit:
            self._after_commit.append(fn)

    def pop_after_commit(self) -> list[Callable[[], object]]:
        hooks, self._after_commit = self._after_commit, []
        return hooks

    def __enter__(self) -> "UnitOfWork":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        try:
            if exc_type is None:
                self.session.commit()
            else:
                self.session.rollback()
        finally:
            self.session.close()
        if exc_type is None:
            for fn in self.pop_after_commit():
                fn()

    def run(self, work: Callable[[Session], T]) -> T:
        result = work(self.session)
        self.session.flush()
        return result


def get_uow() -> Iterator[UnitOfWork]:
    """FastAPI dependency: one UnitOfWork per request. After-commit hooks (e.g. sending queued email) run once the
    transaction has committed; a failing hook never affects the already-committed request."""
    uow = UnitOfWork()
    try:
        yield uow
    except BaseException:
        uow.session.rollback()
        uow.session.close()
        raise
    else:
        try:
            uow.session.commit()
        finally:
            uow.session.close()
        for fn in uow.pop_after_commit():
            try:
                fn()
            except Exception:  # noqa: BLE001 - queued work is retried by the dispatcher; never fail the request
                logging.getLogger("aeroparthub").exception("after-commit hook failed")


@contextmanager
def unit_of_work() -> Iterator[UnitOfWork]:
    with UnitOfWork() as uow:
        yield uow
