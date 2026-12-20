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

@dp.pre_checkout_query()
async def stars_pre_checkout(query: types.PreCheckoutQuery):
    """Only approve a pending server-created XTR invoice with an exact amount."""
    from database import get_db
    db = await get_db()
    try:
        async with db.execute(
            "SELECT user_id, amount, currency, status FROM stars_payments WHERE invoice_payload=?",
            (query.invoice_payload,),
        ) as cur:
            order = await cur.fetchone()
        valid = bool(
            order
            and order["status"] == "pending"
            and int(order["user_id"]) == int(query.from_user.id)
            and order["currency"] == "XTR"
            and query.currency == "XTR"
            and int(query.total_amount) == int(order["amount"])
        )
        await query.answer(
            ok=valid,
            error_message=None if valid else "Платёж не найден или его сумма изменилась.",
        )
    finally:
        await db.close()


@dp.message(F.successful_payment)
async def stars_successful_payment(message: types.Message):
    """Credit only Telegram-confirmed XTR payments; charge IDs are idempotent."""
    payment = message.successful_payment
    if not payment or payment.currency != "XTR":
        return
    from database import get_db
    db = await get_db()
    try:
        await db.execute("BEGIN IMMEDIATE")
        async with db.execute(
            "SELECT id, user_id, amount, status FROM stars_payments WHERE invoice_payload=?",
            (payment.invoice_payload,),
        ) as cur:
            order = await cur.fetchone()
        if (
            not order
            or order["status"] != "pending"
            or int(order["user_id"]) != int(message.from_user.id)
            or int(order["amount"]) != int(payment.total_amount)
            or not payment.telegram_payment_charge_id
        ):
            await db.rollback()
            return
        cur = await db.execute(
            "UPDATE stars_payments SET status='paid', telegram_payment_charge_id=?, paid_at=CURRENT_TIMESTAMP WHERE id=? AND status='pending'",
            (payment.telegram_payment_charge_id, int(order["id"])),
        )
        if cur.rowcount != 1:
            await db.rollback()
            return
        await db.execute(
            "UPDATE users SET stars_balance=stars_balance+?, updated_at=CURRENT_TIMESTAMP WHERE user_id=?",
            (int(payment.total_amount), int(order["user_id"])),
        )
        await db.execute(
            "INSERT INTO transactions(user_id,amount,description,currency) VALUES(?,?,?,?)",
            (int(order["user_id"]), int(payment.total_amount), "Пополнение Telegram Stars", "STARS"),
        )
        await db.commit()
        try:
            await message.answer(f"Зачислено {int(payment.total_amount)} Telegram Stars.")
        except Exception:
            pass
    except Exception:
        await db.rollback()
        raise
    finally:
        await db.close()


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
