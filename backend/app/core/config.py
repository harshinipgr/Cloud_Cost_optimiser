"""Application settings, loaded from environment variables (12-factor)."""

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: Literal["development", "test", "production"] = "development"
    log_level: str = "INFO"

    jwt_secret_key: str = Field(min_length=16)
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7

    cors_origins: str = "http://localhost:5173"

    postgres_user: str = "cco"
    postgres_password: str = ""
    postgres_db: str = "cco"
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    db_connect_timeout_seconds: int = Field(default=3, ge=1)

    mongo_url: str = "mongodb://localhost:27017"
    mongo_db: str = "cco_metrics"
    # Raw metric samples are expired by MongoDB after this many days (TTL on the time series).
    metrics_retention_days: int = Field(default=90, ge=1)

    redis_url: str = "redis://localhost:6379/0"

    readiness_timeout_seconds: float = Field(default=3.0, gt=0)

    default_mode: Literal["simulation", "aws"] = "simulation"

    @property
    def database_url(self) -> str:
        """SQLAlchemy URL. A plain property (not a computed field) so the password never
        appears in model_dump(); URL.create escapes special characters in the password."""
        return URL.create(
            drivername="postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password or None,
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        ).render_as_string(hide_password=False)

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
