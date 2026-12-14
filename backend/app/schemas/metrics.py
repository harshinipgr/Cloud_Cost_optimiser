"""Shape of a document in the MongoDB `metric_samples` time series collection.

Validated in the application before insert (Phase 5-6 writes them).
"""

import math
import uuid
from typing import Any

from pydantic import AwareDatetime, BaseModel, Field, field_validator

from app.models.enums import AccountMode


class MetricMeta(BaseModel):
    account_id: uuid.UUID  # cloud_accounts.id in PostgreSQL
    resource_id: uuid.UUID  # resources.id in PostgreSQL
    metric: str = Field(min_length=1, max_length=128)  # e.g. CPUUtilization
    unit: str = Field(min_length=1, max_length=32)  # e.g. Percent, Bytes
    source: AccountMode


class MetricSample(BaseModel):
    ts: AwareDatetime
    meta: MetricMeta
    value: float
    period_seconds: int = Field(gt=0)

    @field_validator("value")
    @classmethod
    def _finite(cls, v: float) -> float:
        if not math.isfinite(v):
            raise ValueError("value must be finite")
        return v

    def to_document(self) -> dict[str, Any]:
        """IDs stored as strings: readable in the Mongo shell and stable across drivers."""
        doc: dict[str, Any] = self.model_dump(mode="python")
        doc["meta"] = self.meta.model_dump(mode="json")
        return doc
