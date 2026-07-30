"""
Edit/delete medicine FSM handler.

Also hosts the «🔓 Отметить вскрытым» mini-wizard so the user can set the
opened date + post-open shelf-life in one flow directly from the medicine
card (without going through the Edit-field menu twice).
"""

from __future__ import annotations

import logging
from datetime import date

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from bot.keyboards.inline import (
    edit_field_keyboard,
    main_menu_keyboard,
    mark_opened_keyboard,
    medicine_card_keyboard,
    category_selection_keyboard,
    yes_no_keyboard,
)
from bot.keyboards.reply import remove_keyboard
from bot.models.enums import Category
from bot.repositories.medicine import MedicineRepository
from bot.utils.dates import format_date, parse_date
from bot.utils.texts import medicine_card

logger = logging.getLogger(__name__)
router = Router()


class EditMedicine(StatesGroup):
    """FSM states for editing a medicine."""

    select_field = State()
    edit_value = State()
    confirm_delete = State()
    # Mini-wizard for the «🔓 Отметить вскрытым» quick action.
    mark_opened = State()
    mark_opened_days = State()


FIELD_LABELS = {
    "name": "💊 Название",
    "category": "📂 Категория",
    "is_child": "👶 Детское/Взрослое",
    "expiration_date": "📅 Срок годности",
    "opened_date": "🔓 Дата вскрытия",
    "shelf_life_after_open_days": "⏳ Срок после вскрытия (дни)",
    "purpose": "📝 Назначение",
    "quantity": "📦 Количество",
    "notes": "📋 Заметки",
}


@router.callback_query(F.data.startswith("edit_") & ~F.data.startswith("edit_field_"))
async def start_edit(callback: CallbackQuery, state: FSMContext) -> None:
    """Start edit flow for a medicine."""
    medicine_id = int(callback.data.split("_")[1])
    medicine = await MedicineRepository.get_by_id(medicine_id)
    if not medicine:
        await callback.answer("❌ Лекарство не найдено", show_alert=True)
        return

    await state.update_data(medicine_id=medicine_id)
    await callback.message.edit_text(
        f"✏️ <b>Редактирование:</b>\n\n{medicine_card(medicine)}\n\n"
        f"<b>Выбери поле для изменения:</b>",
        reply_markup=edit_field_keyboard(medicine_id),
    )
    await state.set_state(EditMedicine.select_field)
    await callback.answer()


@router.callback_query(EditMedicine.select_field, F.data.startswith("edit_field_"))
async def select_field(callback: CallbackQuery, state: FSMContext) -> None:
    """Handle field selection for editing."""
    parts = callback.data.split("_", 3)
    if len(parts) < 4:
        await callback.answer("❌ Неверный запрос", show_alert=True)
        return

    medicine_id = int(parts[2])
    field = parts[3]

    await state.update_data(edit_field=field, medicine_id=medicine_id)

    field_label = FIELD_LABELS.get(field, field)

    if field == "category":
        await callback.message.edit_text(
            f"✏️ <b>Изменение: {field_label}</b>\n\nВыбери новую категорию:",
            reply_markup=category_selection_keyboard(),
        )
    elif field == "is_child":
        await callback.message.edit_text(
            f"✏️ <b>Изменение: {field_label}</b>\n\nЭто детское лекарство?",
            reply_markup=yes_no_keyboard("edit_child"),
        )
    elif field == "opened_date":
        await callback.message.edit_text(
            f"✏️ <b>Изменение: {field_label}</b>\n\n"
            f"Введи новую дату вскрытия (ДД.ММ.ГГГГ)\n"
            f"или отправь <b>-</b> чтобы очистить поле.\n\n"
            f"Чтобы прервать — /cancel",
            reply_markup=None,
        )
    elif field == "shelf_life_after_open_days":
        await callback.message.edit_text(
            f"✏️ <b>Изменение: {field_label}</b>\n\n"
            f"Введи новое количество дней (число)\n"
            f"или отправь <b>0</b> или <b>-</b> чтобы очистить.\n\n"
            f"Чтобы прервать — /cancel",
            reply_markup=None,
        )
    else:
        await callback.message.edit_text(
            f"✏️ <b>Изменение: {field_label}</b>\n\nВведи новое значение.\n\n"
            f"Чтобы прервать — /cancel",
            reply_markup=None,
        )

    await state.set_state(EditMedicine.edit_value)
    await callback.answer()


@router.callback_query(EditMedicine.edit_value, F.data.startswith("edit_child_"))
async def edit_is_child(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    medicine_id = data["medicine_id"]
    is_child = callback.data == "edit_child_yes"

    await MedicineRepository.update(medicine_id, is_child=is_child)
    medicine = await MedicineRepository.get_by_id(medicine_id)

    await callback.message.edit_text(
        f"✅ <b>Поле обновлено!</b>\n\n{medicine_card(medicine)}",
        reply_markup=medicine_card_keyboard(medicine_id),
    )
    await state.clear()
    await callback.answer()


@router.callback_query(EditMedicine.edit_value, F.data.startswith("cat_"))
async def edit_category(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    medicine_id = data["medicine_id"]
    category_value = callback.data[4:]

    try:
        category = Category(category_value)
    except ValueError:
        await callback.answer("❌ Неверная категория", show_alert=True)
        return

    await MedicineRepository.update(medicine_id, category=category)
    medicine = await MedicineRepository.get_by_id(medicine_id)

    await callback.message.edit_text(
        f"✅ <b>Поле обновлено!</b>\n\n{medicine_card(medicine)}",
        reply_markup=medicine_card_keyboard(medicine_id),
    )
    await state.clear()
    await callback.answer()


@router.message(EditMedicine.edit_value, F.text)
async def edit_text_field(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    medicine_id = data.get("medicine_id")
    field = data.get("edit_field")
    if not medicine_id or not field:
        # State got cleared or entered without going through the field picker.
        await message.answer(
            "❌ Земля ушла из-под ног — начни заново через ✏️ Редактировать.",
            reply_markup=main_menu_keyboard(),
        )
        await state.clear()
        return
    value = message.text.strip()

    processed_value = None
    error_msg = None

    if field == "expiration_date":
        parsed = parse_date(value)
        if parsed is None:
            error_msg = "❌ Неверный формат даты. Используй ДД.ММ.ГГГГ."
        else:
            processed_value = parsed
    elif field == "opened_date":
        if value in ("-", "пропустить", "clear", ""):
            processed_value = None
        else:
            parsed = parse_date(value)
            if parsed is None:
                error_msg = "❌ Неверный формат даты. Используй ДД.ММ.ГГГГ."
            else:
                processed_value = parsed
    elif field == "shelf_life_after_open_days":
        if value in ("-", "0", "пропустить", ""):
            processed_value = None
        else:
            try:
                val = int(value)
                processed_value = val if val > 0 else None
            except ValueError:
                error_msg = "❌ Введи число дней (например, 30)."
    elif field == "quantity":
        if value in ("-", "0", "пропустить", ""):
            processed_value = None
        else:
            try:
                val = int(value)
                processed_value = val if val > 0 else None
            except ValueError:
                error_msg = "❌ Введи число."
    elif field == "is_child":
        processed_value = value.lower() in ("да", "yes", "1", "true", "детское")
    elif field == "name":
        if len(value) < 1 or len(value) > 255:
            error_msg = "❌ Название должно быть от 1 до 255 символов."
        else:
            processed_value = value
    else:
        processed_value = value if value not in ("-", "пропустить", "") else None

    if error_msg:
        await message.answer(error_msg)
        return

    await MedicineRepository.update(medicine_id, **{field: processed_value})
    medicine = await MedicineRepository.get_by_id(medicine_id)

    if medicine:
        await message.answer(
            f"✅ <b>Поле обновлено!</b>\n\n{medicine_card(medicine)}",
            reply_markup=medicine_card_keyboard(medicine_id),
        )
        await message.answer(
            "💡 Используй кнопки ниже для дальнейших действий:",
            reply_markup=remove_keyboard,
        )
    else:
        await message.answer(
            "❌ Лекарство не найдено.",
            reply_markup=main_menu_keyboard(),
        )

    await state.clear()


# --- MARK OPENED FLOW (mini-wizard) ---
# Entry: "opened_<id>" button on the medicine card. Sets opened_date +
# shelf_life_after_open_days in two steps (date → days) with a quick
# "Today" path. Also supports clearing the opened state ("opened_clear_<id>").

@router.callback_query(F.data.startswith("opened_") & ~F.data.startswith("opened_today") & ~F.data.startswith("opened_manual") & ~F.data.startswith("opened_clear_"))
async def start_mark_opened(callback: CallbackQuery, state: FSMContext) -> None:
    """Open the mark-as-opened mini-wizard for a medicine."""
    try:
        medicine_id = int(callback.data.split("_", 1)[1])
    except (ValueError, IndexError):
        await callback.answer("❌ Неверный запрос", show_alert=True)
        return

    medicine = await MedicineRepository.get_by_id(medicine_id)
    if not medicine:
        await callback.answer("❌ Лекарство не найдено", show_alert=True)
        return

    await state.update_data(medicine_id=medicine_id)
    await state.set_state(EditMedicine.mark_opened)
    # sub-flag tells the message handler which input is expected.
    await state.update_data(awaiting="date", opened_date=None)

    current_opened = ""
    if medicine.opened_date:
        current_opened = (
            f"\n\n📦 Сейчас: 🔓 Вскрыто {format_date(medicine.opened_date)}"
            + (f" (⏳ {medicine.shelf_life_after_open_days} дн.)" if medicine.shelf_life_after_open_days else "")
            + "\nМожно обновить или «🗑 Снять отметку»."
        )

    await callback.message.edit_text(
        "🔓 <b>Отметить вскрытым</b>\n\n"
        "Выбери дату вскрытия:"
        + current_opened,
        reply_markup=mark_opened_keyboard(medicine_id, already_opened=bool(medicine.opened_date)),
    )
    await callback.answer()


@router.callback_query(EditMedicine.mark_opened, F.data == "opened_today")
async def mark_opened_today(callback: CallbackQuery, state: FSMContext) -> None:
    """User picked 'Today' as opened_date — go straight to days prompt."""
    await state.update_data(opened_date=date.today(), awaiting="days")
    await callback.message.edit_text(
        f"📅 Дата вскрытия: <b>{format_date(date.today())}</b>\n\n"
        "Сколько дней хранить после вскрытия?\n"
        "Например: <i>30</i> (для капель)\n"
        "Если не знаешь — напиши <b>0</b> (тогда поле срока не сохранится).",
        reply_markup=None,
    )
    await state.set_state(EditMedicine.mark_opened_days)
    await callback.answer()


@router.callback_query(EditMedicine.mark_opened, F.data == "opened_manual")
async def mark_opened_manual(callback: CallbackQuery, state: FSMContext) -> None:
    """User wants to type the opened date manually."""
    await state.update_data(awaiting="date")
    await callback.message.edit_text(
        "Введи <b>дату вскрытия</b> (ДД.ММ.ГГГГ).\n"
        "Например: <i>15.01.2026</i>",
        reply_markup=None,
    )
    await callback.answer()


@router.message(EditMedicine.mark_opened, F.text)
async def mark_opened_date_input(message: Message, state: FSMContext) -> None:
    """Text input inside `mark_opened` state — expects the opened date."""
    data = await state.get_data()
    if data.get("awaiting") != "date":
        # Shouldn't happen — but be defensive: ignore stray input.
        await message.answer("Сначала выбери дату: «📅 Сегодня» или «✏️ Ввести дату».")
        return

    parsed = parse_date(message.text)
    if parsed is None:
        await message.answer("❌ Формат ДД.ММ.ГГГГ:")
        return

    await state.update_data(opened_date=parsed, awaiting="days")
    await message.answer(
        f"📅 Дата вскрытия: <b>{format_date(parsed)}</b>\n\n"
        "Сколько дней хранить после вскрытия?\n"
        "Например: <i>30</i> (для капель)\n"
        "Если не знаешь — напиши <b>0</b>.",
        reply_markup=remove_keyboard,
    )
    await state.set_state(EditMedicine.mark_opened_days)


@router.message(EditMedicine.mark_opened_days, F.text)
async def mark_opened_days_input(message: Message, state: FSMContext) -> None:
    """Text input — number of days to store after opening."""
    data = await state.get_data()
    medicine_id = data.get("medicine_id")
    opened_date = data.get("opened_date")
    if not medicine_id or not opened_date:
        await message.answer("❌ Данные потерялись. Начни заново с карточки лекарства.",
                              reply_markup=main_menu_keyboard())
        await state.clear()
        return

    text = message.text.strip().lower()
    days: int | None
    if text in ("0", "-", "пропустить", "skip", ""):
        days = None
    else:
        try:
            days = max(int(text), 1)
        except ValueError:
            await message.answer("❌ Введи число дней (или 0, чтобы не сохранять):")
            return

    await MedicineRepository.update(
        medicine_id,
        opened_date=opened_date,
        shelf_life_after_open_days=days,
    )
    medicine = await MedicineRepository.get_by_id(medicine_id)
    await message.answer(
        f"✅ <b>Сохранено!</b>\n\n{medicine_card(medicine) if medicine else '✅'}",
        reply_markup=medicine_card_keyboard(medicine_id) if medicine else main_menu_keyboard(),
    )
    await state.clear()


@router.callback_query(F.data.startswith("opened_clear_"))
async def mark_opened_clear(callback: CallbackQuery, state: FSMContext) -> None:
    """Clear the opened state on a medicine (set both fields to None)."""
    try:
        medicine_id = int(callback.data.split("_", 2)[2])
    except (ValueError, IndexError):
        await callback.answer("❌ Неверный запрос", show_alert=True)
        return

    await MedicineRepository.update(
        medicine_id,
        opened_date=None,
        shelf_life_after_open_days=None,
    )
    medicine = await MedicineRepository.get_by_id(medicine_id)
    await state.clear()
    if medicine:
        await callback.message.edit_text(
            f"✅ <b>Отметка вскрытия снята.</b>\n\n{medicine_card(medicine)}",
            reply_markup=medicine_card_keyboard(medicine_id),
        )
    else:
        await callback.message.edit_text(
            "❌ Лекарство не найдено.",
            reply_markup=main_menu_keyboard(),
        )
    await callback.answer()


# --- DELETE FLOW ---
# IMPORTANT: process_delete MUST come BEFORE confirm_delete
# because F.data.startswith("delete_") matches both "delete_123" and "delete_confirm_yes".
# The FSM-state-filtered handler (process_delete) is checked first.

@router.callback_query(EditMedicine.confirm_delete, F.data.startswith("delete_confirm_"))
async def process_delete(callback: CallbackQuery, state: FSMContext) -> None:
    """Process delete confirmation (yes/no)."""
    data = await state.get_data()
    medicine_id = data["medicine_id"]

    if callback.data == "delete_confirm_yes":
        await MedicineRepository.archive(medicine_id)
        await callback.message.edit_text(
            "✅ Лекарство удалено (перемещено в архив).",
            reply_markup=None,
        )
        await callback.message.answer(
            "🏠 Главное меню:",
            reply_markup=main_menu_keyboard(),
        )
    else:
        medicine = await MedicineRepository.get_by_id(medicine_id)
        if medicine:
            await callback.message.edit_text(
                f"↩️ Удаление отменено.\n\n{medicine_card(medicine)}",
                reply_markup=medicine_card_keyboard(medicine_id),
            )
        else:
            await callback.message.edit_text(
                "↩️ Удаление отменено.",
                reply_markup=main_menu_keyboard(),
            )

    await state.clear()
    await callback.answer()


@router.callback_query(F.data.startswith("delete_"))
async def confirm_delete(callback: CallbackQuery, state: FSMContext) -> None:
    """Ask confirmation before deleting."""
    parts = callback.data.split("_")
    if len(parts) < 2:
        await callback.answer()
        return
    try:
        medicine_id = int(parts[1])
    except ValueError:
        await callback.answer()
        return

    medicine = await MedicineRepository.get_by_id(medicine_id)
    if not medicine:
        await callback.answer("❌ Лекарство не найдено", show_alert=True)
        return

    await state.update_data(medicine_id=medicine_id)
    await callback.message.edit_text(
        f"🗑 <b>Удалить лекарство?</b>\n\n"
        f"💊 {medicine.name}\n"
        f"📅 Срок годности: {medicine.expiration_date}\n\n"
        f"Лекарство будет перемещено в архив.",
        reply_markup=yes_no_keyboard("delete_confirm"),
    )
    await state.set_state(EditMedicine.confirm_delete)
    await callback.answer()
