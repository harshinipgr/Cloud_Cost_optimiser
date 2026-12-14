import pytest
from pydantic import ValidationError
from sqlalchemy.engine import make_url

from app.core.config import Settings


def test_database_url_escapes_special_characters_in_password() -> None:
    s = Settings(jwt_secret_key="x" * 32, postgres_password="p@ss:w/rd%")
    url = make_url(s.database_url)
    assert url.password == "p@ss:w/rd%"
    assert url.host == "localhost"
    assert url.drivername == "postgresql+psycopg"


def test_database_url_is_not_serialized() -> None:
    s = Settings(jwt_secret_key="x" * 32, postgres_password="hunter2hunter2")
    assert "database_url" not in s.model_dump()


def test_short_jwt_secret_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(jwt_secret_key="change-me")
