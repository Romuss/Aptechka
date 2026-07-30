"""
Dispatcher setup — aggregates all routers into one dispatcher.

Order matters in aiogram 3:
- callback_router must come FIRST to handle all callback queries (including
  those that start FSM flows like "add")
- FSM routers (add, edit) come next — they handle filtered states
- General command routers (list, start) come last

Access control is enforced by the AllowlistMiddleware attached here so
non-allowlisted users never reach any handler.
"""

from __future__ import annotations

from aiogram import Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from bot.handlers import (
    add_router,
    callback_router,
    edit_router,
    list_router,
    settings_router,
    start_router,
)
from bot.middleware import AllowlistMiddleware


def create_dispatcher(allowed_user_ids: list[int]) -> Dispatcher:
    """Create and configure the main dispatcher with all routers.

    ``allowed_user_ids`` gates which Telegram users may use the bot.
    """
    storage = MemoryStorage()
    dp = Dispatcher(storage=storage)

    # Access control — every update passes this gate first.
    allowlist = AllowlistMiddleware(allowed_user_ids)
    # Apply to both message and callback_query updates.
    dp.message.middleware(allowlist)
    dp.callback_query.middleware(allowlist)

    # 1. Callback router first — handles ALL callback queries
    dp.include_router(callback_router)

    # 2. FSM routers — handle state-filtered messages
    dp.include_router(add_router)
    dp.include_router(edit_router)

    # 3. Command/message routers — handle commands and plain text
    dp.include_router(list_router)
    dp.include_router(start_router)

    # 4. Settings & archive (callbacks only)
    dp.include_router(settings_router)

    return dp
