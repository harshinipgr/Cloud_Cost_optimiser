from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.api.deps import get_readiness_probes
from app.core.config import Settings, get_settings
from app.schemas.health import ReadinessReport
from app.services.readiness import Probe, check_readiness

router = APIRouter(tags=["health"])


@router.get("/health")
def liveness() -> dict[str, str]:
    """Liveness probe: the process is up. Never checks dependencies, so a database outage
    does not make the orchestrator restart healthy API containers."""
    return {"status": "ok"}


@router.get(
    "/health/ready",
    response_model=ReadinessReport,
    responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ReadinessReport}},
)
async def readiness(
    response: Response,
    probes: Annotated[dict[str, Probe], Depends(get_readiness_probes)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ReadinessReport:
    """Readiness probe: Postgres (reachable and migrated to head), MongoDB and Redis."""
    report = await check_readiness(probes, timeout=settings.readiness_timeout_seconds)
    if report.status != "ready":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return report
