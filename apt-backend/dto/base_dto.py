"""Pydantic models: camelCase on the wire (docs/api/openapi.yaml), snake_case in Python."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True)

    @classmethod
    def of(cls, data: Any):
        """Build the DTO from what a service produced (dicts with datetimes, decimals...). Dates become ISO strings exactly as on the wire."""
        from fastapi.encoders import jsonable_encoder
        from pydantic import ValidationError

        try:
            return cls.model_validate(jsonable_encoder(data))
        except ValidationError as exc:  # our own bug, not the caller's: never answer it as a 422
            raise RuntimeError(f"{cls.__name__} does not fit what the service produced: {str(exc)[:400]}") from exc


class StrictModel(CamelModel):
    """Admin request bodies: unknown fields are rejected (e.g. there is no way to set stock on a product)."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, extra="forbid")


# ───────────── shared outputs ─────────────
