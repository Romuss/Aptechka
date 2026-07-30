"""
SQLAlchemy async engine, session factory, and Base model.

Database initialization strategy
--------------------------------
* On fresh installs, ``init_db()`` runs ``Base.metadata.create_all`` so the
  bot is usable without first running Alembic.
* For migrations (column renames, type changes, new tables in a specific
  order), Alembic is the source of truth — see ``alembic/`` at the project
  root. ``main.py`` runs ``alembic upgrade head`` before polling starts.

The old reflection-based ``_fix_schema`` patching is removed: adding columns
is now done via a real Alembic revision with ``op.add_column``.

SQLite is tuned for a single-writer / many-reader workload via:
* ``journal_mode=WAL`` — readers don't block the writer;
* ``synchronous=NORMAL`` — fast fsync on commits (safe with WAL);
* ``foreign_keys=ON`` — enforce FK constraints (future-proof).
"""

from __future__ import annotations

import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from bot.config import config

logger = logging.getLogger(__name__)

engine = create_async_engine(
    config.database_url,
    echo=False,
    pool_pre_ping=True,
)

async_session_factory = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


@event.listens_for(engine.sync_engine, "connect")
def _set_sqlite_pragmas(dbapi_connection, _connection_record) -> None:
    """Apply SQLite PRAGMAs on every new raw DBAPI connection.

    These are safe defaults for a single-bot SQLite workload and buy us
    much better concurrency than the default journal mode.
    """
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA foreign_keys=ON")
    finally:
        cursor.close()


class Base(DeclarativeBase):
    """Base class for all ORM models."""


@asynccontextmanager
async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """Provide a transactional scope around a series of operations.

    Commits on success, rolls back on any exception, and always closes the
    session. Importantly, objects returned to callers are detached from the
    session's identity map (``expire_on_commit=False`` above) so they remain
    readable after the session is closed.
    """
    session = async_session_factory()
    try:
        yield session
        await session.commit()
    except Exception:
        await session.rollback()
        raise
    finally:
        await session.close()


async def init_db() -> None:
    """Create tables for a fresh database.

    Existing tables are left untouched; schema evolution is Alembic's job.
    WAL/synchronous PRAGMAs are applied automatically on every connection
    via the ``connect`` listener above.
    """
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    logger.info("Database initialized at %s", config.database_url)
