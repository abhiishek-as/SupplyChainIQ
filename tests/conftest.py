"""Shared pytest configuration.

Integration tests run against an isolated PostgreSQL database
(``supplychainiq_test`` by default) created on the same server as the
development database. The development database is never touched: the test
schema is dropped and rebuilt from the Alembic migrations once per session,
and each test runs inside a transaction that is rolled back afterwards.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

import pytest
from dotenv import dotenv_values
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parents[1]
_ENV_FILE = REPO_ROOT / ".env"
_env_values = dotenv_values(_ENV_FILE) if _ENV_FILE.exists() else {}

_DEFAULT_TEST_URL = (
    "postgresql+psycopg://supplychainiq:replace_with_a_local_password"
    "@localhost:5433/supplychainiq_test"
)

# Resolve the test database URL (env var wins, then .env, then default) and
# point the application + Alembic at it for the lifetime of this process.
TEST_DATABASE_URL = (
    os.environ.get("TEST_DATABASE_URL")
    or _env_values.get("TEST_DATABASE_URL")
    or _DEFAULT_TEST_URL
)
os.environ["TEST_DATABASE_URL"] = TEST_DATABASE_URL
os.environ["DATABASE_URL"] = TEST_DATABASE_URL


def _ensure_database(url: str) -> None:
    """Create the target database if it does not exist (idempotent)."""
    parsed = make_url(url)
    db_name = parsed.database
    if not db_name or not re.fullmatch(r"[A-Za-z0-9_]+", db_name):
        raise ValueError(f"Invalid test database name: {db_name!r}")

    admin_engine = create_engine(
        parsed.set(database="postgres"),
        isolation_level="AUTOCOMMIT",
        connect_args={"connect_timeout": 5},
    )
    try:
        with admin_engine.connect() as connection:
            exists = connection.execute(
                text("SELECT 1 FROM pg_database WHERE datname = :name"),
                {"name": db_name},
            ).scalar()
            if not exists:
                connection.execute(text(f'CREATE DATABASE "{db_name}"'))
    finally:
        admin_engine.dispose()


@pytest.fixture(scope="session")
def engine():
    """Provide an engine bound to a freshly migrated, isolated test database."""
    try:
        _ensure_database(TEST_DATABASE_URL)
    except Exception as exc:  # pragma: no cover - depends on environment
        pytest.skip(f"PostgreSQL is not available for integration tests: {exc}")

    from alembic import command
    from alembic.config import Config

    # Start from a clean schema so the migration is exercised every session.
    reset_engine = create_engine(TEST_DATABASE_URL, isolation_level="AUTOCOMMIT")
    try:
        with reset_engine.connect() as connection:
            connection.execute(text("DROP SCHEMA public CASCADE"))
            connection.execute(text("CREATE SCHEMA public"))
    finally:
        reset_engine.dispose()

    alembic_cfg = Config(str(REPO_ROOT / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(REPO_ROOT / "alembic"))
    command.upgrade(alembic_cfg, "head")

    test_engine = create_engine(TEST_DATABASE_URL, pool_pre_ping=True, future=True)
    try:
        yield test_engine
    finally:
        test_engine.dispose()


@pytest.fixture()
def db_session(engine) -> Session:
    """A session whose work is rolled back after each test."""
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(
        bind=connection,
        join_transaction_mode="create_savepoint",
        expire_on_commit=False,
    )
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()
