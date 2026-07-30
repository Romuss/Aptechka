"""
Allowlist middleware — gate the bot to a fixed set of Telegram user IDs.

The bot is a shared home medicine tracker; only user ids listed in
``ALLOWED_USER_IDS`` may use it. Everyone else gets a single polite refusal
and the update is dropped (no further handlers run).

The allowlist is read from ``config.allowed_user_ids`` at *startup* and
passed in, so the middleware never touches env / os directly.
"""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, InlineQuery, Message, TelegramObject

logger = logging.getLogger(__name__)


class AllowlistMiddleware(BaseMiddleware):
    """Reject updates from user IDs not in the allowlist."""

    def __init__(self, allowed_user_ids: list[int]) -> None:
        super().__init__()
        # Frozen for fast membership tests and to make intent explicit.
        self._allowed = frozenset(allowed_user_ids)
        logger.info(
            "Allowlist middleware active for %d user(s): %s",
            len(self._allowed),
            sorted(self._allowed),
        )

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user_id = _extract_user_id(event)

        # No user on the update (rare) — pass-through to let downstream decide.
        if user_id is None:
            return await handler(event, data)

        if user_id in self._allowed:
            return await handler(event, data)

        # Reject. Send a single message if possible, then stop propagation.
        await _refuse(event, user_id)
        # Returning None means "do not call the next handler".
        return None


def _extract_user_id(event: TelegramObject) -> int | None:
    """Best-effort extraction of the sender's Telegram user id."""
    user = getattr(event, "from_user", None)
    if user is None and isinstance(event, Message):
        user = getattr(event, "from_user", None)
    if user is None and isinstance(event, CallbackQuery):
        user = getattr(event, "from_user", None) or getattr(event, "message", None)
        if user is not None and not hasattr(user, "id"):
            # event.message case — get the user from message.from_user
            user = getattr(user, "from_user", None)
    if user is None and isinstance(event, InlineQuery):
        user = getattr(event, "from_user", None)
    if user is None:
        return None
    return getattr(user, "id", None)


async def _refuse(event: TelegramObject, user_id: int) -> None:
    """Send a polite refusal to a disallowed user (best-effort).

    The refusal **includes the visitor's own Telegram user id** so the bot
    owner (who has just deployed the bot and hasn't added anyone to
    ``ALLOWED_USER_IDS`` yet) can simply do ``/start``, read the id from the
    reply, and add it to ``.env`` — no third-party @userinfobot needed.
    """
    logger.info("Rejected update from unauthorized user_id=%s", user_id)
    text = (
        "🔒 Извините, этот бот — личная домашняя аптечка и закрыт для посторонних.\n\n"
        f"Your Telegram ID: <code>{user_id}</code>\n\n"
        "Если это ошибка — попросите владельца добавить этот ID в список "
        "<code>ALLOWED_USER_IDS</code> в файле <code>.env</code> и перезапустить бота."
    )
    try:
        if isinstance(event, Message):
            await event.answer(text)
        elif isinstance(event, CallbackQuery):
            if event.message is not None:
                await event.message.answer(text)
            await event.answer()
        elif isinstance(event, InlineQuery):
            # Inline queries can't carry a long text — just drop silently.
            pass
    except Exception:
        logger.debug("Could not send refusal to user_id=%s", user_id, exc_info=True)
