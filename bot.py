import asyncio
import logging
import os
import random
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.utils.keyboard import InlineKeyboardBuilder
from films_data import FILMS

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")
CHANNEL_ID = os.getenv("CHANNEL_ID")
SUPPORT_TEXT = os.getenv("SUPPORT_TEXT")
INSTRUCTION_TEXT = os.getenv("INSTRUCTION_TEXT", "📋 Инструкция: используйте кнопки для поиска фильмов.")

logging.basicConfig(level=logging.INFO)

class FilmSearch(StatesGroup):
    waiting_for_id = State()

async def check_subscription(bot: Bot, user_id: int) -> bool:
    try:
        member = await bot.get_chat_member(chat_id=CHANNEL_ID, user_id=user_id)
        return member.status in ("creator", "administrator", "member")
    except Exception as e:
        logging.error(f"Ошибка проверки подписки: {e}")
        return False

def get_main_inline_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="🔍 Поиск фильма по ID", callback_data="search_by_id")
    builder.button(text="🎲 Рандомный фильм", callback_data="random_film")
    builder.button(text="❤️ Поддержать автора", callback_data="support_author")
    builder.button(text="📖 Информация", callback_data="instructions")
    builder.adjust(1)
    return builder.as_markup()

def build_caption(film: dict, film_id: str) -> str:
    return (
        f"<b>🎥 {film['title']}</b>\n\n"
        f"📄 {film['description']}\n\n"
        f"📅 Год: {film['year']}\n\n"
        f"⌛ Длительность: {film['duration']}\n\n"
        f"🛠️ Производитель: {film['producer']}\n\n"
        f"🔢 ID: {film_id}\n\n"
        f"🌟 Рейтинг IMDb: {film['imdb_rating']}\n\n"
        f"🔗 Ссылка на IMDb: {film['imdb_url']}\n\n"
        f"💖 Персональная оценка: {film['personal_rating']}\n\n"
        f"💖 Чтобы найти фильм еще раз, напишите /start"
    )

async def start_command(message: types.Message, state: FSMContext):
    await state.clear()
    user_id = message.from_user.id
    if not await check_subscription(message.bot, user_id):
        await message.answer(
            f"❌ Для использования бота подпишитесь на канал {CHANNEL_ID} и нажмите /start снова."
        )
        return
    await message.answer(
        "Привет! Я бот-кинотека. Выбери действие:",
        reply_markup=get_main_inline_keyboard()
    )

async def main_callback_handler(callback: types.CallbackQuery, state: FSMContext):
    user_id = callback.from_user.id
    if not await check_subscription(callback.bot, user_id):
        await callback.answer(
            f"❌ Подпишитесь на {CHANNEL_ID}, чтобы продолжить.",
            show_alert=True
        )
        return

    data = callback.data

    if data == "search_by_id":
        await state.set_state(FilmSearch.waiting_for_id)
        await callback.message.answer("Введите ID фильма (например, 1_001):")
        await callback.answer()

    elif data == "random_film":
        if not FILMS:
            await callback.answer("Библиотека пуста.", show_alert=True)
            return
        film_id = random.choice(list(FILMS.keys()))
        film = FILMS[film_id]
        caption = build_caption(film, film_id)
        try:
            await callback.message.answer_photo(
                photo=film["image_url"],
                caption=caption,
                parse_mode="HTML"
            )
        except Exception as e:
            logging.error(f"Ошибка отправки фото: {e}")
            await callback.message.answer(caption, parse_mode="HTML")
        await callback.answer()

    elif data == "support_author":
        await callback.message.answer(SUPPORT_TEXT)
        await callback.answer()

    elif data == "instructions":
        await callback.message.answer(INSTRUCTION_TEXT)
        await callback.answer()

async def process_film_id(message: types.Message, state: FSMContext):
    film_id = message.text.strip()
    film = FILMS.get(film_id)
    if not film:
        await message.answer(
            "❌ ID фильма не найден. Проверьте правильность ввода ID и напишите его заново, "
            "перед этим напишите /start"
        )
        return
    caption = build_caption(film, film_id)
    try:
        await message.answer_photo(
            photo=film["image_url"],
            caption=caption,
            parse_mode="HTML"
        )
    except Exception as e:
        logging.error(f"Ошибка отправки фото: {e}")
        await message.answer(caption, parse_mode="HTML")
    await state.clear()

async def main():
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher(storage=MemoryStorage())

    dp.message.register(start_command, Command(commands=["start"]))
    dp.callback_query.register(main_callback_handler, F.data.in_({
        "search_by_id", "random_film", "support_author", "instructions"
    }))
    dp.message.register(process_film_id, StateFilter(FilmSearch.waiting_for_id))

    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())