"""
Start command handler — shows main menu.

Note: access control is enforced by the AllowlistMiddleware attached to the
dispatcher; this handler assumes the user is already authorized.

A persistent "❌ Отмена" reply keyboard was previously attached to every
input step and lingered in the chat forever. We explicitly send
``remove_keyboard`` (the marker that clears any reply keyboard) on /start
and other entry points so the stale button disappears from the chat.
"""

from __future__ import annotations

import logging

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import Message

from bot.keyboards.inline import main_menu_keyboard
from bot.keyboards.reply import remove_keyboard
from bot.services.notification import NotificationService
from bot.utils.texts import HELP_TEXT

logger = logging.getLogger(__name__)
router = Router()


async def _show_main_menu(message: Message, text: str) -> None:
    """Clear any stale reply keyboard, then send the inline main menu.

    The first ``answer()`` carries ``reply_markup=remove_keyboard`` so
    Telegram forgets the previous persistent reply keyboard (e.g. the old
    "❌ Отмена" button). The second ``answer()`` shows the inline menu.
    """
    await message.answer("⚪️", reply_markup=remove_keyboard)
    await message.answer(text, reply_markup=main_menu_keyboard())


@router.message(CommandStart())
async def cmd_start(
    message: Message,
    notification_service: NotificationService,
) -> None:
    """Handle /start command.

    ``notification_service`` is injected by aiogram's dependency injection
    (it is registered on the dispatcher's ``workflow_data`` in main.py).
    """
    await notification_service.send_welcome(message.chat.id)

    await _show_main_menu(
        message,
        "🤖 <b>🏥 Аптечка Бот</b>\n\n"
        "Привет! Я помогу тебе вести учёт домашних лекарств.\n"
        "Добавляй лекарства, следи за сроками годности, "
        "получай уведомления об истечении.\n\n"
        "<b>Категории:</b> 👂 ухо, 👄 горло, 👃 нос, 🫃 живот, "
        "🌡️ температура, 🤧 аллергия, 💊 боль, ❤️ сердце, "
        "🧴 кожа, 🩹 первая помощь, 📦 прочее\n\n"
        "Выбери действие в меню ниже:",
    )


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    """Handle /help command."""
    await _show_main_menu(message, HELP_TEXT)


@router.message(Command("menu"))
async def cmd_menu(message: Message) -> None:
    """Handle /menu command — return to main menu."""
    await _show_main_menu(message, "🏠 Главное меню:")
