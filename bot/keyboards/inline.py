"""
Inline keyboards for bot interaction.
"""

from __future__ import annotations

from datetime import date
from typing import Sequence

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from bot.models.enums import Category
from bot.models.medicine import Medicine, MedicineForm
from bot.utils.texts import (
    BTN_ALL_MEDICINES,
    BTN_SEARCH,
    BTN_ADD,
    BTN_BY_CATEGORY,
    BTN_EXPIRING_SOON,
    BTN_CHILD,
    BTN_SUMMARY,
    BTN_BACK,
    BTN_CANCEL,
    BTN_YES,
    BTN_NO,
    BTN_SKIP,
    BTN_EDIT,
    BTN_DELETE,
    BTN_MAIN_MENU,
    BTN_SETTINGS,
    BTN_MARK_OPENED,
    BTN_OPENED_TODAY,
    BTN_OPENED_MANUAL,
    BTN_OPENED_CLEAR,
)


def main_menu_keyboard() -> InlineKeyboardMarkup:
    """Main menu with all actions.

    Note: "Clear all" was moved off the main menu into the ⚙️ Settings
    submenu for safety (see settings_menu_keyboard).
    """
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text=BTN_ALL_MEDICINES, callback_data="list_all"),
        InlineKeyboardButton(text=BTN_SEARCH, callback_data="search"),
    )
    builder.row(
        InlineKeyboardButton(text=BTN_ADD, callback_data="add"),
        InlineKeyboardButton(text=BTN_BY_CATEGORY, callback_data="categories"),
    )
    builder.row(
        InlineKeyboardButton(text=BTN_EXPIRING_SOON, callback_data="expiring"),
        InlineKeyboardButton(text=BTN_CHILD, callback_data="child"),
    )
    builder.row(
        InlineKeyboardButton(text=BTN_SUMMARY, callback_data="summary"),
        InlineKeyboardButton(text=BTN_SETTINGS, callback_data="settings"),
    )
    return builder.as_markup()


def settings_menu_keyboard() -> InlineKeyboardMarkup:
    """Settings & archive sub-menu (behind the main menu for safety)."""
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="📦 Архив (восстановить)", callback_data="archived"),
    )
    builder.row(
        InlineKeyboardButton(text="🗑 Очистить всю аптечку", callback_data="clear_all"),
    )
    builder.row(
        InlineKeyboardButton(text=BTN_MAIN_MENU, callback_data="main_menu"),
    )
    return builder.as_markup()


def archived_list_keyboard(
    medicines: Sequence[Medicine],
) -> InlineKeyboardMarkup:
    """Keyboard listing archived medicines with restore buttons."""
    builder = InlineKeyboardBuilder()
    for med in medicines:
        emoji = med.category.emoji
        prefix = "👶 " if med.is_child else ""
        text = f"{prefix}{emoji} {med.name[:30]}"
        builder.row(
            InlineKeyboardButton(
                text=f"🔄 {text}",
                callback_data=f"restore_{med.id}",
            )
        )
    builder.row(
        InlineKeyboardButton(text=BTN_BACK, callback_data="settings"),
    )
    return builder.as_markup()


def category_selection_keyboard() -> InlineKeyboardMarkup:
    """Keyboard for selecting a medicine category."""
    builder = InlineKeyboardBuilder()
    for value, emoji, name in Category.display_list():
        builder.row(
            InlineKeyboardButton(
                text=f"{emoji} {name.capitalize()}",
                callback_data=f"cat_{value}",
            )
        )
    builder.row(
        InlineKeyboardButton(text=BTN_BACK, callback_data="main_menu"),
    )
    return builder.as_markup()


def form_selection_keyboard() -> InlineKeyboardMarkup:
    """Keyboard for selecting medicine form.

    Iterates the ``MedicineForm`` enum directly so newly added forms
    (e.g. CREAM, SPRAY) appear automatically — no need to update this
    function when a form is added.
    """
    builder = InlineKeyboardBuilder()
    for form in MedicineForm:
        builder.row(
            InlineKeyboardButton(
                text=f"{form.emoji} {form.value}",
                callback_data=f"form_{form.value}",
            )
        )
    builder.row(InlineKeyboardButton(text=BTN_BACK, callback_data="main_menu"))
    return builder.as_markup()


def drop_type_keyboard() -> InlineKeyboardMarkup:
    """Keyboard for selecting drop sub-type."""
    from bot.models.medicine import DropType

    builder = InlineKeyboardBuilder()
    for dt in DropType:
        builder.row(
            InlineKeyboardButton(
                text=f"{dt.emoji} {dt.value.capitalize()}",
                callback_data=f"drop_{dt.value}",
            )
        )
    builder.row(InlineKeyboardButton(text=BTN_BACK, callback_data="main_menu"))
    return builder.as_markup()


def opened_date_keyboard() -> InlineKeyboardMarkup:
    """Keyboard for choosing opened date: Today or manual input."""
    builder = InlineKeyboardBuilder()
    today_str = date.today().strftime("%d.%m.%Y")
    builder.row(
        InlineKeyboardButton(
            text=f"📅 Сегодня ({today_str})",
            callback_data="opened_today",
        ),
    )
    builder.row(
        InlineKeyboardButton(
            text="✏️ Введи дату вручную",
            callback_data="opened_manual",
        ),
    )
    builder.row(
        InlineKeyboardButton(text=BTN_CANCEL, callback_data="cancel"),
    )
    return builder.as_markup()


def medicine_card_keyboard(medicine_id: int) -> InlineKeyboardMarkup:
    """Keyboard actions for a specific medicine card.

    Adds the «🔓 Отметить вскрытым» quick action so the user can set the
    opening date + post-open shelf-life in one mini-wizard instead of two
    separate Edit-field steps.
    """
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(
            text=BTN_EDIT, callback_data=f"edit_{medicine_id}"
        ),
        InlineKeyboardButton(
            text=BTN_MARK_OPENED, callback_data=f"opened_{medicine_id}"
        ),
    )
    builder.row(
        InlineKeyboardButton(
            text=BTN_DELETE, callback_data=f"delete_{medicine_id}"
        ),
    )
    builder.row(
        InlineKeyboardButton(text=BTN_BACK, callback_data="main_menu"),
    )
    return builder.as_markup()


def mark_opened_keyboard(medicine_id: int, already_opened: bool) -> InlineKeyboardMarkup:
    """Keyboard for the 'mark as opened' mini-wizard.

    Always offers: «📅 Сегодня» / «✏️ Ввести дату» (date pick).
    If ``already_opened`` (the medicine has an ``opened_date``), also
    offers «🗑 Снять отметку» so the user can clear mistaken 'opened' state.
    Back goes to the medicine card (``view_<id>``).
    """
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(
            text=BTN_OPENED_TODAY, callback_data="opened_today"
        ),
    )
    builder.row(
        InlineKeyboardButton(
            text=BTN_OPENED_MANUAL, callback_data="opened_manual"
        ),
    )
    if already_opened:
        builder.row(
            InlineKeyboardButton(
                text=BTN_OPENED_CLEAR,
                callback_data=f"opened_clear_{medicine_id}",
            ),
        )
    builder.row(
        InlineKeyboardButton(
            text=BTN_BACK, callback_data=f"view_{medicine_id}"
        ),
    )
    return builder.as_markup()


def edit_field_keyboard(medicine_id: int) -> InlineKeyboardMarkup:
    """Keyboard for selecting which field to edit."""
    fields = [
        ("📝 Название", "name"),
        ("📂 Категория", "category"),
        ("👶 Детское/Взрослое", "is_child"),
        ("📅 Срок годности", "expiration_date"),
        ("🔓 Дата вскрытия", "opened_date"),
        ("⏳ Срок после вскрытия", "shelf_life_after_open_days"),
        ("📝 Назначение", "purpose"),
        ("📦 Количество", "quantity"),
        ("📋 Заметки", "notes"),
    ]
    builder = InlineKeyboardBuilder()
    for label, field in fields:
        builder.row(
            InlineKeyboardButton(
                text=label,
                callback_data=f"edit_field_{medicine_id}_{field}",
            )
        )
    builder.row(
        InlineKeyboardButton(
            text=BTN_MAIN_MENU, callback_data="main_menu"
        ),
    )
    return builder.as_markup()


def yes_no_keyboard(callback_prefix: str = "confirm") -> InlineKeyboardMarkup:
    """Simple Yes/No keyboard."""
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text=BTN_YES, callback_data=f"{callback_prefix}_yes"),
        InlineKeyboardButton(text=BTN_NO, callback_data=f"{callback_prefix}_no"),
    )
    return builder.as_markup()


def confirm_cancel_keyboard() -> InlineKeyboardMarkup:
    """Confirm or Cancel action."""
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="✅ Подтвердить", callback_data="confirm_save"),
        InlineKeyboardButton(text=BTN_CANCEL, callback_data="cancel"),
    )
    return builder.as_markup()


def category_list_keyboard(
    categories_with_counts: list[tuple[Category, int]],
) -> InlineKeyboardMarkup:
    """Keyboard with categories and medicine counts."""
    builder = InlineKeyboardBuilder()
    for cat, count in categories_with_counts:
        builder.row(
            InlineKeyboardButton(
                text=f"{cat.emoji} {cat.value.capitalize()} ({count})",
                callback_data=f"viewcat_{cat.value}",
            )
        )
    builder.row(
        InlineKeyboardButton(text=BTN_BACK, callback_data="main_menu"),
    )
    return builder.as_markup()


def medicine_list_keyboard(
    medicines: Sequence[Medicine],
    page: int = 0,
    page_size: int = 10,
    total: int = 0,
) -> InlineKeyboardMarkup:
    """Keyboard with paginated medicine list.

    The caller must already pre-slice ``medicines`` to the current page
    (typically via ``MedicineRepository.get_all(offset=page*page_size,
    limit=page_size)``). The keyboard renders EXACTLY what was passed and
    builds navigation buttons from ``page`` / ``total``. (Previously this
    helper re-sliced its input, which made page 2+ render an empty list
    when the caller passed a pre-sliced DB query — see architecture note.)
    """
    builder = InlineKeyboardBuilder()

    for med in medicines:
        emoji = med.category.emoji
        prefix = "👶 " if med.is_child else ""
        text = f"{prefix}{emoji} {med.name[:30]}"
        # Two buttons per row: the medicine name (opens the card with
        # ✏️ edit / 🗑 delete) and a quick 🗑 button that jumps straight
        # to the existing delete-confirm flow in handlers/edit.py.
        builder.row(
            InlineKeyboardButton(
                text=text,
                callback_data=f"view_{med.id}",
            ),
            InlineKeyboardButton(
                text="🗑",
                callback_data=f"delete_{med.id}",
            ),
        )

    # Pagination row — compute current page start for the "next page" check.
    start = page * page_size
    nav_buttons = []
    if page > 0:
        nav_buttons.append(
            InlineKeyboardButton(
                text="⬅️", callback_data=f"page_{page - 1}"
            )
        )
    nav_buttons.append(
        InlineKeyboardButton(
            text=f"{page + 1}/{(total + page_size - 1) // page_size or 1}",
            callback_data="page_info",
        )
    )
    if start + page_size < total:
        nav_buttons.append(
            InlineKeyboardButton(
                text="➡️", callback_data=f"page_{page + 1}"
            )
        )
    if nav_buttons:
        builder.row(*nav_buttons)

    builder.row(
        InlineKeyboardButton(text=BTN_BACK, callback_data="main_menu"),
    )
    return builder.as_markup()
