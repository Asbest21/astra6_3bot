from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from config import MODES

def main_menu_kb(is_admin: bool = False) -> InlineKeyboardMarkup:
    buttons = [
        [InlineKeyboardButton(
            text=f"{MODES['lie_detector']['emoji']} Детектор лжи ({MODES['lie_detector']['price']} ⭐️)",
            callback_data="mode:lie_detector"
        )],
        [InlineKeyboardButton(
            text=f"{MODES['lip_reading']['emoji']} Чтение по губам ({MODES['lip_reading']['price']} ⭐️)",
            callback_data="mode:lip_reading"
        )],
        [InlineKeyboardButton(
            text=f"{MODES['handwriting']['emoji']} Угадать, что пишет ({MODES['handwriting']['price']} ⭐️)",
            callback_data="mode:handwriting"
        )],
        [
            InlineKeyboardButton(text="⭐️ Пополнить баланс", callback_data="buy_menu"),
            InlineKeyboardButton(text="👥 Рефералы", callback_data="referral")
        ],
    ]
    if is_admin:
        buttons.append([InlineKeyboardButton(text="⚙️ Админ-панель", callback_data="admin_panel")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def buy_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Пополнить на 30 ⭐️", callback_data="pay:30")],
        [InlineKeyboardButton(text="Пополнить на 75 ⭐️", callback_data="pay:75")],
        [InlineKeyboardButton(text="Пополнить на 150 ⭐️", callback_data="pay:150")],
        [InlineKeyboardButton(text="🔙 В главное меню", callback_data="back_main")]
    ])

def cancel_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="❌ Отмена / В меню", callback_data="back_main")]
    ])

def admin_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📊 Статистика и доход", callback_data="admin_stats")],
        [InlineKeyboardButton(text="🎁 Выдать Stars юзеру", callback_data="admin_give")],
        [InlineKeyboardButton(text="📢 Рассылка всем", callback_data="admin_broadcast")],
        [InlineKeyboardButton(text="🔙 Выйти из админки", callback_data="back_main")]
    ])
