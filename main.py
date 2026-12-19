import asyncio
import logging
from aiogram import Bot, Dispatcher
from config import BOT_TOKEN
from database import init_db
import handlers_user
import handlers_payment
import handlers_admin

logging.basicConfig(level=logging.INFO)

async def main():
    await init_db()  # <-- Эта строка создает таблицу users при запуске бота
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()

    dp.include_router(handlers_admin.router)
    dp.include_router(handlers_payment.router)
    dp.include_router(handlers_user.router)

    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
