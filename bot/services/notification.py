"""
Notification service — scheduling and sending expiry reminders.

Design
------
* Broadcasts every notification to **all** allowed users (the bot is a
  shared home medicine tracker). Replaces the old single-admin_chat_id model
  that silently dropped notifications to everyone except the first user.
* All date/time math uses the configured timezone (``config.timezone``),
  fixing the "daily summary fires at 12:00 MSK in Docker" bug.
* Dedup sets are in-memory and reset at local midnight; per-medicine so
  different chats get the same message exactly once per day (acceptable for
  a small personal bot — see the architecture review for the persistence plan).
* ``healthy_count`` is computed from the single ``get_stats()`` query so it
  can never go negative.
"""

from __future__ import annotations

import logging
from datetime import date, datetime

from aiogram import Bot
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from bot.config import Config
from bot.repositories.medicine import MedicineRepository
from bot.utils.texts import medicine_list_item

logger = logging.getLogger(__name__)


class NotificationService:
    """Service for scheduling and sending notifications about medicine expiry."""

    def __init__(self, bot: Bot, config: Config):
        self._bot = bot
        self._config = config
        # Recipient chat ids = the allowlisted user ids (1:1 Telegram mapping).
        self._chat_ids: list[int] = list(config.allowed_user_ids)
        # Dedup sets — reset at local midnight.
        self._notified_expired: set[int] = set()
        self._notified_expiring: set[int] = set()
        self._notified_open_expired: set[int] = set()
        self._scheduler: AsyncIOScheduler | None = None

    def start(self, scheduler: AsyncIOScheduler) -> None:
        """Register all scheduled jobs using the configured timezone."""
        self._scheduler = scheduler
        tz = self._config.timezone

        # Daily summary at configured hour (default 09:00) in config.timezone.
        scheduler.add_job(
            self._send_daily_summary,
            CronTrigger(hour=self._config.notification_hour, minute=0, timezone=tz),
            id="daily_summary",
            replace_existing=True,
            name="Ежедневная сводка",
        )
        logger.info(
            "Daily summary scheduled for %d:00 (%s)",
            self._config.notification_hour,
            tz,
        )

        # Check expiry every hour, but skip the daily summary hour.
        scheduler.add_job(
            self._check_expiry,
            CronTrigger(minute=0, timezone=tz),
            id="check_expiry",
            replace_existing=True,
            name="Проверка сроков",
        )
        logger.info("Expiry check scheduled every hour (%s)", tz)

        # Reset notification dedup sets at local midnight.
        scheduler.add_job(
            self._reset_dedup,
            CronTrigger(hour=0, minute=0, timezone=tz),
            id="reset_notification_dedup",
            replace_existing=True,
            name="Сброс дедупликации уведомлений",
        )
        logger.info("Notification dedup reset scheduled for midnight (%s)", tz)

    # --------------------------------------------------------------------- helpers

    @property
    def chat_ids(self) -> list[int]:
        """Recipients of notifications (read-only copy)."""
        return list(self._chat_ids)

    async def _broadcast(self, text: str) -> None:
        """Send ``text`` to every chat in the allowlist, silently skipping
        users who have blocked the bot.
        """
        for chat_id in self._chat_ids:
            try:
                await self._bot.send_message(chat_id, text)
            except Exception as e:
                # E.g. ChatNotFound / Forbidden (user blocked the bot).
                # Don't let one recipient break the rest.
                logger.warning(
                    "Failed to send notification to chat_id=%s: %s",
                    chat_id,
                    e,
                )

    # --------------------------------------------------------------------- jobs

    async def _send_daily_summary(self) -> None:
        """Send daily summary of all medicines status to every allowed chat."""
        if not self._chat_ids:
            logger.warning("No allowed chat ids, skipping daily summary")
            return

        try:
            stats = await MedicineRepository.get_stats()
            expired = await MedicineRepository.get_expired()
            expiring = await MedicineRepository.get_expiring(
                days=self._config.notification_days_before
            )
            expired_after_open = await MedicineRepository.get_expired_after_open()

            lines = ["📅 <b>Ежедневная сводка по аптечке:</b>\n"]

            if expired:
                lines.append("❌ <b>ПРОСРОЧЕНЫ:</b>")
                for med in expired:
                    lines.append(f"• {medicine_list_item(med)}")
                lines.append("")

            if expiring:
                lines.append(
                    f"⚠️ <b>ИСТЕКАЮТ В БЛИЖАЙШИЕ {self._config.notification_days_before} ДНЕЙ:</b>"
                )
                for med in expiring:
                    lines.append(f"• {medicine_list_item(med)}")
                lines.append("")

            if expired_after_open:
                lines.append("🔓 <b>ПРОСРОЧЕНЫ ПОСЛЕ ВСКРЫТИЯ:</b>")
                for med in expired_after_open:
                    lines.append(f"• {medicine_list_item(med)}")
                lines.append("")

            # healthy is computed by get_stats() and is guaranteed >= 0.
            lines.append(f"✅ Остальные {stats['healthy']} лекарств в порядке")

            await self._broadcast("\n".join(lines))

        except Exception as e:
            logger.error("Failed to send daily summary: %s", e, exc_info=True)

    async def _check_expiry(self) -> None:
        """Check for expiring/expired medicines and send ONE consolidated alert.

        Uses dedup sets to avoid spamming the same medicines every hour.
        Skipped during the daily summary hour (covered by _send_daily_summary).
        """
        if not self._chat_ids:
            return

        # Timezone-aware "now" — fixes the UTC-vs-MSK drift in Docker.
        now = datetime.now(self._config.timezone)
        if now.hour == self._config.notification_hour:
            return

        try:
            expired = await MedicineRepository.get_expired()
            expiring = await MedicineRepository.get_expiring(
                days=self._config.notification_days_before
            )
            expired_after_open = await MedicineRepository.get_expired_after_open()

            messages: list[str] = []

            # Newly expired (not notified yet)
            new_expired = [m for m in expired if m.id not in self._notified_expired]
            if new_expired:
                for med in new_expired:
                    messages.append(f"❌ <b>Просрочено:</b> {med.name}")
                    self._notified_expired.add(med.id)

            # Newly expiring
            new_expiring = [m for m in expiring if m.id not in self._notified_expiring]
            if new_expiring:
                for med in new_expiring:
                    days_left = (med.expiration_date - date.today()).days
                    messages.append(
                        f"⚠️ <b>Истекает через {days_left} дн.:</b> {med.name}"
                    )
                    self._notified_expiring.add(med.id)

            # Newly expired after opening
            new_open = [
                m
                for m in expired_after_open
                if m.id not in self._notified_open_expired
            ]
            if new_open:
                for med in new_open:
                    messages.append(f"🔓 <b>Просрочено после вскрытия:</b> {med.name}")
                    self._notified_open_expired.add(med.id)

            if messages:
                text = "⚠️ <b>Предупреждения по аптечке:</b>\n\n" + "\n".join(messages)
                await self._broadcast(text)

        except Exception as e:
            logger.error("Failed to check expiry: %s", e, exc_info=True)

    async def _reset_dedup(self) -> None:
        """Reset notification deduplication sets at local midnight."""
        self._notified_expired.clear()
        self._notified_expiring.clear()
        self._notified_open_expired.clear()
        logger.debug("Notification dedup sets cleared")

    # --------------------------------------------------------------------- API

    async def send_welcome(self, chat_id: int) -> None:
        """Greet an allowed user on /start.

        The allowlist middleware already guarantees ``chat_id`` is permitted,
        so this is informational only — we no longer mutate a single
        admin_chat_id here.
        """
        if chat_id in self._chat_ids:
            logger.info("Allowed user started bot: %d", chat_id)
        else:
            logger.warning(
                "send_welcome called for unauthorized chat_id=%d (ignored)",
                chat_id,
            )
