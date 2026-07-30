"""
Russian text templates for bot messages.
"""

from __future__ import annotations

from bot.models.enums import Category
from bot.models.medicine import Medicine
from bot.utils.dates import format_date, format_datetime


def medicine_card(med: Medicine) -> str:
    """Return a formatted medicine card."""
    child_label = "👶 Детское" if med.is_child else "🧑 Взрослое"
    category_text = f"{med.category.emoji} {med.category.value.capitalize()}"
    drop_suffix = f" {med.drop_type.emoji} {med.drop_type.value.capitalize()}" if med.drop_type else ""
    form_text = f"{med.form.emoji} {med.form.value}{drop_suffix}" if med.form else "—"

    lines = [
        f"💊 <b>{med.name}</b>",
        f"━━━━━━━━━━━━━━━",
        f"📂 {category_text}",
        f"📦 Форма: {form_text}",
        f"👤 {child_label}",
    ]

    if med.purpose:
        lines.append(f"📝 Назначение: {med.purpose}")

    lines.append(f"📅 Срок годности: {format_date(med.expiration_date)}")

    if med.expiration_warning:
        lines.append(f"⚠️ {med.expiration_warning}")

    if med.opened_date:
        lines.append(f"🔓 Вскрыто: {format_date(med.opened_date)}")
        if med.shelf_life_after_open_days:
            exp_open = med.opened_expiration_date
            if exp_open:
                lines.append(
                    f"⏳ Срок после вскрытия: {format_date(exp_open)} "
                    f"({med.shelf_life_after_open_days} дней)"
                )
            if med.opened_expiration_warning:
                lines.append(f"⚠️ {med.opened_expiration_warning}")

    if med.quantity is not None:
        lines.append(f"📦 Количество: {med.quantity}")

    if med.notes:
        lines.append(f"📋 Заметки: {med.notes}")

    lines.append(f"━━━━━━━━━━━━━━━")
    lines.append(f"🆔 ID: {med.id}")
    lines.append(f"➕ Добавлено: {format_datetime(med.created_at)}")

    return "\n".join(lines)


def medicine_list_item(med: Medicine) -> str:
    """Return a single-line medicine list item."""
    icons = []
    if med.is_child:
        icons.append("👶")
    icons.append(med.category.emoji)

    warning = ""
    if med.expiration_warning:
        warning = " ❌"
    elif med.opened_expiration_warning:
        warning = " 🔓"

    return (
        f"{' '.join(icons)} <b>{med.name}</b> — "
        f"до {format_date(med.expiration_date)}{warning}"
    )


async def format_expiring_message(days_before: int) -> str:
    """Generate expiring/expired medicines report message.

    Used by both callback and list_view handlers to avoid code duplication.
    """
    from bot.repositories.medicine import MedicineRepository

    expiring = await MedicineRepository.get_expiring(days=days_before)
    expired = await MedicineRepository.get_expired()
    expired_open = await MedicineRepository.get_expired_after_open()

    lines = ["<b>⚠️ Лекарства с истекающим сроком:</b>\n"]

    if expired:
        lines.append("❌ <b>Просрочены:</b>")
        for m in expired:
            lines.append(f"• {medicine_list_item(m)}")
        lines.append("")

    if expiring:
        lines.append(
            f"⏳ <b>Истекают в ближайшие {days_before} дней:</b>"
        )
        for m in expiring:
            lines.append(f"• {medicine_list_item(m)}")
        lines.append("")

    if expired_open:
        lines.append("🔓 <b>Просрочены после вскрытия:</b>")
        for m in expired_open:
            lines.append(f"• {medicine_list_item(m)}")
        lines.append("")

    if not expired and not expiring and not expired_open:
        lines.append("✅ Всё в порядке! Просроченных лекарств нет.")

    return "\n".join(lines)


def category_list_item(cat: Category, count: int) -> str:
    """Return a formatted category item with count."""
    return f"{cat.emoji} <b>{cat.value.capitalize()}</b> — {count} шт."


# Keyboard button labels
BTN_ALL_MEDICINES = "📋 Все лекарства"
BTN_SEARCH = "🔍 Поиск"
BTN_ADD = "➕ Добавить"
BTN_BY_CATEGORY = "📂 По категориям"
BTN_EXPIRING_SOON = "⚠️ Истекает скоро"
BTN_CHILD = "👶 Детские"
BTN_SUMMARY = "📊 Сводка"
BTN_BACK = "🔙 Назад"
BTN_CANCEL = "❌ Отмена"
BTN_YES = "✅ Да"
BTN_NO = "❌ Нет"
BTN_SKIP = "⏭ Пропустить"
BTN_EDIT = "✏️ Редактировать"
BTN_DELETE = "🗑 Удалить"
BTN_ARCHIVE = "📦 В архив"
BTN_RESTORE = "🔄 Восстановить"
BTN_MAIN_MENU = "🏠 Главное меню"
BTN_SETTINGS = "⚙️ Настройки"
BTN_MARK_OPENED = "🔓 Отметить вскрытым"
BTN_OPENED_TODAY = "📅 Сегодня"
BTN_OPENED_MANUAL = "✏️ Ввести дату"
BTN_OPENED_CLEAR = "🗑 Снять отметку"

HELP_TEXT = (
    "🤖 <b>Аптечка Бот</b>\n\n"
    "Бот для учёта домашних лекарств.\n\n"
    "<b>Команды:</b>\n"
    "/start — Главное меню\n"
    "/add — Добавить лекарство\n"
    "/list — Все лекарства\n"
    "/search — Поиск по названию\n"
    "/categories — По категориям\n"
    "/child — Детские лекарства\n"
    "/expiring — Истекает скоро\n"
    "/summary — Сводка\n"
    "/help — Помощь\n\n"
    "<b>Возможности:</b>\n"
    "• Добавление с пошаговым мастером\n"
    "• Категории: ухо, горло, нос, живот, температура, аллергия, боль, сердце, кожа, первая помощь\n"
    "• Формы: таблетки, сироп, суспензия, жидкость, капли, крем, спрей\n"
    "• Детские и взрослые отдельно\n"
    "• Срок годности и срок после вскрытия\n"
    "• Ежедневная сводка и уведомления об истечении сроков\n"
    "• ⚙️ Настройки: архив и восстановление удалённых лекарств"
)