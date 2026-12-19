from aiogram import Router, F, Bot
from aiogram.filters import CommandStart, CommandObject
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State

from config import ADMIN_IDS, MAX_VIDEO_DURATION, MAX_FILE_SIZE_MB, PRICE_PER_REQUEST
from database import add_user, get_user, update_balance, increment_usage
from keyboards import main_menu_kb, cancel_kb, buy_kb
from ai_service import analyze_video_with_astra

router = Router()


class AnalyzeState(StatesGroup):
    waiting_for_video = State()


WELCOME_TEXT = (
    "🚀 **Добро пожаловать в Astra 6.3 Vision!**\n\n"
    "Этот бот работает на базе прорывной мультимодальной нейросети нового поколения **GPT-6.3 Astra**, "
    "которая способна считывать микродвижения, мимику, артикуляцию и траекторию письма прямо с видео.\n\n"
    "🔥 **Что умеет бот (3 уникальные функции):**\n"
    "1. 🕵️ **Детектор лжи** — анализирует микровыражения лица, движение глаз и напряжение мышц, чтобы определить, говорит человек правду или лжет.\n"
    "2. 👄 **Чтение по губам** — распознает слова и фразы по движению губ, даже если на видео полностью выключен звук.\n"
    "3. ✍️ **Распознавание письма** — отслеживает движения ручки и пальцев в кадре, угадывая текст, который человек пишет на бумаге.\n\n"
    "💎 Стоимость 1 анализа: **{price} ⭐️** (или бесплатно за приглашенных друзей).\n"
    "👇 **Выберите нужный режим ниже:**"
)

MODE_INSTRUCTIONS = {
    "lie_detector": (
        "🕵️ **Режим: Детектор лжи (Astra 6.3)**\n\n"
        "Нейросеть проанализирует микровыражения, взгляд и мимику говорящего.\n\n"
        "📹 **Как снять правильное видео:**\n"
        "• Длительность: **до {dur} секунд** (можно кружок или обычное видео).\n"
        "• Лицо и рот человека должны быть хорошо освещены и находиться в фокусе.\n"
        "• Не закрывайте лицо руками или посторонними предметами.\n\n"
        "📤 **Отправьте видео прямо сейчас:**"
    ),
    "lip_reading": (
        "👄 **Режим: Чтение по губам (Astra 6.3)**\n\n"
        "Astra 6.3 считывает артикуляцию губ и восстанавливает произнесенный текст без звука.\n\n"
        "📹 **Как снять правильное видео:**\n"
        "• Длительность: **до {dur} секунд**.\n"
        "• Рот говорящего должен быть крупным планом, строго анфас или в легкий полуоборот.\n"
        "• Хорошее освещение без резких теней на губах.\n\n"
        "📤 **Отправьте видео прямо сейчас:**"
    ),
    "handwriting": (
        "✍️ **Режим: Угадать, что пишет человек (Astra 6.3)**\n\n"
        "Нейросеть проследит за траекторией кончика ручки и определит написанный текст.\n\n"
        "📹 **Как снять правильное видео:**\n"
        "• Длительность: **до {dur} секунд**.\n"
        "• Снимайте сверху или сбоку так, чтобы кисть руки не перекрывала кончик ручки и лист.\n"
        "• Камера должна быть зафиксирована без сильной тряски.\n\n"
        "📤 **Отправьте видео прямо сейчас:**"
    )
}


@router.message(CommandStart())
async def cmd_start(message: Message, command: CommandObject, state: FSMContext):
    await state.clear()
    ref_id = None
    if command.args and command.args.isdigit():
        ref_id = int(command.args)

    await add_user(message.from_user.id, message.from_user.username, ref_id)
    user = await get_user(message.from_user.id)
    is_admin = message.from_user.id in ADMIN_IDS

    text = WELCOME_TEXT.format(price=PRICE_PER_REQUEST) + f"\n\n💳 **Ваш баланс:** `{user['balance']}` запросов"
    await message.answer(text, reply_markup=main_menu_kb(is_admin), parse_mode="Markdown")


@router.callback_query(F.data == "back_main")
async def back_to_main(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    user = await get_user(callback.from_user.id)
    is_admin = callback.from_user.id in ADMIN_IDS
    text = WELCOME_TEXT.format(price=PRICE_PER_REQUEST) + f"\n\n💳 **Ваш баланс:** `{user['balance']}` запросов"
    await callback.message.edit_text(text, reply_markup=main_menu_kb(is_admin), parse_mode="Markdown")
    await callback.answer()


@router.callback_query(F.data == "referral")
async def show_referral(callback: CallbackQuery, bot: Bot):
    user = await get_user(callback.from_user.id)
    bot_info = await bot.get_me()
    ref_link = f"https://t.me{bot_info.username}?start={callback.from_user.id}"

    text = (
        "👥 **Реферальная программа**\n\n"
        "Приглашайте друзей по вашей персональной ссылке:\n"
        f"`{ref_link}`\n\n"
        "🎁 **Условия бонуса:**\n"
        "Как только приглашенный друг совершит свою первую покупку в боте, вы автоматически получите **+1 бесплатный запрос** к Astra 6.3!\n\n"
        f"📊 Приглашено друзей: **{user['referrals_count']}**"
    )
    await callback.message.edit_text(text, reply_markup=cancel_kb(), parse_mode="Markdown")
    await callback.answer()


@router.callback_query(F.data.startswith("mode:"))
async def select_mode(callback: CallbackQuery, state: FSMContext):
    mode = callback.data.split(":")[1]
    user = await get_user(callback.from_user.id)

    if user["balance"] <= 0:
        await callback.message.edit_text(
            f"🔒 **Недостаточно запросов на балансе!**\n\n"
            f"У вас `0` доступных анализов. Приобретите запрос за Telegram Stars ({PRICE_PER_REQUEST} ⭐️) "
            f"или пригласите друга по реферальной ссылке.",
            reply_markup=buy_kb(),
            parse_mode="Markdown"
        )
        await callback.answer()
        return

    await state.set_state(AnalyzeState.waiting_for_video)
    await state.update_data(mode=mode)

    instruction = MODE_INSTRUCTIONS[mode].format(dur=MAX_VIDEO_DURATION)
    await callback.message.edit_text(instruction, reply_markup=cancel_kb(), parse_mode="Markdown")
    await callback.answer()


@router.message(AnalyzeState.waiting_for_video, F.video | F.video_note)
async def process_video(message: Message, state: FSMContext, bot: Bot):
    user = await get_user(message.from_user.id)
    if not user or user["balance"] <= 0:
        await state.clear()
        await message.answer("🔒 На балансе закончились запросы.", reply_markup=buy_kb())
        return

    media = message.video or message.video_note

    if media.duration > MAX_VIDEO_DURATION:
        await message.answer(
            f"⏱ **Видео слишком длинное ({media.duration} сек)!**\n"
            f"Пожалуйста, обрежьте ролик до **{MAX_VIDEO_DURATION} секунд** и отправьте снова.",
            reply_markup=cancel_kb(),
            parse_mode="Markdown"
        )
        return

    if media.file_size and media.file_size > MAX_FILE_SIZE_MB * 1024 * 1024:
        await message.answer(
            f"📦 **Файл слишком тяжелый!** Максимальный размер — {MAX_FILE_SIZE_MB} МБ. Сожмите видео и отправьте снова.",
            reply_markup=cancel_kb(),
            parse_mode="Markdown"
        )
        return

    data = await state.get_data()
    mode = data.get("mode", "lie_detector")

    wait_msg = await message.answer(
        "⏳ **Загружаю видео в Astra 6.3 и провожу нейросетевой анализ...**\nЭто займет 10–25 секунд.",
        parse_mode="Markdown"
    )

    try:
        file = await bot.get_file(media.file_id)
        file_io = await bot.download_file(file.file_path)
        video_bytes = file_io.read()
    except Exception as e:
        try:
            await wait_msg.delete()
        except Exception:
            pass
        await message.answer(
            f"❌ Не удалось скачать видео с серверов Telegram: {e}\nПопробуйте отправить ролик заново.",
            reply_markup=cancel_kb()
        )
        return

    success, result_text = await analyze_video_with_astra(video_bytes, mode)

    try:
        await wait_msg.delete()
    except Exception:
        pass

    if success:
        await update_balance(message.from_user.id, -1)
        await increment_usage(message.from_user.id)
        await state.clear()
        updated_user = await get_user(message.from_user.id)
        is_admin = message.from_user.id in ADMIN_IDS
        final_text = f"{result_text}\n\n💳 Осталось запросов: {updated_user['balance']}"

        try:
            await message.answer(
                final_text,
                reply_markup=main_menu_kb(is_admin),
                parse_mode="Markdown"
            )
        except Exception:
            # Если нейросеть сгенерировала символы, ломающие Markdown — отправляем чистым текстом
            await message.answer(
                final_text,
                reply_markup=main_menu_kb(is_admin)
            )
    else:
        try:
            await message.answer(result_text, reply_markup=cancel_kb(), parse_mode="Markdown")
        except Exception:
            await message.answer(result_text, reply_markup=cancel_kb())



@router.message(AnalyzeState.waiting_for_video)
async def wrong_content_type(message: Message):
    await message.answer(
        "📹 Пожалуйста, отправьте именно **видео** или **видеосообщение (кружок)** длительностью до 40 секунд.",
        reply_markup=cancel_kb(),
        parse_mode="Markdown"
    )
