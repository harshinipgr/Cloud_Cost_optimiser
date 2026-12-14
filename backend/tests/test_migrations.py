"""The Alembic history must produce exactly the schema the ORM models describe."""

import io
from collections.abc import Iterator

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from sqlalchemy import Connection, create_engine, inspect

import app.models  # noqa: F401
from app.db.base import Base
from app.db.migrations import alembic_config, alembic_head


def _config(
    connection: Connection | None = None,
    url: str | None = None,
    output_buffer: io.StringIO | None = None,
) -> Config:
    cfg = Config(alembic_config().config_file_name, output_buffer=output_buffer)
    cfg.attributes["skip_logging_config"] = True
    if connection is not None:
        cfg.attributes["connection"] = connection
    if url is not None:
        cfg.set_main_option("sqlalchemy.url", url)
    return cfg


@pytest.fixture
def sqlite_conn() -> Iterator[Connection]:
    engine = create_engine("sqlite://")
    with engine.connect() as conn:
        yield conn
    engine.dispose()


def test_single_head() -> None:
    assert alembic_head() == "0001"


def test_upgrade_matches_models_and_downgrade_is_clean(sqlite_conn: Connection) -> None:
    cfg = _config(sqlite_conn)
    command.upgrade(cfg, "head")
    sqlite_conn.commit()

    diff = compare_metadata(MigrationContext.configure(sqlite_conn), Base.metadata)
    assert diff == []

    command.downgrade(cfg, "base")
    sqlite_conn.commit()
    assert set(inspect(sqlite_conn).get_table_names()) == {"alembic_version"}


def test_offline_postgres_sql_renders() -> None:
    buf = io.StringIO()
    cfg = _config(url="postgresql+psycopg://user@localhost/db", output_buffer=buf)
    command.upgrade(cfg, "head", sql=True)  # offline: renders SQL, connects to nothing
    sql = buf.getvalue()

    assert "CREATE TABLE findings" in sql
    assert "JSONB" in sql
    assert "UUID" in sql
    assert "DEFAULT true" in sql
    assert "DEFAULT now()" in sql
    assert "CONSTRAINT ck_findings_recommendation_priced CHECK" in sql
