from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from redis.asyncio import Redis

from app.api.v1.endpoints import health
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.mongo import create_mongo_client
from app.db.session import create_db_engine, create_session_factory


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Create shared clients once per process. All are lazy: none connects here, so startup
    never blocks on a dependency; /health/ready reports what is unreachable."""
    settings = get_settings()
    engine = create_db_engine(settings)
    app.state.engine = engine
    app.state.session_factory = create_session_factory(engine)
    app.state.mongo = create_mongo_client(settings)
    app.state.redis = Redis.from_url(settings.redis_url, socket_connect_timeout=3, socket_timeout=3)
    try:
        yield
    finally:
        await app.state.redis.aclose()
        await app.state.mongo.close()
        engine.dispose()


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title="Cloud Cost Optimizer",
        version="0.1.0",
        description="Analyzes cloud resources and recommends cost optimizations. "
        "All savings figures are estimates, not billing data.",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(health.router)
    return app


app = create_app()
