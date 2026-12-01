"""Database engine and session management.

The engine and session factory are created lazily from settings so that simply
importing the application does not require a live database connection. This
keeps FastAPI startup fast and makes tests able to point at an isolated
database.
"""

from __future__ import annotations

from collections.abc import Generator
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings


@lru_cache
def get_engine() -> Engine:
    """Create (once) and return the SQLAlchemy engine for the configured DB."""
    settings = get_settings()
    return create_engine(
        settings.database_url,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=10,
        future=True,
    )


@lru_cache
def get_sessionmaker() -> sessionmaker[Session]:
    """Create (once) and return the ORM session factory."""
    return sessionmaker(
        bind=get_engine(),
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that yields a database session and closes it."""
    session = get_sessionmaker()()
    try:
        yield session
    finally:
        session.close()
