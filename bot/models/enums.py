"""
Category enum for medicines.
"""

from __future__ import annotations

import enum


class Category(str, enum.Enum):
    """Medicine categories."""

    EAR = "ухо"
    THROAT = "горло"
    NOSE = "нос"
    STOMACH = "живот"
    TEMPERATURE = "температура"
    ALLERGY = "аллергия"
    PAIN = "боль"
    HEART = "сердце"
    SKIN = "кожа"
    FIRST_AID = "первая помощь"
    OTHER = "прочее"

    @property
    def emoji(self) -> str:
        """Return emoji for category."""
        mapping = {
            self.EAR: "👂",
            self.THROAT: "👄",
            self.NOSE: "👃",
            self.STOMACH: "🫃",
            self.TEMPERATURE: "🌡️",
            self.ALLERGY: "🤧",
            self.PAIN: "💊",
            self.HEART: "❤️",
            self.SKIN: "🧴",
            self.FIRST_AID: "🩹",
            self.OTHER: "📦",
        }
        return mapping.get(self, "📦")

    @classmethod
    def choices(cls) -> list[tuple[str, str]]:
        """Return list of (value, display_name) tuples."""
        return [(c.value, c.value) for c in cls]

    @classmethod
    def display_list(cls) -> list[tuple[str, str, str]]:
        """Return list of (value, emoji, display_name) tuples for keyboards."""
        return [(c.value, c.emoji, c.value) for c in cls]

    @staticmethod
    def detect_from_query(query: str) -> Category | None:
        """Detect category from semantic keywords in a search query.

        Allows semantic search: 'голова' → PAIN, 'живот' → STOMACH, etc.
        """
        query_lower = query.lower().strip()
        keyword_map: dict[str, Category] = {
            # Голова / боль
            "голов": Category.PAIN,
            "мигрен": Category.PAIN,
            "обезбол": Category.PAIN,
            "боль": Category.PAIN,
            "болит": Category.PAIN,
            "спазм": Category.PAIN,
            # Живот / ЖКТ
            "живот": Category.STOMACH,
            "желудк": Category.STOMACH,
            "кишечн": Category.STOMACH,
            "жкт": Category.STOMACH,
            "тошно": Category.STOMACH,
            "изжог": Category.STOMACH,
            "пищевар": Category.STOMACH,
            # Горло
            "горл": Category.THROAT,
            "кашл": Category.THROAT,
            "кашель": Category.THROAT,
            "ангин": Category.THROAT,
            # Нос
            "нос": Category.NOSE,
            "насморк": Category.NOSE,
            "сопл": Category.NOSE,
            "дыхан": Category.NOSE,
            # Уши
            "ух": Category.EAR,
            "отит": Category.EAR,
            # Температура
            "температур": Category.TEMPERATURE,
            "жар": Category.TEMPERATURE,
            "лихорад": Category.TEMPERATURE,
            # Аллергия
            "аллерг": Category.ALLERGY,
            "антигистамин": Category.ALLERGY,
            # Сердце
            "сердц": Category.HEART,
            "давлен": Category.HEART,
            "тахикард": Category.HEART,
            "пульс": Category.HEART,
            # Кожа
            "кож": Category.SKIN,
            "сып": Category.SKIN,
            "ран": Category.SKIN,
            "ожог": Category.SKIN,
            # Первая помощь
            "повязк": Category.FIRST_AID,
            "бинт": Category.FIRST_AID,
            "антисепт": Category.FIRST_AID,
            "перевяз": Category.FIRST_AID,
            "пластыр": Category.FIRST_AID,
        }
        for keyword, cat in keyword_map.items():
            if keyword in query_lower:
                return cat
        return None