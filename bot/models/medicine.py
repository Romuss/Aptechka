"""
Medicine ORM model.
"""

from __future__ import annotations

import enum
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, Enum as SAEnum, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from bot.models.base import Base
from bot.models.enums import Category


class DropType(str, enum.Enum):
    """Sub-types for eye/ear/nose drops."""
    EYE = "глазные"
    EAR = "ушные"
    NOSE = "в нос"

    @property
    def emoji(self) -> str:
        mapping = {
            self.EYE: "👁️",
            self.EAR: "👂",
            self.NOSE: "👃",
        }
        return mapping.get(self, "💧")


class MedicineForm(str, enum.Enum):
    """Medicine form — simplified."""

    TABLETS = "таблетки"
    SYRUP = "сироп"
    SUSPENSION = "суспензия"
    LIQUID = "жидкость"
    DROPS = "капли"
    CREAM = "крем"
    SPRAY = "спрей"

    @property
    def emoji(self) -> str:
        mapping = {
            self.TABLETS: "💊",
            self.SYRUP: "🍯",
            self.SUSPENSION: "🧪",
            self.LIQUID: "💧",
            self.DROPS: "💧",
            self.CREAM: "🧴",
            self.SPRAY: "💨",
        }
        return mapping.get(self, "📦")


class Medicine(Base):
    """Medicine model representing a single medication."""

    __tablename__ = "medicines"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    category: Mapped[Category] = mapped_column(
        SAEnum(Category, name="category_enum", create_constraint=False),
        nullable=False,
    )
    form: Mapped[MedicineForm] = mapped_column(
        SAEnum(MedicineForm, name="medicine_form_enum", create_constraint=False),
        nullable=False,
        default=MedicineForm.TABLETS,
    )
    drop_type: Mapped[DropType | None] = mapped_column(
        SAEnum(DropType, name="drop_type_enum", create_constraint=False),
        nullable=True,
    )
    is_child: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    purpose: Mapped[str | None] = mapped_column(Text, nullable=True)
    expiration_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    opened_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    shelf_life_after_open_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    quantity: Mapped[int | None] = mapped_column(Integer, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    photo_file_id: Mapped[str | None] = mapped_column(String(512), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    def __repr__(self) -> str:
        return f"<Medicine(id={self.id}, name='{self.name}', category='{self.category.value}')>"

    @property
    def expiration_warning(self) -> str | None:
        """Return warning message if medicine is expired or expiring soon."""
        if self.expiration_date < date.today():
            days_ago = (date.today() - self.expiration_date).days
            return f"❌ Просрочено на {days_ago} дней!"
        return None

    @property
    def opened_expiration_date(self) -> date | None:
        """Return the effective expiration date after opening."""
        if self.opened_date and self.shelf_life_after_open_days:
            from datetime import timedelta

            return self.opened_date + timedelta(days=self.shelf_life_after_open_days)
        return None

    @property
    def opened_expiration_warning(self) -> str | None:
        """Return warning if medicine expired after opening."""
        exp_date = self.opened_expiration_date
        if exp_date and exp_date < date.today():
            days_ago = (date.today() - exp_date).days
            return f"🔓 Просрочено после вскрытия на {days_ago} дней!"
        return None