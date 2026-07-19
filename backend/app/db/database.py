"""Async engine / session management.

Design note — why ``NullPool``: the blocking pipeline runs in a
``ThreadPoolExecutor`` worker, which persists results by calling the async
repository via ``asyncio.run`` (a fresh event loop per call). A pooled async
engine would hand back connections bound to a different loop and blow up. With
``NullPool`` every operation opens and closes its own connection on the current
loop — correct across loops, and exactly what you want against Neon's pgbouncer
pooler anyway (Neon does the real pooling; ``statement_cache_size=0`` disables
asyncpg prepared statements, which pgbouncer transaction mode does not support).
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.pool import NullPool

from app.config import Settings, get_settings


class Base(DeclarativeBase):
    """Declarative base for all ORM models."""


def make_engine(settings: Settings) -> AsyncEngine:
    url = settings.async_database_url
    connect_args: dict = {}
    if "asyncpg" in url:
        # pgbouncer (Neon pooler) transaction mode has no prepared statements.
        connect_args["statement_cache_size"] = 0
    elif "sqlite" in url:
        # Let concurrent worker threads wait on a locked SQLite file instead of failing.
        connect_args["timeout"] = 30
    return create_async_engine(url, poolclass=NullPool, connect_args=connect_args, future=True)


_engine: AsyncEngine | None = None
_sessionmaker: async_sessionmaker[AsyncSession] | None = None


def get_engine() -> AsyncEngine:
    global _engine, _sessionmaker
    if _engine is None:
        _engine = make_engine(get_settings())
        _sessionmaker = async_sessionmaker(_engine, expire_on_commit=False)
    return _engine


def get_sessionmaker() -> async_sessionmaker[AsyncSession]:
    get_engine()
    assert _sessionmaker is not None
    return _sessionmaker


async def create_all() -> None:
    """Create tables if they do not exist.

    Idempotent (``checkfirst``). Used for local dev / tests / first boot; Alembic
    owns schema changes in production but this is harmless alongside it.
    """
    # Import models so they are registered on Base.metadata before create_all.
    from app.db import models  # noqa: F401

    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def dispose() -> None:
    """Dispose the engine and reset the singletons (used by tests to simulate a restart)."""
    global _engine, _sessionmaker
    if _engine is not None:
        await _engine.dispose()
    _engine = None
    _sessionmaker = None
