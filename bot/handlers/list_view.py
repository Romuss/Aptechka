"""
Handlers for listing medicines — all, by category, children, expiring, search, summary.

All list rendering goes through bot.services.views to avoid duplicating the
empty-list / paginated-render logic that previously existed in both
handlers/callback.py and this module.
"""

from __future__ import annotations

import logging

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from bot.config import config
from bot.keyboards.inline import main_menu_keyboard
from bot.keyboards.reply import remove_keyboard
from bot.repositories.medicine import MedicineRepository
from bot.services.views import (
    render_all_medicines_list,
    render_categories,
    render_child_medicines,
)
from bot.utils.texts import format_expiring_message

logger = logging.getLogger(__name__)
router = Router()


@router.message(Command("list"))
@router.message(F.text == "📋 Все лекарства")
async def cmd_list_all(message: Message) -> None:
    """Show all non-archived medicines."""
    await render_all_medicines_list(message, edit=False)


@router.message(Command("categories"))
@router.message(F.text == "📂 По категориям")
async def cmd_categories(message: Message) -> None:
    """Show medicines grouped by category."""
    await render_categories(message, edit=False)


@router.message(Command("child"))
@router.message(F.text == "👶 Детские")
async def cmd_child(message: Message) -> None:
    """Show children's medicines."""
    await render_child_medicines(message, edit=False)


@router.message(Command("expiring"))
@router.message(F.text == "⚠️ Истекает скоро")
async def cmd_expiring(message: Message) -> None:
    """Show expiring medicines (uses shared formatting)."""
    text = await format_expiring_message(days_before=config.notification_days_before)
    await message.answer(text, reply_markup=main_menu_keyboard())


@router.message(Command("search"))
@router.message(F.text == "🔍 Поиск")
async def cmd_search(message: Message, state: FSMContext) -> None:
    """Start search mode — enters FSM search state."""
    from bot.handlers.callback import SearchState

    await state.set_state(SearchState.waiting_for_query)
    await message.answer(
        "🔍 Введи название лекарства для поиска:\n\n"
        "Например: <i>Парацетамол</i>\n"
        "Чтобы прервать — /cancel",
        reply_markup=remove_keyboard,
    )


@router.message(Command("summary"))
@router.message(F.text == "📊 Сводка")
async def cmd_summary(message: Message) -> None:
    """Show quick summary of medicine stats."""
    stats = await MedicineRepository.get_stats()

    good = stats["expired"] == 0 and stats["expiring"] == 0
    status_line = (
        "✅ Всё отлично!"
        if good
        else '⚠️ Есть проблемы, проверь раздел "Истекает скоро"!'
    )

    text = (
        "📊 <b>Сводка по аптечке:</b>\n\n"
        f"💊 Всего лекарств: {stats['total']}\n"
        f"❌ Просрочено: {stats['expired']}\n"
        f"⚠️ Истекает скоро: {stats['expiring']}\n"
        f"🔓 Просрочено после вскрытия: {stats['expired_after_open']}\n\n"
        f"{status_line}"
    )
    await message.answer(text, reply_markup=main_menu_keyboard())
