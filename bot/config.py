"""
Application configuration loaded from environment variables.

Design
------
* ``load_config()`` is a pure factory that reads the environment and returns
  a fully-populated ``Config``. It raises on missing/invalid values.
* ``config`` is a module-level singleton instance, populated *in place* by
  ``init_config()``. Because ``Config`` is a mutable dataclass and we mutate
  the existing object (rather than rebinding the name), every module that
  did ``from bot.config import config`` sees the populated values without
  needing to be refactored.

  IMPORTANT: callers must run ``init_config()`` (and ``init_db()``) *before*
  anything reads ``config``/issues a DB query. ``main.py`` does this at
  startup, before polling begins.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv


def _parse_int_list(raw: str) -> list[int]:
    """Parse a comma-separated list of integers, ignoring blanks."""
    out: list[int] = []
    for part in raw.replace(";", ",").split(","):
        part = part.strip()
        if not part:
            continue
        try:
            out.append(int(part))
        except ValueError:
            raise ValueError(
                f"Invalid user id in ALLOWED_USER_IDS: {part!r} (must be integer)"
            )
    return out


@dataclass
class Config:
    """Application configuration."""

    # Telegram Bot (required)
    bot_token: str = ""

    # Database
    data_dir: Path = field(default_factory=lambda: Path("./data"))

    # Notification settings
    notification_hour: int = 9
    notification_days_before: int = 7

    # Access control — list of Telegram user IDs allowed to use the bot.
    # An empty list means "allow nobody"; configure at least one id in .env.
    allowed_user_ids: list[int] = field(default_factory=list)

    # Timezone used for all date/time math and APScheduler triggers.
    timezone: ZoneInfo = field(default_factory=lambda: ZoneInfo("Europe/Moscow"))

    @property
    def database_url(self) -> str:
        """Return async SQLite database URL."""
        db_path = self.data_dir / "aptechka.db"
        return f"sqlite+aiosqlite:///{db_path}"


def load_config() -> Config:
    """Load dotenv and build a fully-populated ``Config`` (pure factory).

    Raises ``ValueError`` if any required value is missing or invalid.
    Does NOT mutate the module-level ``config`` singleton.
    """
    load_dotenv()

    bot_token = os.getenv("BOT_TOKEN", "").strip()
    if not bot_token:
        raise ValueError(
            "Missing required environment variable: BOT_TOKEN\n"
            "Copy .env.example to .env and fill in the values."
        )

    data_dir = Path(os.getenv("DATA_DIR", "./data")).resolve()

    try:
        notification_hour = int(os.getenv("NOTIFICATION_HOUR", "9"))
    except ValueError:
        raise ValueError("NOTIFICATION_HOUR must be an integer (e.g. 9)")
    if not 0 <= notification_hour <= 23:
        raise ValueError("NOTIFICATION_HOUR must be in 0..23")

    try:
        notification_days_before = int(os.getenv("NOTIFICATION_DAYS_BEFORE", "7"))
    except ValueError:
        raise ValueError("NOTIFICATION_DAYS_BEFORE must be an integer (e.g. 7)")
    if notification_days_before < 0:
        raise ValueError("NOTIFICATION_DAYS_BEFORE must be >= 0")

    raw_allowed = os.getenv("ALLOWED_USER_IDS", "")
    try:
        allowed_user_ids = _parse_int_list(raw_allowed)
    except ValueError as e:
        raise ValueError(str(e))
    if not allowed_user_ids:
        raise ValueError(
            "ALLOWED_USER_IDS is empty. Set at least one Telegram user id "
            "in .env (comma-separated) so the bot knows who may use it."
        )

    tz_name = os.getenv("TIMEZONE", "Europe/Moscow").strip() or "Europe/Moscow"
    try:
        timezone = ZoneInfo(tz_name)
    except Exception:
        raise ValueError(f"Unknown TIMEZONE: {tz_name!r}")

    return Config(
        bot_token=bot_token,
        data_dir=data_dir,
        notification_hour=notification_hour,
        notification_days_before=notification_days_before,
        allowed_user_ids=allowed_user_ids,
        timezone=timezone,
    )


# Module-level singleton — populated in place by ``init_config()``.
# A default-constructed placeholder so that ``from bot.config import config``
# at import time yields a valid (if unpopulated) object; the real values are
# written onto this same object during startup.
config = Config()


def init_config() -> Config:
    """Load dotenv, validate, and populate the module-level ``config`` in place.

    Returns the populated singleton. Call this exactly once at startup
    (see ``bot/main.py``) before the bot starts polling or any DB code runs.
    """
    cfg = load_config()
    # Mutate the existing singleton so all existing references remain valid.
    config.bot_token = cfg.bot_token
    config.data_dir = cfg.data_dir
    config.notification_hour = cfg.notification_hour
    config.notification_days_before = cfg.notification_days_before
    config.allowed_user_ids = cfg.allowed_user_ids
    config.timezone = cfg.timezone
    return config
