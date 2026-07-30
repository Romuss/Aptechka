"""
Add medicine FSM handler — simplified wizard.

The previous design attached a persistent "❌ Отмена" reply keyboard to
every input step. That button appeared everywhere and cluttered the UI.
Now input steps use ``remove_keyboard`` (clears the reply keyboard area
entirely). The user cancels via the inline "❌ Отмена" button shown with
the first prompt, or the ``/cancel`` command anytime.
"""

from __future__ import annotations

import logging
from datetime import date

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from bot.keyboards.inline import (
    category_selection_keyboard,
    confirm_cancel_keyboard,
    drop_type_keyboard,
    form_selection_keyboard,
    main_menu_keyboard,
    medicine_card_keyboard,
    opened_date_keyboard,
    yes_no_keyboard,
)
from bot.keyboards.reply import remove_keyboard
from bot.models.enums import Category
from bot.models.medicine import DropType, MedicineForm
from bot.repositories.medicine import MedicineRepository
from bot.utils.dates import format_date, parse_date
from bot.utils.texts import medicine_card

logger = logging.getLogger(__name__)
router = Router()


class AddMedicine(StatesGroup):
    name = State()
    category = State()
    form = State()
    drop_type = State()
    is_child = State()
    expiration_date = State()
    opened_choice = State()
    opened_date = State()
    shelf_life_days = State()
    purpose = State()
    confirm = State()


@router.message(Command("add"))
@router.message(F.text == "➕ Добавить")
async def cmd_add(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(
        "💊 <b>Добавление лекарства</b>\n\n"
        "Шаг 1: Введи <b>название</b>.\n"
        "Например: <i>Нурофен, Парацетамол</i>\n\n"
        "Чтобы прервать — /cancel",
        reply_markup=remove_keyboard,
    )
    await state.set_state(AddMedicine.name)


@router.message(AddMedicine.name, F.text)
async def add_name(message: Message, state: FSMContext) -> None:
    name = message.text.strip()
    if len(name) < 1 or len(name) > 255:
        await message.answer("❌ От 1 до 255 символов. Попробуй ещё раз:")
        return
    await state.update_data(name=name)
    await message.answer(
        "Шаг 2: Выбери <b>категорию</b>:",
        reply_markup=category_selection_keyboard(),
    )
    await state.set_state(AddMedicine.category)


@router.callback_query(AddMedicine.category, F.data.startswith("cat_"))
async def add_category(callback: CallbackQuery, state: FSMContext) -> None:
    try:
        cat = Category(callback.data[4:])
    except ValueError:
        await callback.answer("❌", show_alert=True)
        return
    await state.update_data(category=cat)
    await callback.message.edit_text(
        "Шаг 3: Выбери <b>форму</b>:",
        reply_markup=form_selection_keyboard(),
    )
    await state.set_state(AddMedicine.form)
    await callback.answer()


@router.callback_query(AddMedicine.form, F.data.startswith("form_"))
async def add_form(callback: CallbackQuery, state: FSMContext) -> None:
    val = callback.data[5:]
    form = None
    for f in MedicineForm:
        if f.value == val:
            form = f
            break
    if form is None:
        await callback.answer("❌ Неверная форма", show_alert=True)
        return
    await state.update_data(form=form)

    # If drops, ask for sub-type first
    if val == "капли":
        await callback.message.edit_text(
            "Шаг 3а: Выбери <b>тип капель</b>:",
            reply_markup=drop_type_keyboard(),
        )
        await state.set_state(AddMedicine.drop_type)
        await callback.answer()
        return

    await callback.message.edit_text(
        "Шаг 4: Это <b>детское</b>?",
        reply_markup=yes_no_keyboard("child"),
    )
    await state.set_state(AddMedicine.is_child)
    await callback.answer()


@router.callback_query(AddMedicine.drop_type, F.data.startswith("drop_"))
async def add_drop_type(callback: CallbackQuery, state: FSMContext) -> None:
    val = callback.data[5:]
    for dt in DropType:
        if dt.value == val:
            await state.update_data(drop_type=dt)
            break
    await callback.message.edit_text(
        "Шаг 4: Это <b>детское</b>?",
        reply_markup=yes_no_keyboard("child"),
    )
    await state.set_state(AddMedicine.is_child)
    await callback.answer()


@router.callback_query(AddMedicine.is_child, F.data.startswith("child_"))
async def add_is_child(callback: CallbackQuery, state: FSMContext) -> None:
    await state.update_data(is_child=callback.data == "child_yes")
    await callback.message.edit_text(
        "Шаг 5: Введи <b>срок годности</b> (ДД.ММ.ГГГГ).\n"
        "Например: <i>25.12.2026</i>\n\n"
        "Чтобы прервать — /cancel",
        reply_markup=None,
    )
    await state.set_state(AddMedicine.expiration_date)
    await callback.answer()


@router.message(AddMedicine.expiration_date, F.text)
async def add_date(message: Message, state: FSMContext) -> None:
    parsed = parse_date(message.text)
    if not parsed:
        await message.answer("❌ Формат ДД.ММ.ГГГГ:")
        return
    await state.update_data(expiration_date=parsed)
    await message.answer(
        "Шаг 6: Лекарство уже <b>вскрыто</b>?",
        reply_markup=yes_no_keyboard("opened"),
    )
    await state.set_state(AddMedicine.opened_choice)


@router.callback_query(AddMedicine.opened_choice, F.data.startswith("opened_"))
async def add_opened(callback: CallbackQuery, state: FSMContext) -> None:
    if callback.data == "opened_no":
        await state.update_data(shelf_life_after_open_days=None)
        await state.update_data(opened_date=None)
        await callback.message.edit_text(
            "Шаг 8: Укажи <b>назначение</b> (от чего).\n"
            "Например: <i>от головной боли</i>\n"
            "Или напиши <b>пропустить</b>\n\n"
            "Чтобы прервать — /cancel",
            reply_markup=None,
        )
        await state.set_state(AddMedicine.purpose)
        await callback.answer()
        return

    data = await state.get_data()
    form = data.get("form")

    # Таблетки и жидкости: дата вскрытия = сегодня, сразу спрашиваем дни
    if form in (MedicineForm.TABLETS, MedicineForm.LIQUID):
        await state.update_data(opened_date=date.today())
        await callback.message.edit_text(
            "Шаг 7: Сколько дней хранить после вскрытия?\n"
            "Например: <i>30</i> (для капель)\n"
            "Если не знаешь — напиши <b>0</b>\n\n"
            "Чтобы прервать — /cancel",
            reply_markup=None,
        )
        await state.set_state(AddMedicine.shelf_life_days)
        await callback.answer()
        return

    # Сиропы, суспензии и капли: показать выбор «Сегодня» или «Ввести дату»
    await callback.message.edit_text(
        "Шаг 6а: Выбери <b>дату вскрытия</b>:",
        reply_markup=opened_date_keyboard(),
    )
    await state.set_state(AddMedicine.opened_date)
    await callback.answer()


# --- Callback handlers for opened_date keyboard ---

@router.callback_query(AddMedicine.opened_date, F.data == "opened_today")
async def opened_today_cb(callback: CallbackQuery, state: FSMContext) -> None:
    await state.update_data(opened_date=date.today())
    await callback.message.edit_text(
        "Шаг 7: Сколько дней хранить после вскрытия?\n"
        "Например: <i>30</i> (для капель)\n"
        "Если не знаешь — напиши <b>0</b>\n\n"
        "Чтобы прервать — /cancel",
        reply_markup=None,
    )
    await state.set_state(AddMedicine.shelf_life_days)
    await callback.answer()


@router.callback_query(AddMedicine.opened_date, F.data == "opened_manual")
async def opened_manual_cb(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.message.edit_text(
        "Шаг 6а: Введи <b>дату вскрытия</b> (ДД.ММ.ГГГГ).\n"
        "Например: <i>15.01.2026</i>\n\n"
        "Чтобы прервать — /cancel",
        reply_markup=None,
    )
    await callback.answer()


# --- Text input for manual opened_date ---

@router.message(AddMedicine.opened_date, F.text)
async def add_opened_date_text(message: Message, state: FSMContext) -> None:
    parsed = parse_date(message.text)
    if not parsed:
        await message.answer("❌ Формат ДД.ММ.ГГГГ:")
        return
    await state.update_data(opened_date=parsed)
    await message.answer(
        "Шаг 7: Сколько дней хранить после вскрытия?\n"
        "Например: <i>30</i> (для капель)\n"
        "Если не знаешь — напиши <b>0</b>\n\n"
        "Чтобы прервать — /cancel",
        reply_markup=remove_keyboard,
    )
    await state.set_state(AddMedicine.shelf_life_days)


@router.message(AddMedicine.shelf_life_days, F.text)
async def add_shelf(message: Message, state: FSMContext) -> None:
    text = message.text.strip().lower()
    days = None
    if text not in ("пропустить", "skip", "-", "0", ""):
        try:
            days = max(int(text), 1)
        except ValueError:
            await message.answer("❌ Введи число дней:")
            return
    await state.update_data(shelf_life_after_open_days=days)
    await message.answer(
        "Шаг 8: Укажи <b>назначение</b> (от чего).\n"
        "Например: <i>от головной боли</i>\n"
        "Или <b>пропустить</b>\n\n"
        "Чтобы прервать — /cancel",
        reply_markup=remove_keyboard,
    )
    await state.set_state(AddMedicine.purpose)


@router.message(AddMedicine.purpose, F.text)
async def add_purpose(message: Message, state: FSMContext) -> None:
    p = message.text.strip()
    await state.update_data(purpose=None if p.lower() in ("пропустить", "skip", "-", "") else p)
    data = await state.get_data()
    cat = data.get("category")
    form = data.get("form") or MedicineForm.TABLETS
    exp = data.get("expiration_date")
    opened = data.get("opened_date")
    shelf_days = data.get("shelf_life_after_open_days")
    shelf = f"🔓 Дата вскрытия: {format_date(opened)} ({shelf_days} дн.)" if opened and shelf_days else "🔒 Не вскрыто"
    child = "👶 Детское" if data.get("is_child") else "🧑 Взрослое"
    drop_type = data.get("drop_type")
    drop_line = f" {drop_type.emoji} {drop_type.value.capitalize()}" if drop_type else ""

    lines = [
        "📋 <b>Проверь данные:</b>",
        "",
        f"💊 Название: {data.get('name', '?')}",
        f"📂 Категория: {cat.emoji} {cat.value.capitalize() if cat else '?'}",
        f"📦 Форма: {form.emoji} {form.value}{drop_line}",
        f"👤 {child}",
        f"📅 Срок: {format_date(exp) if exp else '?'}",
        f"{shelf}",
        f"📝 Назначение: {data.get('purpose') or '—'}",
        "",
        "<b>Сохранить?</b>",
    ]
    await message.answer("\n".join(lines), reply_markup=remove_keyboard)
    # Inline confirm/cancel is enough; reply keyboard already removed above.
    await message.answer("Выбери:", reply_markup=confirm_cancel_keyboard())
    await state.set_state(AddMedicine.confirm)


@router.callback_query(AddMedicine.confirm, F.data == "confirm_save")
async def confirm_save(callback: CallbackQuery, state: FSMContext) -> None:
    d = await state.get_data()
    try:
        m = await MedicineRepository.create(
            name=d["name"],
            category=d["category"],
            form=d.get("form", MedicineForm.TABLETS),
            drop_type=d.get("drop_type"),
            is_child=d.get("is_child", False),
            purpose=d.get("purpose"),
            expiration_date=d["expiration_date"],
            opened_date=d.get("opened_date"),
            shelf_life_after_open_days=d.get("shelf_life_after_open_days"),
        )
        await callback.message.edit_text(
            f"✅ <b>Добавлено!</b>\n\n{medicine_card(m)}", reply_markup=None
        )
        await callback.message.answer(
            "🏠 Главное меню:", reply_markup=main_menu_keyboard()
        )
    except (KeyError, ValueError, TypeError) as e:
        logger.warning("Confirm save: invalid state data: %s", e, exc_info=True)
        await callback.message.edit_text(
            "❌ Не удалось сохранить — данные были неполными. Попробуй ещё раз.",
            reply_markup=None,
        )
        await callback.message.answer(
            "🏠 Меню:", reply_markup=main_menu_keyboard()
        )
    except Exception as e:
        logger.error("Save error: %s", e, exc_info=True)
        await callback.message.edit_text(
            "❌ Произошла ошибка при сохранении. Попробуй позже.",
            reply_markup=None,
        )
        await callback.message.answer(
            "🏠 Меню:", reply_markup=main_menu_keyboard()
        )
    await state.clear()
    await callback.answer()


@router.callback_query(AddMedicine.confirm, F.data == "cancel")
async def cancel_add(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.edit_text("❌ Отменено.", reply_markup=None)
    await callback.message.answer("🏠 Главное меню:", reply_markup=main_menu_keyboard())
    await callback.answer()


@router.message(Command("cancel"))
@router.message(F.text == "❌ Отмена")
async def cmd_cancel(message: Message, state: FSMContext) -> None:
    """Cancel any active FSM flow and return to the main menu."""
    if await state.get_state() is None:
        await message.answer("❌ Нечего отменять.", reply_markup=main_menu_keyboard())
        return
    await state.clear()
    await message.answer("❌ Отменено.", reply_markup=remove_keyboard)
    await message.answer("🏠 Главное меню:", reply_markup=main_menu_keyboard())
