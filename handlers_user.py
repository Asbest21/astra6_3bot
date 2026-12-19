from aiogram import Router, F, Bot
from aiogram.filters import CommandStart, CommandObject
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State

from config import ADMIN_IDS, MAX_VIDEO_DURATION, MAX_FILE_SIZE_MB, MODES, REFERRAL_BONUS_STARS
from database import add_user, get_user, update_balance, increment_usage
from keyboards import main_menu_kb, cancel_kb, buy_kb
from ai_service import analyze_video_with_astra

router = Router()

class AnalyzeState(StatesGroup):
    waiting_for_video = State()

WELCOME_TEXT = (
    "🚀 Добро пожаловать в Astra 6.3 Vision!\n\n"
    "Бот работает на базе нейросети GPT-6.3 Astra с анализом видео и звука:\n\n"
    f"🕵️ Детектор лжи ({MODES['lie_detector']['price']} ⭐️) — слушает голос, считывает мимику и определяет, врет человек или нет.\n"
    f"👄 Чтение по губам ({MODES['lip_reading']['price']} ⭐️) — 36 кадров высокого разрешения для распознавания речи даже без звука.\n"
    f"✍️ Угадать, что пишет ({MODES['handwriting']['price']} ⭐️) — отслеживает движение ручки на бумаге и читает текст.\n\n"
    "👇 Выберите нужную функцию:"
)

MODE_INSTRUCTIONS = {
    "lie_detector": (
        f"🕵️ Режим: Детектор лжи (стоимость: {MODES['lie_detector']['price']} ⭐️)\n\n"
        "Astra 6.3 прослушает речь и сопоставит слова с мимикой лица.\n"
        f"📹 Снимите видео или кружок до {MAX_VIDEO_DURATION} сек с хорошим светом и звуком.\n\n"
        "📤 Отправьте видео прямо сейчас:"
    ),
    "lip_reading": (
        f"👄 Режим: Чтение по губам (стоимость: {MODES['lip_reading']['price']} ⭐️)\n\n"
        "Astra 6.3 разберет 36 кадров артикуляции губ и восстановит сказанные слова.\n"
        f"📹 Снимите рот говорящего крупным планом (до {MAX_VIDEO_DURATION} сек, при хорошем освещении).\n\n"
        "📤 Отправьте видео прямо сейчас:"
    ),
    "handwriting": (
        f"✍️ Режим: Угадать, что пишет человек (стоимость: {MODES['handwriting']['price']} ⭐️)\n\n"
        "Astra 6.3 проследит за кончиком ручки и определит написанный текст.\n"
        f"📹 Снимите процесс письма сверху или сбоку (до {MAX_VIDEO_DURATION} сек), чтобы кисть не закрывала ручку.\n\n"
        "📤 Отправьте видео прямо сейчас:"
    )
}

@router.message(CommandStart())
async def cmd_start(message: Message, command: CommandObject, state: FSMContext):
    await state.clear()
    ref_id = int(command.args) if (command.args and command.args.isdigit()) else None

    await add_user(message.from_user.id, message.from_user.username, ref_id)
    user = await get_user(message.from_user.id)
    is_admin = message.from_user.id in ADMIN_IDS

    text = f"{WELCOME_TEXT}\n\n💳 Ваш баланс: {user['balance_stars']} ⭐️"
    await message.answer(text, reply_markup=main_menu_kb(is_admin))

@router.callback_query(F.data == "back_main")
async def back_to_main(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    user = await get_user(callback.from_user.id)
    is_admin = callback.from_user.id in ADMIN_IDS
    text = f"{WELCOME_TEXT}\n\n💳 Ваш баланс: {user['balance_stars']} ⭐️"
    await callback.message.edit_text(text, reply_markup=main_menu_kb(is_admin))
    await callback.answer()

@router.callback_query(F.data == "referral")
async def show_referral(callback: CallbackQuery, bot: Bot):
    user = await get_user(callback.from_user.id)
    bot_info = await bot.get_me()
    ref_link = f"https://t.me{bot_info.username}?start={callback.from_user.id}"

    text = (
        "👥 Реферальная программа\n\n"
        f"Ваша ссылка:\n{ref_link}\n\n"
        f"🎁 Как только приглашенный друг пополнит баланс впервые, вы получите +{REFERRAL_BONUS_STARS} ⭐️ на счет!\n\n"
        f"📊 Приглашено друзей: {user['referrals_count']}"
    )
    await callback.message.edit_text(text, reply_markup=cancel_kb())
    await callback.answer()

@router.callback_query(F.data.startswith("mode:"))
async def select_mode(callback: CallbackQuery, state: FSMContext):
    mode = callback.data.split(":")[1]
    price = MODES[mode]["price"]
    user = await get_user(callback.from_user.id)

    if user["balance_stars"] < price:
        await callback.message.edit_text(
            f"🔒 Недостаточно Stars на балансе!\n\n"
            f"Для этого режима нужно: {price} ⭐️\n"
            f"Ваш текущий баланс: {user['balance_stars']} ⭐️\n\n"
            f"Пополните баланс ниже:",
            reply_markup=buy_kb()
        )
        await callback.answer()
        return

    await state.set_state(AnalyzeState.waiting_for_video)
    await state.update_data(mode=mode)

    await callback.message.edit_text(MODE_INSTRUCTIONS[mode], reply_markup=cancel_kb())
    await callback.answer()

@router.message(AnalyzeState.waiting_for_video, F.video | F.video_note)
async def process_video(message: Message, state: FSMContext, bot: Bot):
    data = await state.get_data()
    mode = data.get("mode", "lie_detector")
    price = MODES[mode]["price"]

    user = await get_user(message.from_user.id)
    if not user or user["balance_stars"] < price:
        await state.clear()
        await message.answer("🔒 На балансе недостаточно Stars.", reply_markup=buy_kb())
        return

    media = message.video or message.video_note

    if media.duration > MAX_VIDEO_DURATION:
        await message.answer(
            f"⏱ Видео слишком длинное ({media.duration} сек). Обрежьте ролик до {MAX_VIDEO_DURATION} сек и отправьте снова.",
            reply_markup=cancel_kb()
        )
        return

    if media.file_size and media.file_size > MAX_FILE_SIZE_MB * 1024 * 1024:
        await message.answer(
            f"📦 Файл тяжелее {MAX_FILE_SIZE_MB} МБ. Сожмите видео и отправьте снова.",
            reply_markup=cancel_kb()
        )
        return

    wait_msg = await message.answer("⏳ Загружаю видео и аудио в Astra 6.3... Ожидайте 10–25 секунд.")

    try:
        file = await bot.get_file(media.file_id)
        file_io = await bot.download_file(file.file_path)
        video_bytes = file_io.read()
    except Exception as e:
        try:
            await wait_msg.delete()
        except Exception:
            pass
        await message.answer(f"❌ Ошибка скачивания видео: {e}", reply_markup=cancel_kb())
        return

    success, result_text = await analyze_video_with_astra(video_bytes, mode)

    try:
        await wait_msg.delete()
    except Exception:
        pass

    if success:
        await update_balance(message.from_user.id, -price)
        await increment_usage(message.from_user.id)
        await state.clear()
        updated_user = await get_user(message.from_user.id)
        is_admin = message.from_user.id in ADMIN_IDS

        final_text = f"{result_text}\n\n💳 Списано: {price} ⭐️ | Остаток: {updated_user['balance_stars']} ⭐️"
        await message.answer(final_text, reply_markup=main_menu_kb(is_admin))
    else:
        await message.answer(result_text, reply_markup=cancel_kb())

@router.message(AnalyzeState.waiting_for_video)
async def wrong_content_type(message: Message):
    await message.answer(
        f"📹 Отправьте именно видео или кружок длительностью до {MAX_VIDEO_DURATION} секунд.",
        reply_markup=cancel_kb()
    )
