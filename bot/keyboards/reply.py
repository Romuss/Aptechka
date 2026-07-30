"""
Reply keyboards (for situations where inline is not appropriate).

The previous "❌ Отмена" persistent reply keyboard was removed — it appeared
under every input step and made the UI noisy. Input steps now call
``remove_keyboard`` (the marker that clears the reply keyboard area
entirely in Telegram), and cancelling is done via ``/cancel`` or an inline
button shown in the message itself.
"""

from __future__ import annotations

from aiogram.types import ReplyKeyboardRemove

# Marker that removes any reply keyboard from the chat. Handlers pass this
# as ``reply_markup=remove_keyboard`` whenever they want a clean text-input
# surface (instead of a persistent Cancel button).
remove_keyboard = ReplyKeyboardRemove()
