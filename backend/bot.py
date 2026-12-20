import os
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import CommandStart, Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo, MenuButtonWebApp, LabeledPrice
from aiogram.enums import ParseMode
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
WEBAPP_URL = os.getenv("WEBAPP_URL", "https://example.com")
ADMIN_IDS = [int(x.strip()) for x in os.getenv("ADMIN_IDS", "8272019704").split(",") if x.strip()]

if not BOT_TOKEN:
    print("[bot] BOT_TOKEN is empty — polling disabled")
    bot = None
    dp = Dispatcher()
else:
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()

def get_main_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text="🎁 Открыть TonGift",
            web_app=WebAppInfo(url=WEBAPP_URL)
        )],
        [InlineKeyboardButton(text="📊 Мой баланс", callback_data="balance")],
        [InlineKeyboardButton(text="ℹ️ Помощь", callback_data="help")],
    ])

@dp.message(CommandStart())
async def cmd_start(message: types.Message):
    from database import get_or_create_user, get_user, record_referral
    user = message.from_user
    existing = await get_user(user.id)
    is_admin = user.id in ADMIN_IDS
    await get_or_create_user(
        user_id=user.id,
        username=user.username,
        first_name=user.first_name,
        last_name=user.last_name,
        is_admin=is_admin
    )
    
    # Accept a referral only on a genuine first /start from a new Telegram user.
    if not existing and message.text:
        parts = message.text.split(maxsplit=1)
        if len(parts) == 2 and parts[1].startswith("ref_"):
            try:
                referrer_id = int(parts[1][4:])
                await record_referral(referrer_id, user.id)
            except (TypeError, ValueError):
                pass

    text = (
        f"<b>TonGift</b>\n\n"
        f"Привет, {user.first_name or 'друг'}!\n\n"
        f"Открывай кейсы с подарками Telegram.\n"
        f"Обычные и уникальные дропы.\n"
        f"Привяжи кошелёк и получи <b>+10 GRAM</b>.\n\n"
        f"Жми кнопку ниже 👇"
    )
    
    await message.answer(text, reply_markup=get_main_keyboard(), parse_mode=ParseMode.HTML)
    
    # Устанавливаем Menu Button
    try:
        await bot.set_chat_menu_button(
            chat_id=message.chat.id,
            menu_button=MenuButtonWebApp(
                text="Открыть TonGift",
                web_app=WebAppInfo(url=WEBAPP_URL)
            )
        )
    except Exception:
        pass

@dp.callback_query(F.data == "balance")
async def cb_balance(callback: types.CallbackQuery):
    from database import get_user
    user = await get_user(callback.from_user.id)
    if not user:
        await callback.answer("Сначала нажми /start", show_alert=True)
        return
    
    text = (
        f"<b>Твой баланс</b>\n\n"
        f"GRAM: <b>{user['balance']:.2f}</b>\n"
        f"Telegram Stars: <b>{int(user.get('stars_balance') or 0)}</b>\n"
        f"Кошелёк: {'✅ привязан' if user['wallet_linked'] else '❌ не привязан'}\n"
    )
    await callback.message.answer(text, parse_mode=ParseMode.HTML)
    await callback.answer()

@dp.callback_query(F.data == "help")
async def cb_help(callback: types.CallbackQuery):
    text = (
        "<b>Как играть в TonGift</b>\n\n"
        "1. Открой мини-приложение\n"
        "2. Выбери кейс с подарками\n"
        "3. Открой и получи обычный или уникальный подарок\n"
        "4. Привяжи TON-кошелёк → +10 GRAM\n\n"
        "Подарки сохраняются в инвентаре."
    )
    await callback.message.answer(text, parse_mode=ParseMode.HTML)
    await callback.answer()

@dp.message(Command("admin"))
async def cmd_admin(message: types.Message):
    if message.from_user.id not in ADMIN_IDS:
        return
    from database import get_stats
    stats = await get_stats()
    text = (
        f"<b>Админ-панель</b>\n\n"
        f"Пользователей: {stats['users']}\n"
        f"Открытий: {stats['opens']}\n"
        f"Всего GRAM в системе: {stats['total_balance']}\n\n"
        f"Используй мини-приложение для управления."
    )
    await message.answer(text, parse_mode=ParseMode.HTML)

async def start_bot():
    if not bot:
        print("[bot] no token, skip polling")
        return
    try:
        await dp.start_polling(bot)
    except Exception as e:
        print(f"[bot] polling error: {e}")
