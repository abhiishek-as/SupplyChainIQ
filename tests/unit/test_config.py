"""Unit tests for application configuration."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.core.config import Settings

VALID_URL = "postgresql+psycopg://user:password@localhost:5432/supplychainiq"


def test_valid_config_loads():
    settings = Settings(_env_file=None, database_url=VALID_URL)
    assert settings.database_url == VALID_URL
    assert settings.app_name == "SupplyChainIQ"
    assert settings.app_env == "development"


def test_missing_database_url_raises(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_invalid_scheme_raises():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, database_url="mysql://user:password@localhost/db")


def test_empty_database_url_raises():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, database_url="   ")
