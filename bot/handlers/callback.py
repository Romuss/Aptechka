"""
Central callback query handler for navigation and actions.

Notes on router ordering
------------------------
This router is registered FIRST in create_dispatcher() so it intercepts
every callback query, including the ones that start FSM flows (e.g. "add").
FSM-state-filtered handlers live in handlers/add.py and handlers/edit.py.

The list/categories/child renders were extracted to bot.services.views so
this module no longer duplicates that logic.
"""

from __future__ import annotations

import logging
from functools import wraps

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from bot.config import config
from bot.keyboards.inline import (
    category_selection_keyboard,
    main_menu_keyboard,
    medicine_card_keyboard,
    medicine_list_keyboard,
)
from bot.keyboards.reply import remove_keyboard
from bot.models.enums import Category
from bot.repositories.medicine import MedicineRepository
from bot.services.views import (
    render_all_medicines_list,
    render_categories,
    render_child_medicines,
)
from bot.utils.texts import medicine_card, medicine_list_item

logger = logging.getLogger(__name__)
router = Router()

PAGE_SIZE = 10


def safe_callback(handler):
    """Decorator to handle TelegramBadRequest in callback handlers.

    Catches message-too-old errors and logs them gracefully.
    """

    @wraps(handler)
    async def wrapper(callback: CallbackQuery, *args, **kwargs):
        try:
            return await handler(callback, *args, **kwargs)
        except TelegramBadRequest as e:
            error_msg = str(e)
            if "query is too old" in error_msg.lower():
                logger.debug(
                    "Ignored expired callback query from user %d",
                    callback.from_user.id,
                )
            else:
                logger.warning(
                    "TelegramBadRequest in callback %s: %s",
                    handler.__name__,
                    error_msg,
                )
            try:
                await callback.answer()
            except Exception:
                pass
        except Exception as e:
            logger.error(
                "Unhandled error in callback %s: %s",
                handler.__name__,
                e,
                exc_info=True,
            )
            try:
                await callback.answer("❌ Произошла ошибка", show_alert=True)
            except Exception:
                pass

    return wrapper


class SearchState(StatesGroup):
    """FSM state for search mode."""

    waiting_for_query = State()


def safe_edit(message, text, reply_markup=None):
    """Edit message text, ignoring 'message is not modified' errors."""
    try:
        return message.edit_text(text, reply_markup=reply_markup)
    except Exception as e:
        error_msg = str(e)
        if "message is not modified" not in error_msg.lower():
            logger.warning("safe_edit failed: %s", error_msg)


# ----------------------------------------------------------------- navigation


@router.callback_query(F.data == "main_menu")
async def go_main_menu(callback: CallbackQuery) -> None:
    """Return to main menu."""
    await callback.message.edit_text(
        "🏠 <b>Главное меню:</b>\n\nВыбери действие:",
        reply_markup=main_menu_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data == "list_all")
async def cb_list_all(callback: CallbackQuery) -> None:
    """Show all medicines (paginated) — rendered via shared helper."""
    await render_all_medicines_list(callback.message, edit=True)
    await callback.answer()


@router.callback_query(F.data == "search")
async def cb_search(callback: CallbackQuery, state: FSMContext) -> None:
    """Prompt search query — enters FSM search state."""
    await state.set_state(SearchState.waiting_for_query)
    await callback.message.edit_text(
        "🔍 Введи название лекарства для поиска:",
        reply_markup=None,
    )
    await callback.message.answer(
        "Например: <i>Парацетамол</i>\n\n"
        "Чтобы прервать — /cancel",
        reply_markup=remove_keyboard,
    )
    await callback.answer()


@router.message(SearchState.waiting_for_query, F.text)
async def search_handler(message: Message, state: FSMContext) -> None:
    """Handle search query text.

    Search matches medicine name and purpose (case-insensitive). The old
    semantic-category search (mapping "боль" to all pain meds) was removed
    as surprising UX — see the architecture review.
    """
    text = message.text.strip()
    if not text or text.startswith("/"):
        await state.clear()
        return

    medicines = await MedicineRepository.search(text)
    await state.clear()

    if not medicines:
        await message.answer(
            f"🔍 Поиск по «{text}» — ничего не найдено.\n\n"
            "Поиск идёт по названию, назначению, форме\n"
            "(крем/спрей/капли/...), типу капель и категории.\n"
            "Попробуй другое слово или нажми /add чтобы добавить.",
            reply_markup=main_menu_keyboard(),
        )
        return

    await message.answer(
        f"🔍 <b>Результаты поиска по «{text}» ({len(medicines)}):</b>\n"
        f"Поиск по названию, назначению, форме, типу капель и категории",
        reply_markup=remove_keyboard,
    )
    count = len(medicines)
    await message.answer(
        "Выбери лекарство:",
        reply_markup=medicine_list_keyboard(
            medicines[:PAGE_SIZE], page=0, page_size=PAGE_SIZE, total=PAGE_SIZE
        ),
    )
    if count > PAGE_SIZE:
        await message.answer(
            f"... и ещё {count - PAGE_SIZE} — уточни запрос, чтобы увидеть остальные."
        )


@router.callback_query(F.data == "add")
async def cb_add(callback: CallbackQuery, state: FSMContext) -> None:
    """Start add flow from inline button."""
    from bot.handlers.add import AddMedicine

    await state.clear()
    await state.set_state(AddMedicine.name)
    await callback.message.edit_text(
        "💊 <b>Добавление нового лекарства</b>\n\n"
        "Шаг 1 из 8: Введи <b>название</b> лекарства.\n\n"
        "Например: <i>Парацетамол, Амоксициллин, Витамин D</i>",
        reply_markup=None,
    )
    await callback.message.answer(
        "Введи название:\n\nЧтобы прервать — /cancel",
        reply_markup=remove_keyboard,
    )
    await callback.answer()


@router.callback_query(F.data == "categories")
async def cb_categories(callback: CallbackQuery) -> None:
    """Show categories with counts — rendered via shared helper."""
    await render_categories(callback.message, edit=True)
    await callback.answer()


@router.callback_query(F.data.startswith("viewcat_"))
async def cb_category_view(callback: CallbackQuery) -> None:
    """Show medicines in a specific category."""
    category_value = callback.data[8:]
    try:
        category = Category(category_value)
    except ValueError:
        await callback.answer("❌ Неверная категория", show_alert=True)
        return

    medicines = await MedicineRepository.get_by_category(category)
    if not medicines:
        await safe_edit(
            callback.message,
            f"{category.emoji} <b>{category.value.capitalize()}</b> — пусто.",
            reply_markup=category_selection_keyboard(),
        )
        await callback.answer()
        return

    count = len(medicines)
    # Pass only the first page to the keyboard and report a 1-page total
    # so ➡️ doesn't fire (paging across categories isn't wired — ``page_N``
    # would hit ``get_all`` instead of ``get_by_category``). Title still
    # shows the TOTAL count.
    await safe_edit(
        callback.message,
        f"{category.emoji} <b>{category.value.capitalize()} ({count})</b>",
        reply_markup=medicine_list_keyboard(
            medicines[:PAGE_SIZE], page=0, page_size=PAGE_SIZE, total=PAGE_SIZE
        ),
    )
    await callback.answer()


@router.callback_query(F.data == "expiring")
async def cb_expiring(callback: CallbackQuery) -> None:
    """Show expiring medicines (uses shared formatting)."""
    from bot.utils.texts import format_expiring_message

    text = await format_expiring_message(days_before=config.notification_days_before)
    await callback.message.edit_text(text, reply_markup=main_menu_keyboard())
    await callback.answer()


@router.callback_query(F.data == "child")
async def cb_child(callback: CallbackQuery) -> None:
    """Show children's medicines — rendered via shared helper."""
    await render_child_medicines(callback.message, edit=True)
    await callback.answer()


@router.callback_query(F.data == "summary")
async def cb_summary(callback: CallbackQuery) -> None:
    """Show quick summary (uses single-query get_stats)."""
    stats = await MedicineRepository.get_stats()

    good = stats["expired"] == 0 and stats["expiring"] == 0
    status_line = (
        "✅ Всё отлично!"
        if good
        else "⚠️ Есть проблемы, проверь «⚠️ Истекает скоро»"
    )

    text = (
        "📊 <b>Сводка по аптечке:</b>\n\n"
        f"💊 Всего лекарств: {stats['total']}\n"
        f"❌ Просрочено: {stats['expired']}\n"
        f"⚠️ Истекает скоро: {stats['expiring']}\n"
        f"🔓 Просрочено после вскрытия: {stats['expired_after_open']}\n\n"
        f"{status_line}"
    )
    await callback.message.edit_text(text, reply_markup=main_menu_keyboard())
    await callback.answer()


@router.callback_query(F.data.startswith("view_"))
async def cb_view_medicine(callback: CallbackQuery) -> None:
    """Show medicine card."""
    medicine_id = int(callback.data.split("_")[1])
    medicine = await MedicineRepository.get_by_id(medicine_id)
    if not medicine:
        await callback.answer("❌ Лекарство не найдено", show_alert=True)
        return

    await callback.message.edit_text(
        medicine_card(medicine),
        reply_markup=medicine_card_keyboard(medicine_id),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("page_"))
async def cb_pagination(callback: CallbackQuery) -> None:
    """Handle pagination — fetch specific page from DB."""
    page = int(callback.data.split("_")[1])
    total = await MedicineRepository.count()
    medicines = await MedicineRepository.get_all(
        offset=page * PAGE_SIZE, limit=PAGE_SIZE
    )

    await callback.message.edit_text(
        f"📋 <b>Все лекарства ({total})</b>",
        reply_markup=medicine_list_keyboard(
            medicines, page=page, page_size=PAGE_SIZE, total=total
        ),
    )
    await callback.answer()


@router.callback_query(F.data == "page_info")
async def cb_page_info(callback: CallbackQuery) -> None:
    """Handle page info tap."""
    await callback.answer()


@router.callback_query(F.data == "cancel")
async def cb_cancel(callback: CallbackQuery) -> None:
    """Generic cancel action."""
    await callback.message.edit_text(
        "❌ Действие отменено.",
        reply_markup=main_menu_keyboard(),
    )
    await callback.answer()
