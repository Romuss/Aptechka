"""
Settings & archive handler — a sub-menu off the main menu.

Holds the "Clear all" action (removed from the main menu for safety) and
the restore flow for archived medicines, fixing the "no undo" UX trap from
the architecture review.
"""

from __future__ import annotations

import logging

from aiogram import F, Router
from aiogram.types import CallbackQuery

from bot.keyboards.inline import (
    main_menu_keyboard,
    settings_menu_keyboard,
    archived_list_keyboard,
    yes_no_keyboard,
)
from bot.repositories.medicine import MedicineRepository
from bot.utils.texts import medicine_card

logger = logging.getLogger(__name__)
router = Router()


@router.callback_query(F.data == "settings")
async def cb_settings(callback: CallbackQuery) -> None:
    """Open the settings sub-menu."""
    await callback.message.edit_text(
        "⚙️ <b>Настройки:</b>\n\n"
        "Здесь можно управлять архивом и очисткой аптечки.",
        reply_markup=settings_menu_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data == "archived")
async def cb_archived_list(callback: CallbackQuery) -> None:
    """Show archived medicines with restore buttons."""
    archived = await MedicineRepository.get_archived(limit=50)

    if not archived:
        await callback.message.edit_text(
            "📦 Архив пуст — нет удалённых лекарств.",
            reply_markup=settings_menu_keyboard(),
        )
        await callback.answer()
        return

    count = await MedicineRepository.count_archived()
    await callback.message.edit_text(
        f"📦 <b>Архив ({count})</b>\n\nВыбери лекарство для восстановления:",
        reply_markup=archived_list_keyboard(archived),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("restore_"))
async def cb_restore(callback: CallbackQuery) -> None:
    """Restore an archived medicine."""
    medicine_id = int(callback.data.split("_")[1])
    medicine = await MedicineRepository.restore(medicine_id)
    if medicine is None:
        await callback.answer("❌ Лекарство не найдено в архиве", show_alert=True)
        return

    await callback.message.edit_text(
        f"✅ <b>Восстановлено из архива!</b>\n\n{medicine_card(medicine)}",
        reply_markup=main_menu_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data == "clear_all")
async def cb_clear_all_confirm(callback: CallbackQuery) -> None:
    """Show confirmation before clearing all medicines."""
    total = await MedicineRepository.count()
    if total == 0:
        await callback.message.edit_text(
            "📋 В аптечке и так пусто.",
            reply_markup=settings_menu_keyboard(),
        )
        await callback.answer()
        return

    await callback.message.edit_text(
        f"🗑 <b>Очистить всю аптечку?</b>\n\n"
        f"Будет заархивировано <b>{total} лекарств</b>\n"
        f"Данные останутся в архиве (можно восстановить из ⚙️ Настройки).\n\n"
        f"Это действие можно отменить через архив.",
        reply_markup=yes_no_keyboard("clear_all"),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("clear_all_"))
async def cb_clear_all_exec(callback: CallbackQuery) -> None:
    """Execute or cancel clear all."""
    if callback.data == "clear_all_yes":
        count = await MedicineRepository.clear_all()
        await callback.message.edit_text(
            f"✅ Очищено: <b>{count} лекарств</b> перемещено в архив.\n\n"
            "Восстановить можно в ⚙️ Настройки → 📦 Архив.",
            reply_markup=settings_menu_keyboard(),
        )
    else:
        await callback.message.edit_text(
            "↩️ Очистка отменена.",
            reply_markup=settings_menu_keyboard(),
        )
    await callback.answer()
