from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from config import PRICE_PER_REQUEST


def main_menu_kb(is_admin: bool = False) -> InlineKeyboardMarkup:
    buttons = [
        [InlineKeyboardButton(text="🕵️ Детектор лжи по видео", callback_data="mode:lie_detector")],
        [InlineKeyboardButton(text="👄 Чтение речи по губам", callback_data="mode:lip_reading")],
        [InlineKeyboardButton(text="✍️ Угадать, что пишет человек", callback_data="mode:handwriting")],
        [
            InlineKeyboardButton(text=f"⭐️ Купить запрос ({PRICE_PER_REQUEST} ⭐️)", callback_data="buy_menu"),
            InlineKeyboardButton(text="👥 Рефералы", callback_data="referral")
        ],
    ]
    if is_admin:
        buttons.append([InlineKeyboardButton(text="⚙️ Админ-панель", callback_data="admin_panel")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def buy_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"1 запрос — {PRICE_PER_REQUEST} ⭐️", callback_data="pay:1")],
        [InlineKeyboardButton(text=f"3 запроса — {PRICE_PER_REQUEST * 3 - 10} ⭐️ (выгода 10 ⭐️)", callback_data="pay:3")],
        [InlineKeyboardButton(text="🔙 В главное меню", callback_data="back_main")]
    ])


def cancel_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="❌ Отмена / В меню", callback_data="back_main")]
    ])


def admin_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📊 Статистика и доход", callback_data="admin_stats")],
        [InlineKeyboardButton(text="🎁 Выдать запросы юзеру", callback_data="admin_give")],
        [InlineKeyboardButton(text="📢 Рассылка всем", callback_data="admin_broadcast")],
        [InlineKeyboardButton(text="🔙 Выйти из админки", callback_data="back_main")]
    ])
