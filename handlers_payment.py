from aiogram import Router, F, Bot
from aiogram.types import CallbackQuery, LabeledPrice, PreCheckoutQuery, Message
from config import ADMIN_IDS, REFERRAL_BONUS_STARS
from database import record_purchase, get_user
from keyboards import buy_kb, main_menu_kb

router = Router()

@router.callback_query(F.data == "buy_menu")
async def open_buy_menu(callback: CallbackQuery):
    await callback.message.edit_text(
        "⭐️ Пополнение внутреннего баланса\n\n"
        "Выберите сумму пополнения в Telegram Stars.\n"
        "Если видео окажется плохого качества — Stars с баланса не спишутся!",
        reply_markup=buy_kb()
    )
    await callback.answer()

@router.callback_query(F.data.startswith("pay:"))
async def send_stars_invoice(callback: CallbackQuery):
    stars_amount = int(callback.data.split(":")[1])

    await callback.message.answer_invoice(
        title=f"Пополнение баланса на {stars_amount} ⭐️",
        description="Баланс для работы с видео-нейросетью GPT-6.3 Astra",
        payload=f"topup_{stars_amount}",
        provider_token="",
        currency="XTR",
        prices=[LabeledPrice(label=f"{stars_amount} Stars", amount=stars_amount)]
    )
    await callback.answer()

@router.pre_checkout_query()
async def pre_checkout_handler(pre_checkout_query: PreCheckoutQuery):
    await pre_checkout_query.answer(ok=True)

@router.message(F.successful_payment)
async def successful_payment_handler(message: Message, bot: Bot):
    stars_paid = int(message.successful_payment.invoice_payload.split("_")[1])
    referrer_id = await record_purchase(message.from_user.id, stars_paid, REFERRAL_BONUS_STARS)
    user = await get_user(message.from_user.id)
    is_admin = message.from_user.id in ADMIN_IDS

    await message.answer(
        f"✅ Баланс пополнен на +{stars_paid} ⭐️!\n"
        f"💳 Текущий баланс: {user['balance_stars']} ⭐️",
        reply_markup=main_menu_kb(is_admin)
    )

    if referrer_id:
        try:
            await bot.send_message(
                referrer_id,
                f"🎉 Ваш друг пополнил баланс! Вам начислен бонус +{REFERRAL_BONUS_STARS} ⭐️."
            )
        except Exception:
            pass
