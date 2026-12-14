import asyncio

from fastapi.testclient import TestClient

from app.api.deps import get_readiness_probes
from app.main import create_app
from app.schemas.health import CheckStatus


def _client_with_probes(probes: dict) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_readiness_probes] = lambda: probes
    return TestClient(app)


async def _ok() -> CheckStatus:
    return CheckStatus.OK


async def _pending() -> CheckStatus:
    return CheckStatus.MIGRATIONS_PENDING


async def _boom() -> CheckStatus:
    raise ConnectionError("could not connect to postgresql://cco:secret@db:5432/cco")


async def _hang() -> CheckStatus:
    await asyncio.sleep(10)
    return CheckStatus.OK


def test_liveness_returns_ok() -> None:
    client = TestClient(create_app())
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_readiness_all_ok_returns_200() -> None:
    client = _client_with_probes({"postgres": _ok, "mongo": _ok, "redis": _ok})
    resp = client.get("/health/ready")
    assert resp.status_code == 200
    assert resp.json() == {
        "status": "ready",
        "checks": {"postgres": "ok", "mongo": "ok", "redis": "ok"},
    }


def test_readiness_failure_returns_503_without_leaking_details() -> None:
    client = _client_with_probes({"postgres": _boom, "mongo": _ok, "redis": _ok})
    resp = client.get("/health/ready")
    assert resp.status_code == 503
    assert resp.json()["checks"]["postgres"] == "unavailable"
    assert "secret" not in resp.text and "postgresql://" not in resp.text


def test_readiness_pending_migrations_is_not_ready() -> None:
    client = _client_with_probes({"postgres": _pending, "mongo": _ok, "redis": _ok})
    resp = client.get("/health/ready")
    assert resp.status_code == 503
    assert resp.json()["checks"]["postgres"] == "migrations_pending"


def test_readiness_probe_timeout(monkeypatch) -> None:
    monkeypatch.setenv("READINESS_TIMEOUT_SECONDS", "0.05")
    from app.core.config import get_settings

    get_settings.cache_clear()
    try:
        client = _client_with_probes({"postgres": _ok, "mongo": _hang, "redis": _ok})
        resp = client.get("/health/ready")
    finally:
        get_settings.cache_clear()
    assert resp.status_code == 503
    assert resp.json()["checks"]["mongo"] == "timeout"
