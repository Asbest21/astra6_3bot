from aiogram import Router, F, Bot
from aiogram.types import CallbackQuery, LabeledPrice, PreCheckoutQuery, Message
from config import PRICE_PER_REQUEST, ADMIN_IDS
from database import record_purchase, get_user
from keyboards import buy_kb, main_menu_kb

router = Router()

PACKAGES = {
    "1": {"requests": 1, "stars": PRICE_PER_REQUEST, "title": "1 запрос к Astra 6.3"},
    "3": {"requests": 3, "stars": PRICE_PER_REQUEST * 3 - 10, "title": "Пакет: 3 запроса к Astra 6.3"},
}


@router.callback_query(F.data == "buy_menu")
async def open_buy_menu(callback: CallbackQuery):
    await callback.message.edit_text(
        "⭐️ **Пополнение баланса запросов**\n\n"
        "Оплата производится мгновенно через официальную валюту **Telegram Stars**.\n"
        "Если видео окажется плохого качества и нейросеть не сможет его распознать — **попытка не сгорит**!",
        reply_markup=buy_kb(),
        parse_mode="Markdown"
    )
    await callback.answer()


@router.callback_query(F.data.startswith("pay:"))
async def send_stars_invoice(callback: CallbackQuery):
    pack_id = callback.data.split(":")[1]
    pack = PACKAGES.get(pack_id)
    if not pack:
        await callback.answer("Неверный пакет", show_alert=True)
        return

    await callback.message.answer_invoice(
        title=pack["title"],
        description="Доступ к мультимодальному видео-анализу на базе GPT-6.3 Astra",
        payload=f"pack_{pack['requests']}_{pack['stars']}",
        provider_token="",  # Для Telegram Stars обязательно оставляем пустым!
        currency="XTR",
        prices=[LabeledPrice(label=pack["title"], amount=pack["stars"])]
    )
    await callback.answer()


@router.pre_checkout_query()
async def pre_checkout_handler(pre_checkout_query: PreCheckoutQuery):
    await pre_checkout_query.answer(ok=True)


@router.message(F.successful_payment)
async def successful_payment_handler(message: Message, bot: Bot):
    payload = message.successful_payment.invoice_payload
    _, req_str, stars_str = payload.split("_")
    requests_added = int(req_str)
    stars_paid = int(stars_str)

    referrer_id = await record_purchase(message.from_user.id, stars_paid, requests_added)
    user = await get_user(message.from_user.id)
    is_admin = message.from_user.id in ADMIN_IDS

    await message.answer(
        f"✅ **Оплата прошла успешно!**\n\n"
        f"Начислено запросов: **+{requests_added}**\n"
        f"💳 Текущий баланс: `{user['balance']}` запросов",
        reply_markup=main_menu_kb(is_admin),
        parse_mode="Markdown"
    )

    if referrer_id:
        try:
            await bot.send_message(
                referrer_id,
                "🎉 **Ваш реферал совершил первую покупку!**\nВам начислен **+1 бесплатный запрос** к Astra 6.3!",
                parse_mode="Markdown"
            )
        except Exception:
            pass
