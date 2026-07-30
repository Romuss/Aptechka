#!/usr/bin/env python3
"""
Aptechka Bot — Telegram Bot for home medicine tracking.

Manages medicines, expiration dates, categories, and notifications.

Startup sequence
----------------
1. ``init_config()`` — load & validate .env, populate the config singleton.
2. ``config.data_dir`` is created.
3. Alembic migrations run (``alembic upgrade head``); on a fresh DB Alembic
   creates the tables, so we no longer rely on ``Base.metadata.create_all``.
   ``init_db()`` is still called afterward as a safety net for fresh installs.
4. ``create_dispatcher(allowed_user_ids)`` — wires routers and the allowlist
   middleware.
5. ``NotificationService(bot, config)`` — broadcasts to every allowed user at
   the configured hour in the configured timezone.
6. ``dp["notification_service"] = ...`` — register it on workflow_data so the
   /start handler can inject it via aiogram DI.
7. ``dp.start_polling(bot)``.
"""

from __future__ import annotations

import asyncio
import logging
import subprocess
import sys

from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from bot.config import config, init_config
from bot.dispatcher import create_dispatcher
from bot.models.base import engine, init_db
from bot.services.notification import NotificationService

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


def run_migrations() -> None:
    """Run ``alembic upgrade head`` synchronously before polling.

    For databases already created by the old ``Base.metadata.create_all`` flow,
    run ``alembic stamp head`` once to mark the initial revision as applied.
    We attempt ``upgrade head`` first; if there's no alembic_version table we
    fall back to stamping.

    Called in the main thread (blocking) — migrations are fast on SQLite.
    """
    logger.info("Running Alembic migrations (upgrade head)...")
    result = subprocess.run(
        ["alembic", "upgrade", "head"],
        capture_output=True,
        text=True,
    )
    if result.returncode == 0:
        logger.info("Alembic migrations OK")
        return

    # Common case: existing DB created by old init_db without alembic_version.
    logger.warning(
        "alembic upgrade head failed (rc=%d). Attempting stamp head for existing DB.\n"
        "stdout: %s\nstderr: %s",
        result.returncode,
        result.stdout,
        result.stderr,
    )
    stamp = subprocess.run(
        ["alembic", "stamp", "head"],
        capture_output=True,
        text=True,
    )
    if stamp.returncode == 0:
        logger.info("Alembic stamped at head (existing DB assumed up-to-date)")
        return

    logger.error(
        "alembic stamp head also failed (rc=%d).\nstdout: %s\nstderr: %s",
        stamp.returncode,
        stamp.stdout,
        stamp.stderr,
    )
    # Don't hard-fail: init_db() below will create tables via create_all for a
    # fresh DB; the user can run migrations manually later.
    logger.warning("Proceeding without Alembic — relying on init_db() fallback.")


async def main() -> None:
    """Main entry point for the bot."""
    # 1. Load & validate configuration (populates the module-level config).
    try:
        init_config()
    except ValueError as e:
        logger.error("Configuration error: %s", e)
        print(f"\n❌ {e}", file=sys.stderr)
        print(
            "\n1. Copy .env.example to .env"
            "\n2. Fill in your BOT_TOKEN and ALLOWED_USER_IDS"
            "\n3. Run again\n",
            file=sys.stderr,
        )
        sys.exit(1)

    logger.info(
        "Config OK: allowed users=%s, tz=%s, notify_hour=%d",
        config.allowed_user_ids,
        config.timezone,
        config.notification_hour,
    )

    # 2. Ensure data directory exists
    config.data_dir.mkdir(parents=True, exist_ok=True)

    # 3. Run Alembic migrations (covers schema evolution), then init_db fallback.
    run_migrations()
    await init_db()
    logger.info("Database initialized at %s", config.database_url)

    # 4. Create bot instance
    bot = Bot(
        token=config.bot_token,
        default=DefaultBotProperties(
            parse_mode=ParseMode.HTML,
        ),
    )

    # 5. Create scheduler
    scheduler = AsyncIOScheduler()
    scheduler.start()

    # 6. Create dispatcher with all handlers + allowlist middleware
    dp = create_dispatcher(allowed_user_ids=config.allowed_user_ids)

    # 7. Register notification service (broadcasts to every allowed user)
    notification_service = NotificationService(bot, config=config)
    notification_service.start(scheduler)

    # 8. Inject notification_service via aiogram DI (workflow_data), so
    #    handlers can receive it as a typed parameter instead of poking
    #    message.bot.dp (which does not exist in aiogram 3).
    dp["notification_service"] = notification_service

    # 9. Get bot info & log startup banner
    try:
        bot_info = await bot.get_me()
        logger.info("Bot started: @%s (ID: %s)", bot_info.username, bot_info.id)
        print(f"\n✅ Bot @{bot_info.username} started successfully!")
        print(f"📁 Data directory: {config.data_dir}")
        print(f"📁 DB: {config.database_url}")
        print(f"🕒 Timezone: {config.timezone}")
        print(f"📅 Daily summary at: {config.notification_hour}:00 ({config.timezone})")
        print(f"👥 Allowed users: {len(config.allowed_user_ids)}")
        print("Press Ctrl+C to stop.\n")
    except Exception as e:
        logger.error("Failed to get bot info: %s", e)
        print(f"\n❌ Failed to start bot: {e}", file=sys.stderr)
        sys.exit(1)

    # 10. Start polling
    try:
        await dp.start_polling(bot)
    finally:
        logger.info("Shutting down...")
        scheduler.shutdown(wait=False)
        await bot.session.close()
        await engine.dispose()
        logger.info("Bot stopped.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nBot stopped by user.")
    except Exception as e:
        logger.critical("Fatal error: %s", e, exc_info=True)
        print(f"\n❌ Fatal error: {e}", file=sys.stderr)
        sys.exit(1)
