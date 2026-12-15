"""Batched insert-if-missing. Nothing existing is ever updated or replaced here; rows whose key is taken are counted as skipped."""
from __future__ import annotations

from collections import defaultdict

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from schemas.base_schema import Base

BUFFER_ROWS = 5000


class Writer:
    """With no session (dry run) rows are only counted."""

    def __init__(self, session: Session | None) -> None:
        self.session = session
        self.generated: dict[str, int] = defaultdict(int)
        self.inserted: dict[str, int] = defaultdict(int)
        self._buffer: dict[str, list[dict]] = defaultdict(list)
        self._size = 0

    def add(self, model, row: dict) -> None:
        table = model.__table__.name
        self.generated[table] += 1
        if self.session is None:
            return
        self._buffer[table].append(row)
        self._size += 1
        if self._size >= BUFFER_ROWS:
            self.flush()

    def add_all(self, pairs) -> None:
        for model, row in pairs:
            self.add(model, row)

    def flush(self) -> None:
        """Parents before children, so every foreign key is satisfied batch by batch."""
        if self.session is None or not self._size:
            return
        for table in Base.metadata.sorted_tables:
            rows = self._buffer.pop(table.name, None)
            if not rows:
                continue
            groups: dict[tuple, list[dict]] = defaultdict(list)
            for row in rows:
                groups[tuple(row)].append(row)
            for group in groups.values():
                statement = insert(table).on_conflict_do_nothing().returning(*table.primary_key.columns)
                self.inserted[table.name] += len(self.session.execute(statement, group).fetchall())
        self._size = 0
