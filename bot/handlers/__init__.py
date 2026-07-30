from bot.handlers.start import router as start_router
from bot.handlers.add import router as add_router
from bot.handlers.list_view import router as list_router
from bot.handlers.edit import router as edit_router
from bot.handlers.callback import router as callback_router
from bot.handlers.settings import router as settings_router

__all__ = [
    "start_router",
    "add_router",
    "list_router",
    "edit_router",
    "callback_router",
    "settings_router",
]
