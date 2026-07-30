"""
Shared view helpers for listing medicines.

Extracted from handlers/callback.py and handlers/list_view.py to remove the
duplicate empty-list + paginated-render logic that existed in both modules.
"""

from __future__ import annotations

from typing import Sequence

from aiogram.types import (
    CallbackQuery,
    InlineKeyboardMarkup,
    Message,
)

from bot.keyboards.inline import (
    category_list_keyboard,
    main_menu_keyboard,
    medicine_list_keyboard,
)
from bot.models.enums import Category
from bot.models.medicine import Medicine
from bot.repositories.medicine import MedicineRepository
from bot.utils.texts import medicine_list_item

PAGE_SIZE = 10


async def render_all_medicines_list(
    target: Message,
    edit: bool = False,
) -> None:
    """Render the full medicines list as text + paginated inline keyboard.

    If ``edit`` is True (called from a callback query), edits the message;
    otherwise answers a new message (called from a /command).
    """
    total = await MedicineRepository.count()
    medicines = await MedicineRepository.get_all(offset=0, limit=PAGE_SIZE)

    if total == 0:
        text = (
            "📋 В аптечке пока пусто. Нажми «➕ Добавить» чтобы добавить лекарство."
        )
        markup = main_menu_keyboard()
    else:
        # Compact text preview (first 50 items) + buttons for navigation.
        all_meds_text = await MedicineRepository.get_all(limit=50)
        lines = [f"📋 <b>Все лекарства ({total})</b>\n"]
        lines.extend(medicine_list_item(m) for m in all_meds_text[:50])
        if total > 50:
            lines.append(f"\n... и ещё {total - 50} лекарств")
        text = "\n".join(lines)
        markup = medicine_list_keyboard(
            medicines, page=0, page_size=PAGE_SIZE, total=total
        )

    if edit:
        await target.edit_text(text, reply_markup=markup)
    else:
        await target.answer(text, reply_markup=markup)


async def render_categories(
    target: Message,
    edit: bool = False,
) -> None:
    """Render the categories list with counts (single GROUP BY query)."""
    categories_with_counts = await MedicineRepository.get_category_counts()

    if not categories_with_counts:
        text = (
            "📂 В аптечке пока нет лекарств. Нажми /add чтобы добавить."
        )
        markup = main_menu_keyboard()
    else:
        text = "📂 <b>Категории:</b>"
        markup = category_list_keyboard(categories_with_counts)

    if edit:
        await target.edit_text(text, reply_markup=markup)
    else:
        await target.answer(text, reply_markup=markup)


async def render_child_medicines(
    target: Message,
    edit: bool = False,
) -> None:
    """Render children's medicines list."""
    medicines = await MedicineRepository.get_child_medicines()

    if not medicines:
        text = "👶 Детских лекарств пока нет."
        markup = main_menu_keyboard()
    else:
        total = len(medicines)
        lines = [f"👶 <b>Детские лекарства ({total})</b>\n"]
        lines.extend(medicine_list_item(m) for m in medicines[:PAGE_SIZE])
        if total > PAGE_SIZE:
            lines.append(f"\n... и ещё {total - PAGE_SIZE} лекарств")
        text = "\n".join(lines)
        # Pass only the first page to the keyboard, and report a 1-page
        # total so no stray ➡️ fires (paging across children isn't wired —
        # ``page_N`` callback hits ``get_all``, not ``get_child_medicines``).
        markup = medicine_list_keyboard(
            medicines[:PAGE_SIZE], page=0, page_size=PAGE_SIZE, total=PAGE_SIZE
        )

    if edit:
        await target.edit_text(text, reply_markup=markup)
    else:
        await target.answer(text, reply_markup=markup)
