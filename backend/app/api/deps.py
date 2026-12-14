"""Shared FastAPI dependencies. Wiring only: no business logic."""

from fastapi import Request

from app.db.migrations import alembic_head
from app.services.readiness import Probe, mongo_probe, postgres_probe, redis_probe


def get_readiness_probes(request: Request) -> dict[str, Probe]:
    state = request.app.state
    return {
        "postgres": postgres_probe(state.engine, alembic_head()),
        "mongo": mongo_probe(state.mongo),
        "redis": redis_probe(state.redis),
    }
