import math
import uuid
from datetime import UTC, datetime
from typing import Any

import pytest
from pydantic import ValidationError

from app.db.mongo import METRIC_SAMPLES, ensure_collections, metric_samples_options
from app.schemas.metrics import MetricSample


class FakeCollection:
    def __init__(self, db: "FakeDb") -> None:
        self.db = db

    async def create_index(self, keys: list[Any], name: str) -> str:
        self.db.indexes.add(name)  # create_index is idempotent in MongoDB too
        return name


class FakeDb:
    """Records calls; mimics the subset of AsyncDatabase that ensure_collections uses."""

    def __init__(self) -> None:
        self.collections: dict[str, dict[str, Any]] = {}
        self.indexes: set[str] = set()
        self.commands: list[tuple[Any, ...]] = []

    async def list_collection_names(self) -> list[str]:
        return list(self.collections)

    async def create_collection(self, name: str, **options: Any) -> None:
        self.collections[name] = options

    async def command(self, *args: Any, **kwargs: Any) -> dict[str, Any]:
        self.commands.append((*args, kwargs))
        return {"ok": 1}

    def __getitem__(self, name: str) -> FakeCollection:
        return FakeCollection(self)


def test_metric_samples_is_a_time_series_with_ttl() -> None:
    opts = metric_samples_options(retention_days=90)
    assert opts["timeseries"] == {"timeField": "ts", "metaField": "meta", "granularity": "minutes"}
    assert opts["expireAfterSeconds"] == 90 * 86_400


async def test_ensure_collections_is_idempotent() -> None:
    db = FakeDb()
    assert await ensure_collections(db, retention_days=30) == [METRIC_SAMPLES]  # type: ignore[arg-type]
    assert db.collections[METRIC_SAMPLES]["expireAfterSeconds"] == 30 * 86_400
    assert db.indexes == {"resource_metric_ts"}

    # Second run creates nothing and syncs the TTL to the new setting.
    assert await ensure_collections(db, retention_days=7) == []  # type: ignore[arg-type]
    assert db.commands == [("collMod", METRIC_SAMPLES, {"expireAfterSeconds": 7 * 86_400})]


def _sample(**overrides: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "ts": datetime(2026, 12, 1, 12, 0, tzinfo=UTC),
        "meta": {
            "account_id": uuid.uuid4(),
            "resource_id": uuid.uuid4(),
            "metric": "CPUUtilization",
            "unit": "Percent",
            "source": "simulation",
        },
        "value": 3.5,
        "period_seconds": 300,
    }
    data.update(overrides)
    return data


def test_metric_sample_document_shape() -> None:
    raw = _sample()
    doc = MetricSample.model_validate(raw).to_document()
    assert doc["ts"] == raw["ts"]  # stays a datetime: BSON date, required by time series
    assert doc["meta"]["resource_id"] == str(raw["meta"]["resource_id"])
    assert doc["meta"]["source"] == "simulation"


@pytest.mark.parametrize(
    "overrides",
    [
        {"ts": datetime(2026, 12, 1, 12, 0)},  # naive timestamp
        {"value": math.nan},
        {"value": math.inf},
        {"period_seconds": 0},
    ],
)
def test_metric_sample_rejects_bad_input(overrides: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        MetricSample.model_validate(_sample(**overrides))
