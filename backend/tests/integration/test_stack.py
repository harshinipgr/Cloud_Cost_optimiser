"""Against real PostgreSQL, MongoDB and Redis (CI service containers or docker compose).

Opt-in: RUN_INTEGRATION=1. Drops and recreates the schema in POSTGRES_DB, so POSTGRES_DB must
end in "_test" as a guard against pointing this at a database that matters.
"""

import os
from collections.abc import Iterator

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

import app.models  # noqa: F401
from app.core.config import get_settings
from app.db.base import Base
from app.db.migrations import alembic_config
from app.db.mongo import METRIC_SAMPLES, create_mongo_client, ensure_collections

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(os.getenv("RUN_INTEGRATION") != "1", reason="set RUN_INTEGRATION=1"),
]


@pytest.fixture(scope="module")
def migrated() -> Iterator[str]:
    get_settings.cache_clear()
    settings = get_settings()
    if not settings.postgres_db.endswith("_test"):
        pytest.fail("POSTGRES_DB must end in _test for integration tests")
    cfg: Config = alembic_config()
    cfg.attributes["skip_logging_config"] = True
    cfg.set_main_option("sqlalchemy.url", settings.database_url.replace("%", "%%"))
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
    yield settings.database_url


def test_postgres_schema_matches_models(migrated: str) -> None:
    engine = create_engine(migrated)
    with engine.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    engine.dispose()
    assert diff == []


async def test_mongo_collections_are_created_idempotently() -> None:
    settings = get_settings()
    client = create_mongo_client(settings)
    try:
        db = client[settings.mongo_db]
        await db.drop_collection(METRIC_SAMPLES)
        assert await ensure_collections(db, settings.metrics_retention_days) == [METRIC_SAMPLES]
        assert await ensure_collections(db, settings.metrics_retention_days) == []
        info = await db.command("listCollections", filter={"name": METRIC_SAMPLES})
        options = info["cursor"]["firstBatch"][0]["options"]
        assert options["timeseries"]["timeField"] == "ts"
        assert options["expireAfterSeconds"] == settings.metrics_retention_days * 86_400
    finally:
        await client.close()


def test_readiness_reports_ready(migrated: str) -> None:
    from app.main import create_app

    with TestClient(create_app()) as client:  # context manager runs the lifespan
        resp = client.get("/health/ready")
    assert resp.status_code == 200, resp.json()
    assert resp.json()["status"] == "ready"
