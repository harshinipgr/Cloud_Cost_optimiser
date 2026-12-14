from enum import StrEnum
from typing import Literal

from pydantic import BaseModel


class CheckStatus(StrEnum):
    OK = "ok"
    UNAVAILABLE = "unavailable"
    TIMEOUT = "timeout"
    # Postgres is reachable but not at the Alembic head this build expects.
    MIGRATIONS_PENDING = "migrations_pending"


class ReadinessReport(BaseModel):
    """Deliberately terse: no hostnames, versions or error text (they would leak internals)."""

    status: Literal["ready", "not_ready"]
    checks: dict[str, CheckStatus]
