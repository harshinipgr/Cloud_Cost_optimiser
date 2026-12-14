"""MongoDB client and collection setup for metric telemetry.

MongoDB holds only high-volume metric samples. Each sample references the PostgreSQL
`resources.id` / `cloud_accounts.id` it belongs to; nothing relational is duplicated here.
"""

import logging
from typing import Any

from pymongo import ASCENDING, AsyncMongoClient
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import CollectionInvalid

from app.core.config import Settings

logger = logging.getLogger(__name__)

METRIC_SAMPLES = "metric_samples"

METRIC_SAMPLES_INDEXES: list[tuple[str, list[tuple[str, int]]]] = [
    # "all samples of metric M for resource R in [start, end)": the rule engine's main query.
    (
        "resource_metric_ts",
        [("meta.resource_id", ASCENDING), ("meta.metric", ASCENDING), ("ts", ASCENDING)],
    ),
]


def create_mongo_client(settings: Settings) -> AsyncMongoClient[dict[str, Any]]:
    # Lazy: connects on first operation. Short server selection so probes fail fast.
    return AsyncMongoClient(settings.mongo_url, serverSelectionTimeoutMS=3000, tz_aware=True)


def metric_samples_options(retention_days: int) -> dict[str, Any]:
    """Time series collection: MongoDB buckets samples per `meta` value internally, which
    compresses well and makes range scans by resource + time cheap. TTL expires old data."""
    return {
        "timeseries": {"timeField": "ts", "metaField": "meta", "granularity": "minutes"},
        "expireAfterSeconds": retention_days * 86_400,
    }


async def ensure_collections(db: AsyncDatabase[dict[str, Any]], retention_days: int) -> list[str]:
    """Create collections and indexes if missing. Idempotent; safe to run on every start.

    Returns the names of collections created by this call.
    """
    created: list[str] = []
    options = metric_samples_options(retention_days)

    if METRIC_SAMPLES in await db.list_collection_names():
        # Keep the TTL in step with configuration on existing deployments.
        await db.command(
            "collMod", METRIC_SAMPLES, expireAfterSeconds=options["expireAfterSeconds"]
        )
    else:
        try:
            await db.create_collection(METRIC_SAMPLES, **options)
            created.append(METRIC_SAMPLES)
        except CollectionInvalid:
            logger.info("collection %s created concurrently", METRIC_SAMPLES)

    for name, keys in METRIC_SAMPLES_INDEXES:
        await db[METRIC_SAMPLES].create_index(keys, name=name)

    return created
