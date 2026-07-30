"""Alembic migration environment for Aptechka Bot.

Uses the async engine from :mod:`bot.config` so the database URL lives in
exactly one place. The metadata comes from :class:`bot.models.base.Base`.
"""

from __future__ import annotations

import asyncio
import logging
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

# Add the project root (parent of alembic/) to sys.path so that "import bot..."
# works regardless of where alembic is invoked from.
import sys as _sys
import os as _os
_PROJ_ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
if _PROJ_ROOT not in _sys.path:
    _sys.path.insert(0, _PROJ_ROOT)

# Load .env so DATA_DIR / TIMEZONE are available, but DON'T require a full
# bot config (migrations are a DB-only operation; we don't need BOT_TOKEN
# or the full allowlist validation here).
from dotenv import load_dotenv as _load_dotenv

_load_dotenv()

from bot.models import Base  # noqa: F401  (imports all models via __init__)

# Import every model module so its table is registered on Base.metadata.
from bot.models import enums  # noqa: F401
from bot.models import medicine  # noqa: F401

# this is the Alembic Config object
config_al = context.config

if config_al.config_file_name is not None:
    fileConfig(config_al.config_file_name)

logger = logging.getLogger("alembic.env")

target_metadata = Base.metadata

# Compute the database URL from DATA_DIR (migrations don't need BOT_TOKEN).
import os as _os
from pathlib import Path as _Path

_data_dir = _Path(_os.getenv("DATA_DIR", "./data")).resolve()
_db_path = _data_dir / "aptechka.db"
_db_url = f"sqlite+aiosqlite:///{_db_path}"
_os.makedirs(_data_dir, exist_ok=True)
config_al.set_main_option("sqlalchemy.url", _db_url)
logger.info("Alembic using DB URL: %s", _db_url)


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode (emit SQL to script)."""
    url = config_al.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=True,  # SQLite-friendly ALTER TABLE
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        render_as_batch=True,  # SQLite needs batch mode to alter columns
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    """Run migrations in 'online' mode via an async engine."""
    connectable = async_engine_from_config(
        config_al.get_section(config_al.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
