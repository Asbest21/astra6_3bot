from aiogram import Router, F, Bot
from aiogram.types import CallbackQuery, Message
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State

from config import ADMIN_IDS
from database import get_stats, update_balance, get_all_user_ids
from keyboards import admin_kb
import asyncio

router = Router()


class AdminStates(StatesGroup):
    waiting_give_data = State()
    waiting_broadcast_msg = State()


def is_admin_filter(user_id: int) -> bool:
    return user_id in ADMIN_IDS


@router.callback_query(F.data == "admin_panel")
async def open_admin(callback: CallbackQuery, state: FSMContext):
    if not is_admin_filter(callback.from_user.id):
        return
    await state.clear()
    await callback.message.edit_text("⚙️ **Панель администратора Astra 6.3**", reply_markup=admin_kb(), parse_mode="Markdown")
    await callback.answer()


@router.callback_query(F.data == "admin_stats")
async def show_admin_stats(callback: CallbackQuery):
    if not is_admin_filter(callback.from_user.id):
        return
    total_users, total_stars, total_requests = await get_stats()
    approx_rub = int(total_stars * 1.4)
    approx_expenses = int(total_requests * 21)
    net_profit = approx_rub - approx_expenses

    text = (
        "📊 **Статистика бота:**\n\n"
        f"👥 Всего пользователей: **{total_users}**\n"
        f"🎬 Проведено анализов: **{total_requests}**\n"
        f"⭐️ Заработано Stars: **{total_stars} ⭐️** (~{approx_rub} ₽)\n"
        f"💸 Расход на API (~21 ₽/запрос): **~{approx_expenses} ₽**\n"
        f"💰 **Чистая прибыль: ~{net_profit} ₽**"
    )
    await callback.message.edit_text(text, reply_markup=admin_kb(), parse_mode="Markdown")
    await callback.answer()


@router.callback_query(F.data == "admin_give")
async def ask_give_balance(callback: CallbackQuery, state: FSMContext):
    if not is_admin_filter(callback.from_user.id):
        return
    await state.set_state(AdminStates.waiting_give_data)
    await callback.message.edit_text(
        "🎁 Отправьте **Telegram ID пользователя** и **количество запросов** через пробел.\n"
        "Пример: `123456789 5`",
        parse_mode="Markdown"
    )
    await callback.answer()


@router.message(AdminStates.waiting_give_data)
async def process_give_balance(message: Message, state: FSMContext):
    if not is_admin_filter(message.from_user.id):
        return
    try:
        uid_str, amount_str = message.text.strip().split()
        uid, amount = int(uid_str), int(amount_str)
        await update_balance(uid, amount)
        await state.clear()
        await message.answer(f"✅ Пользователю `{uid}` начислено **{amount}** запросов.", reply_markup=admin_kb(), parse_mode="Markdown")
    except Exception:
        await message.answer("❌ Неверный формат. Введите: `ID КОЛИЧЕСТВО` (например: `123456789 3`)", parse_mode="Markdown")


@router.callback_query(F.data == "admin_broadcast")
async def ask_broadcast(callback: CallbackQuery, state: FSMContext):
    if not is_admin_filter(callback.from_user.id):
        return
    await state.set_state(AdminStates.waiting_broadcast_msg)
    await callback.message.edit_text("📢 Отправьте сообщение (текст, фото или видео) для рассылки всем пользователям:")
    await callback.answer()


@router.message(AdminStates.waiting_broadcast_msg)
async def execute_broadcast(message: Message, state: FSMContext, bot: Bot):
    for uid in users:
        try:
            await bot.copy_message(chat_id=uid, from_chat_id=message.chat.id, message_id=message.message_id)
            sent += 1
        except Exception:
            failed += 1
        await asyncio.sleep(0.05)
    if not is_admin_filter(message.from_user.id):
        return
    await state.clear()
    users = await get_all_user_ids()
    sent, failed = 0, 0
    status = await message.answer(f"⏳ Начинаю рассылку на {len(users)} пользователей...")


    await status.edit_text(f"✅ **Рассылка завершена!**\nДоставлено: `{sent}`\nОшибок/Блокировок: `{failed}`", reply_markup=admin_kb(), parse_mode="Markdown")
