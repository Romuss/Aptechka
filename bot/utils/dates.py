"""
Date parsing and formatting utilities.
"""

from __future__ import annotations

import re
from datetime import date, datetime


def parse_date(text: str) -> date | None:
    """
    Parse date from text in various formats.

    Supported formats:
    - DD.MM.YYYY (e.g., 25.12.2024)
    - DD.MM.YY   (e.g., 25.12.24)
    - DD/MM/YYYY (e.g., 25/12/2024)
    - YYYY-MM-DD (e.g., 2024-12-25)
    """
    patterns = [
        (r"(\d{2})[./](\d{2})[./](\d{4})", 1, 2, 3),  # DD.MM.YYYY or DD/MM/YYYY
        (r"(\d{2})[./](\d{2})[./](\d{2})$", 1, 2, 3),  # DD.MM.YY
        (r"(\d{4})[./-](\d{2})[./-](\d{2})", 3, 2, 1),  # YYYY-MM-DD (group1=year, group2=month, group3=day)
    ]

    text = text.strip()
    for pattern, day_idx, month_idx, year_idx in patterns:
        match = re.search(pattern, text)
        if match:
            day = int(match.group(day_idx))
            month = int(match.group(month_idx))
            year = int(match.group(year_idx))

            # Normalize 2-digit year
            if year < 100:
                year += 2000

            try:
                return date(year, month, day)
            except ValueError:
                continue

    return None


def format_date(d: date) -> str:
    """Format date as DD.MM.YYYY."""
    return d.strftime("%d.%m.%Y")


def format_datetime(dt: datetime) -> str:
    """Format datetime as DD.MM.YYYY HH:MM."""
    return dt.strftime("%d.%m.%Y %H:%M")