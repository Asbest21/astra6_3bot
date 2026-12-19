import asyncio
from aiogram import Router, F, Bot
from aiogram.types import CallbackQuery, Message
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State

from config import ADMIN_IDS
from database import get_stats, update_balance, get_all_user_ids
from keyboards import admin_kb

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
    await callback.message.edit_text("⚙️ Панель администратора Astra 6.3", reply_markup=admin_kb())
    await callback.answer()

@router.callback_query(F.data == "admin_stats")
async def show_admin_stats(callback: CallbackQuery):
    if not is_admin_filter(callback.from_user.id):
        return
    total_users, total_stars, total_requests = await get_stats()
    approx_rub = int(total_stars * 1.4)

    text = (
        "📊 Статистика бота:\n\n"
        f"👥 Пользователей: {total_users}\n"
        f"🎬 Выполнено анализов: {total_requests}\n"
        f"⭐️ Пополнено Stars: {total_stars} ⭐️ (~{approx_rub} ₽)"
    )
    await callback.message.edit_text(text, reply_markup=admin_kb())
    await callback.answer()

@router.callback_query(F.data == "admin_give")
async def ask_give_balance(callback: CallbackQuery, state: FSMContext):
    if not is_admin_filter(callback.from_user.id):
        return
    await state.set_state(AdminStates.waiting_give_data)
    await callback.message.edit_text("🎁 Введите ID пользователя и количество Stars через пробел (пример: 123456789 50):")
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
        await message.answer(f"✅ Пользователю {uid} начислено {amount} ⭐️.", reply_markup=admin_kb())
    except Exception:
        await message.answer("❌ Неверный формат. Пример: 123456789 50")

@router.callback_query(F.data == "admin_broadcast")
async def ask_broadcast(callback: CallbackQuery, state: FSMContext):
    if not is_admin_filter(callback.from_user.id):
        return
    await state.set_state(AdminStates.waiting_broadcast_msg)
    await callback.message.edit_text("📢 Отправьте сообщение (текст, фото или видео) для рассылки всем:")
    await callback.answer()

@router.message(AdminStates.waiting_broadcast_msg)
async def execute_broadcast(message: Message, state: FSMContext, bot: Bot):
    if not is_admin_filter(message.from_user.id):
        return
    await state.clear()
    users = await get_all_user_ids()
    sent, failed = 0, 0
    status = await message.answer(f"⏳ Рассылка на {len(users)} пользователей...")

    for uid in users:
        try:
            await bot.copy_message(chat_id=uid, from_chat_id=message.chat.id, message_id=message.message_id)
            sent += 1
        except Exception:
            failed += 1
        await asyncio.sleep(0.05)

    await status.edit_text(f"✅ Рассылка завершена!\nДоставлено: {sent}\nОшибок: {failed}", reply_markup=admin_kb())
