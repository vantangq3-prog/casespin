import os
from datetime import date
import hashlib
import hmac
import json
import re
from urllib.parse import parse_qsl
from fastapi import FastAPI, Request, HTTPException, Header, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel
from dotenv import load_dotenv
import asyncio
import urllib.request

load_dotenv()

from database import (
    init_db, get_or_create_user, get_user, update_balance,
    set_wallet, add_to_inventory, get_inventory, get_stats,
    admin_set_balance, get_all_users,
    can_claim_daily, set_daily_claimed, claim_task, get_user_meta,
    remove_inventory_item, get_db, get_referral_count
)
from cases import get_all_cases, get_case, open_case, get_rarity_info, RARITIES
from currency import STARS_PER_GRAM, CURRENCY_RULES, SUPPORTED_CURRENCIES, gram_to_stars, stars_to_gram
from bot import start_bot, ADMIN_IDS, BOT_TOKEN
import random
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

app = FastAPI(title="TonGift API")


from fastapi import Request
from starlette.responses import FileResponse

@app.middleware("http")
async def no_cache_html(request: Request, call_next):
    response = await call_next(request)
    path = request.url.path or ""
    if path.endswith(".html") or path in ("/", ""):
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    elif path.endswith((".js", ".css")):
        response.headers["Cache-Control"] = "no-cache"
    return response


app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://casespin.onrender.com", "https://*.onrender.com", "*"],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

# === Models ===

class InitData(BaseModel):
    initData: str

class CurrencyPreferenceRequest(BaseModel):
    currency: str
    initData: str

class OpenCaseRequest(BaseModel):
    case_id: str
    quantity: int = 1
    currency: str = "GRAM"
    initData: str

class LinkWalletRequest(BaseModel):
    address: str
    initData: str

class AdminBalanceRequest(BaseModel):
    user_id: int
    balance: float
    initData: str

class AdminCasePriceRequest(BaseModel):
    case_id: str
    price: float
    initData: str

class AdminCreateCaseRequest(BaseModel):
    case_id: str
    name: str
    description: str = ""
    price: float
    image: str = "🎁"
    gift_ids: list[str]
    initData: str

class InventorySellRequest(BaseModel):
    inv_id: int
    initData: str

class UpgradeRequest(BaseModel):
    inv_id: int
    initData: str

class UpgradeBalanceRequest(BaseModel):
    amount: Decimal
    multi: float
    inv_id: int = 0
    initData: str

class GiftUpgradeRequest(BaseModel):
    inv_id: int
    multi: float
    target_id: str | None = None
    initData: str

class TaskClaimRequest(BaseModel):
    task_id: str
    initData: str

TASKS = [
    {"id": "daily_visit", "title": "Ежедневный вход", "reward": 5, "desc": "Зайди в приложение"},
    {"id": "open_3", "title": "Открой 3 кейса", "reward": 10, "desc": "Открой любые 3 кейса"},
    {"id": "link_wallet", "title": "Привяжи кошелёк", "reward": 10, "desc": "Подключи TON-кошелёк"},
    {"id": "invite", "title": "Пригласи друга", "reward": 15, "desc": "Поделись ботом с другом"},
]

RARITY_ORDER = ["common", "uncommon", "rare", "epic", "legendary"]

MARKET_GIFTS_URL = "https://atlannn.github.io/telegram-gifts-floor-price/api/v1/latest.json"
# Conversion and minimum-stake rules live in currency.py.
_market_gifts_cache = {"at": 0.0, "items": []}
MARKET_GIFT_NAMES = {
"algorithmcup":"Algorithm Cup","artisanbrick":"Artisan Brick","astralshard":"Astral Shard","bdaycandle":"Birthday Candle",
"berrybox":"Berry Box","bigyear":"Big Year","blingbinky":"Bling Binky","bondedring":"Bonded Ring","bowtie":"Bow Tie",
"bunnymuffin":"Bunny Muffin","candycane":"Candy Cane","chillflame":"Chill Flame","cloverpin":"Clover Pin",
"cookieheart":"Cookie Heart","crystalball":"Crystal Ball","cupidcharm":"Cupid Charm","deskcalendar":"Desk Calendar",
"diamondring":"Diamond Ring","durovscap":"Durov's Cap","durovsglasses":"Durov's Glasses","easteregg":"Easter Egg",
"electricskull":"Electric Skull","eternalcandle":"Eternal Candle","eternalrose":"Eternal Rose","evileye":"Evil Eye",
"faithamulet":"Faith Amulet","finepen":"Fine Pen","flyingbroom":"Flying Broom","freshsocks":"Fresh Socks",
"gemsignet":"Gem Signet","genielamp":"Genie Lamp","gingercookie":"Ginger Cookie","hangingstar":"Hanging Star",
"happybrownie":"Happy Brownie","heartlocket":"Heart Locket","heroichelmet":"Heroic Helmet","hexpot":"Hex Pot",
"hoarsehorse":"Hoarse Horse","holidaydrink":"Holiday Drink","homemadecake":"Homemade Cake",
"hypnolollipop":"Hypno Lollipop","icecream":"Ice Cream","inputkey":"Input Key","instantramen":"Instant Ramen",
"intelligencecup":"Intelligence Cup","iongem":"Ion Gem","ionicdryer":"Ionic Dryer","jackinthebox":"Jack-in-the-Box",
"jellybunny":"Jelly Bunny","jesterhat":"Jester Hat","jinglebells":"Jingle Bells","jollychimp":"Jolly Chimp",
"joyfulbundle":"Joyful Bundle","khabibspapakha":"Khabib's Papakha","kissedfrog":"Kissed Frog",
"libertyfigure":"Liberty Figure","lightsword":"Light Sword","lolpop":"Lol Pop","lootbag":"Loot Bag",
"lovecandle":"Love Candle","lovepotion":"Love Potion","lowrider":"Lowrider","luckylocket":"Lucky Locket",
"lunarsnake":"Lunar Snake","lushbouquet":"Lush Bouquet","madpumpkin":"Mad Pumpkin","magicpotion":"Magic Potion",
"mightyarm":"Mighty Arm","minioscar":"Mini Oscar","miragelamp":"Mirage Lamp","moneypot":"Money Pot",
"moodpack":"Mood Pack","moonpendant":"Moon Pendant","moussecake":"Mousse Cake","mythmask":"Myth Mask",
"nailbracelet":"Nail Bracelet","nekohelmet":"Neko Helmet","partysparkler":"Party Sparkler",
"perfumebottle":"Perfume Bottle","petsnake":"Pet Snake","plushpepe":"Plush Pepe","poolfloat":"Pool Float",
"preciouspeach":"Precious Peach","prettyposy":"Pretty Posy","rarebird":"Rare Bird","recordplayer":"Record Player",
"resistancedog":"Resistance Dog","restlessjar":"Restless Jar","sakuraflower":"Sakura Flower","santahat":"Santa Hat",
"scaredcat":"Scared Cat","sharptongue":"Sharp Tongue","signetring":"Signet Ring","skullflower":"Skull Flower",
"skystilettos":"Sky Stilettos","sleighbell":"Sleigh Bell","snakebox":"Snake Box","snoopcigar":"Snoop Cigar",
"snoopdogg":"Snoop Dogg","snowglobe":"Snow Globe","snowmittens":"Snow Mittens","spicedwine":"Spiced Wine",
"springbasket":"Spring Basket","spyagaric":"Spy Agaric","starnotepad":"Star Notepad","stellarrocket":"Stellar Rocket",
"surgeboard":"Surge Board","swagbag":"Swag Bag","swisswatch":"Swiss Watch","tamagadget":"Tama Gadget",
"timelessbook":"Timeless Book","tophat":"Top Hat","toybear":"Toy Bear","trappedheart":"Trapped Heart",
"ufcstrike":"UFC Strike","valentinebox":"Valentine Box","vicecream":"Vice Cream","victorymedal":"Victory Medal",
"vintagecigar":"Vintage Cigar","voodoodoll":"Voodoo Doll","westsidesign":"Westside Sign","whipcupcake":"Whip Cupcake",
"winterwreath":"Winter Wreath","witchhat":"Witch Hat","xmasstocking":"Xmas Stocking"
}



_telegram_gifts_cache = {"at": 0.0, "items": []}
_catalog_refresh_tasks = {}

def schedule_catalog_refresh(name, loader):
    task = _catalog_refresh_tasks.get(name)
    if task is None or task.done():
        _catalog_refresh_tasks[name] = asyncio.create_task(loader())

async def get_telegram_regular_gifts():
    now = asyncio.get_running_loop().time()
    if _telegram_gifts_cache["items"] and now - _telegram_gifts_cache["at"] < 600:
        return [dict(x) for x in _telegram_gifts_cache["items"]]
    if not BOT_TOKEN:
        raise HTTPException(503, "Telegram gift catalog is not configured")
    def _load():
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/getAvailableGifts"
        req = urllib.request.Request(url, headers={"User-Agent": "TonGift/1.0"})
        with urllib.request.urlopen(req, timeout=12) as response:
            return json.loads(response.read().decode("utf-8"))
    try:
        payload = await asyncio.to_thread(_load)
        if not payload.get("ok"):
            raise ValueError("Telegram getAvailableGifts returned an error")
        items = []
        for gift in payload.get("result", {}).get("gifts", []):
            sticker = gift.get("sticker") or {}
            items.append({
                "id": "telegram:" + str(gift["id"]),
                "telegram_gift_id": str(gift["id"]),
                "name": sticker.get("emoji") or "🎁",
                "rarity": "common",
                "value": int(gift.get("star_count") or 0),
                "price_stars": int(gift.get("star_count") or 0),
                "image_file_id": (sticker.get("thumbnail") or sticker).get("file_id"),
                "kind": "regular"
            })
        items.sort(key=lambda x: (x["price_stars"], x["name"]))
        _telegram_gifts_cache.update({"at": now, "items": items})
        return [dict(x) for x in items]
    except Exception as exc:
        print(f"[telegram gifts] refresh failed: {exc}")
        if _telegram_gifts_cache["items"]:
            return [dict(x) for x in _telegram_gifts_cache["items"]]
        raise HTTPException(503, "Не удалось загрузить список подарков Telegram")

async def get_market_unique_gifts():
    now = asyncio.get_running_loop().time()
    if _market_gifts_cache["items"] and now - _market_gifts_cache["at"] < 600:
        return [dict(x) for x in _market_gifts_cache["items"]]
    def _load():
        req = urllib.request.Request(MARKET_GIFTS_URL, headers={"User-Agent": "TonGift/1.0"})
        with urllib.request.urlopen(req, timeout=12) as response:
            return json.loads(response.read().decode("utf-8"))
    try:
        payload = await asyncio.to_thread(_load)
        items = []
        for slug, price_data in payload.get("floors", {}).items():
            if not isinstance(price_data, dict) or price_data.get("floor_gram") is None:
                continue
            items.append({
                "id": "market:" + slug, "slug": slug,
                "name": MARKET_GIFT_NAMES.get(slug, slug),
                "rarity": "epic", "value": 201,
                "market_price_gram": float(price_data["floor_gram"]),
                "value_stars": float(price_data["floor_gram"]) * STARS_PER_GRAM,
                "price_stars": float(price_data["floor_gram"]) * STARS_PER_GRAM,
                "price_source": "Fragment", "price_date": payload.get("date"), "image_url": "https://fragment.com/file/gifts/" + slug + "/thumb.webp", "kind": "unique"
            })
        items.sort(key=lambda x: (x["market_price_gram"], x["name"]))
        if items:
            _market_gifts_cache.update({"at": now, "items": items})
        return [dict(x) for x in items]
    except Exception as exc:
        print(f"[market gifts] refresh failed: {exc}")
        if _market_gifts_cache["items"]:
            return [dict(x) for x in _market_gifts_cache["items"]]
        raise HTTPException(503, "Не удалось загрузить рыночные цены подарков. Попробуй позже")


@app.get("/api/gift-catalog")
async def api_gift_catalog():
    # Load both public gift sources on demand; Mini App startup does not wait for them.
    try:
        await asyncio.wait_for(
            asyncio.gather(
                get_telegram_regular_gifts(),
                get_market_unique_gifts(),
                return_exceptions=True
            ),
            timeout=13
        )
    except asyncio.TimeoutError:
        pass

    regular_gifts = [dict(x) for x in _telegram_gifts_cache["items"]]
    unique_gifts = [dict(x) for x in _market_gifts_cache["items"]]
    for gift in regular_gifts:
        file_id = gift.get("image_file_id")
        if file_id:
            gift["image_url"] = "/api/telegram-gift-image?file_id=" + urllib.parse.quote(file_id, safe="")
    if not regular_gifts and not unique_gifts:
        raise HTTPException(503, "Каталог подарков пока недоступен. Попробуй ещё раз")
    return {"regular_gifts": regular_gifts, "unique_gifts": unique_gifts}


# === Auth helpers ===

def validate_init_data(init_data: str) -> dict:
    """Валидация Telegram WebApp initData"""
    if not init_data:
        raise HTTPException(401, "No initData")
    
    try:
        parsed = dict(parse_qsl(init_data, keep_blank_values=True))
        received_hash = parsed.pop("hash", None)
        if not received_hash:
            raise HTTPException(401, "No hash")
        
        data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(parsed.items()))
        
        secret_key = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
        calculated_hash = hmac.new(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()
        
        if not hmac.compare_digest(calculated_hash, received_hash):
            raise HTTPException(401, "Invalid Telegram signature")
        import time
        now = int(time.time())
        auth_date = int(parsed.get("auth_date", "0") or 0)
        if auth_date <= 0 or auth_date > now + 30 or now - auth_date > 86400:
            raise HTTPException(401, "Telegram session expired")
        user = json.loads(parsed.get("user", "{}"))
        return user
    except Exception as e:
        raise HTTPException(401, f"Invalid initData: {str(e)}")

def get_user_from_init(init_data: str) -> dict:
    user = validate_init_data(init_data)
    if not user.get("id"):
        raise HTTPException(401, "No user id")
    return user

# === API Endpoints ===

@app.on_event("startup")
async def startup():
    await init_db()
    # Apply the recalculated built-in case prices once. Later admin price edits remain intact.
    db = await get_db()
    try:
        async with db.execute("SELECT value FROM settings WHERE key = 'builtin_case_prices_v2_applied'") as cur:
            price_migration = await cur.fetchone()
        if not price_migration:
            for case_id, price in (("marriage", "3.13"), ("egg", "1.62"), ("spider", "3.13"), ("pepe", "3.13")):
                await db.execute(
                    "INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                    ("case_price:" + case_id, price)
                )
            await db.execute(
                "INSERT INTO settings(key,value) VALUES('builtin_case_prices_v2_applied','1')"
            )
            await db.commit()
        async with db.execute("SELECT value FROM settings WHERE key = 'starter_case_prices_v3_applied'") as cur:
            starter_price_migration = await cur.fetchone()
        if not starter_price_migration:
            for case_id, price in (("marriage", "0.90"), ("egg", "0.55"), ("spider", "1.62"), ("pepe", "1.62"), ("gift_mix", "0.90")):
                await db.execute(
                    "INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                    ("case_price:" + case_id, price)
                )
            await db.execute(
                "INSERT INTO settings(key,value) VALUES('starter_case_prices_v3_applied','1')"
            )
            await db.commit()
        async with db.execute("SELECT value FROM settings WHERE key = 'unique_hunt_price_v1_applied'") as cur:
            unique_price_migration = await cur.fetchone()
        if not unique_price_migration:
            await db.execute(
                "INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                ("case_price:unique_hunt", "24.1")
            )
            await db.execute(
                "INSERT INTO settings(key,value) VALUES('unique_hunt_price_v1_applied','1')"
            )
            await db.commit()
    finally:
        await db.close()
    db = await get_db()
    await db.execute("""CREATE TABLE IF NOT EXISTS upgrade_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        mode TEXT NOT NULL,
        won INTEGER NOT NULL,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )""")
    await db.execute("""CREATE TABLE IF NOT EXISTS online_sessions (
        user_id INTEGER PRIMARY KEY,
        seen_at TEXT NOT NULL
    )""")
    await db.commit()
    await db.close()
    # Бот в фоне; ошибки polling не роняют веб-сервис
    async def _run_bot():
        try:
            await start_bot()
        except Exception as e:
            print(f"[bot] stopped/error: {e}")
    asyncio.create_task(_run_bot())

@app.get("/api/health")
async def health():
    return {"status": "ok", "service": "TonGift"}


@app.get("/api/telegram-gift-image")
async def api_telegram_gift_image(file_id: str):
    if not BOT_TOKEN or not file_id or len(file_id) > 1024:
        raise HTTPException(404, "Gift image not found")
    def _download():
        api_url = f"https://api.telegram.org/bot{BOT_TOKEN}/getFile?file_id={urllib.parse.quote(file_id, safe='')}"
        req = urllib.request.Request(api_url, headers={"User-Agent": "TonGift/1.0"})
        with urllib.request.urlopen(req, timeout=12) as response:
            info = json.loads(response.read().decode("utf-8"))
        if not info.get("ok") or not info.get("result", {}).get("file_path"):
            raise ValueError("Telegram file unavailable")
        file_url = f"https://api.telegram.org/file/bot{BOT_TOKEN}/{info['result']['file_path']}"
        req = urllib.request.Request(file_url, headers={"User-Agent": "TonGift/1.0"})
        with urllib.request.urlopen(req, timeout=12) as response:
            return response.read(), response.headers.get("Content-Type", "image/webp")
    try:
        body, media_type = await asyncio.to_thread(_download)
        return Response(content=body, media_type=media_type, headers={"Cache-Control": "no-cache, no-store, must-revalidate"})
    except Exception as exc:
        print(f"[gift image] load failed: {exc}")
        raise HTTPException(404, "Gift image unavailable")

@app.post("/api/user")
async def api_get_user(data: InitData):
    tg_user = get_user_from_init(data.initData)
    is_admin = tg_user["id"] in ADMIN_IDS
    user = await get_or_create_user(
        user_id=tg_user["id"],
        username=tg_user.get("username"),
        first_name=tg_user.get("first_name"),
        last_name=tg_user.get("last_name"),
        is_admin=is_admin
    )
    return {
        "user_id": user["user_id"],
        "username": user["username"],
        "first_name": user["first_name"],
        "balance": user["balance"],
        "stars_balance": gram_to_stars(user.get("balance") or 0),
        "preferred_currency": user.get("preferred_currency") or "GRAM",
        "wallet_address": user["wallet_address"],
        "wallet_linked": bool(user["wallet_linked"]),
        "bonus_claimed": bool(user["bonus_claimed"]),
        "is_admin": bool(user["is_admin"]) or is_admin,
    }

@app.get("/api/currency-config")
async def api_currency_config():
    """Read-only currency metadata; no balance conversion occurs here."""
    return {
        "currencies": CURRENCY_RULES,
        "stars_per_gram": STARS_PER_GRAM,
        "rate_is_display_only": True,
    }

@app.post("/api/currency-preference")
async def api_currency_preference(data: CurrencyPreferenceRequest):
    tg_user = get_user_from_init(data.initData)
    currency = str(data.currency or "").strip().upper()
    if currency not in SUPPORTED_CURRENCIES:
        raise HTTPException(400, "Неизвестная валюта")
    db = await get_db()
    try:
        cur = await db.execute(
            "UPDATE users SET preferred_currency=?, updated_at=CURRENT_TIMESTAMP WHERE user_id=?",
            (currency, tg_user["id"]),
        )
        if cur.rowcount != 1:
            raise HTTPException(404, "Пользователь не найден")
        await db.commit()
        return {"success": True, "preferred_currency": currency}
    finally:
        await db.close()

@app.get("/api/cases")
async def api_cases():
    cases = get_all_cases()
    db = await get_db()
    for case in cases:
        async with db.execute("SELECT value FROM settings WHERE key = ?", ("case_price:" + str(case["id"]),)) as cur:
            row = await cur.fetchone()
        if row and case["id"] != "free":
            try: case["price"] = float(row["value"])
            except (TypeError, ValueError): pass
        if case["id"] == "free":
            case["price"] = 0
        case["price_gram"] = float(case.get("price") or 0)
        case["price_stars"] = gram_to_stars(case["price_gram"])
        for item in case.get("items", []):
            stars_value = item.get("price_stars") or item.get("value_stars")
            gram_value = item.get("market_price_gram") or item.get("value_gram")
            if stars_value is not None:
                item["value_stars"] = int(round(float(stars_value)))
                item["value_gram"] = float(stars_to_gram(item["value_stars"]))
            elif gram_value is not None:
                item["value_gram"] = float(gram_value)
                item["value_stars"] = gram_to_stars(gram_value)
    async with db.execute("SELECT value FROM settings WHERE key LIKE 'custom_case:%' ORDER BY key") as cur:
        custom_rows = await cur.fetchall()
    for row in custom_rows:
        try:
            custom_case = json.loads(row["value"])
            async with db.execute("SELECT value FROM settings WHERE key = ?", ("case_price:" + str(custom_case["id"]),)) as cur:
                override = await cur.fetchone()
            if override:
                custom_case["price"] = float(override["value"])
            custom_case["price_gram"] = float(custom_case.get("price_gram", custom_case.get("price", 0)) or 0)
            custom_case["price"] = custom_case["price_gram"]
            custom_case["price_stars"] = gram_to_stars(custom_case["price_gram"])
            for item in custom_case.get("items", []):
                stars_value = item.get("price_stars") or item.get("value_stars")
                gram_value = item.get("market_price_gram") or item.get("value_gram")
                if stars_value is not None:
                    item["value_stars"] = int(round(float(stars_value)))
                    item["value_gram"] = float(stars_to_gram(item["value_stars"]))
                elif gram_value is not None:
                    item["value_gram"] = float(gram_value)
                    item["value_stars"] = gram_to_stars(gram_value)
            cases.append(custom_case)
        except (ValueError, TypeError, KeyError):
            continue
    await db.close()
    # Never block the main Mini App startup on external gift catalog APIs.
    schedule_catalog_refresh("telegram", get_telegram_regular_gifts)
    schedule_catalog_refresh("market", get_market_unique_gifts)
    # Give the first case catalogue request a chance to include NFT previews.
    market_refresh = _catalog_refresh_tasks.get("market")
    if market_refresh and not market_refresh.done():
        try:
            await asyncio.wait_for(asyncio.shield(market_refresh), timeout=12)
        except (asyncio.TimeoutError, Exception):
            pass
    regular_gifts = [dict(x) for x in _telegram_gifts_cache["items"]]
    unique_gifts = [dict(x) for x in _market_gifts_cache["items"]]
    # Unique Hunt is deliberately capped: its displayed maximum floor is below
    # the 24.1 GRAM case price, avoiding ultra-expensive outlier NFTs.
    # Keep a little under half of the eligible NFT catalogue, trimming just over half.
    eligible_unique_gifts = [
        gift for gift in unique_gifts
        if 0 < float(gift.get("market_price_gram") or 0) <= 24.0
    ]
    eligible_unique_gifts.sort(key=lambda gift: float(gift.get("market_price_gram") or 0))
    keep_unique_count = max(1, int(len(eligible_unique_gifts) * 0.45)) if eligible_unique_gifts else 0
    selected_unique_gifts = eligible_unique_gifts[:keep_unique_count]
    unique_hunt_items = [
        {**gift, "rarity": "epic", "rarity_name": "Уникальный подарок",
         "color": RARITIES["epic"]["color"], "kind": "unique",
         "value_gram": float(gift.get("market_price_gram") or 0),
         "value_stars": float(gift.get("value_stars") or gift.get("price_stars") or 0)}
        for gift in selected_unique_gifts
    ] + [
        {**gift, "rarity": "common", "rarity_name": "Обычный подарок",
         "color": RARITIES["common"]["color"], "kind": "regular",
         "value_stars": float(gift.get("price_stars") or 0),
         "value_gram": float(stars_to_gram(gift.get("price_stars") or 0)),
         "image_url": ("/api/telegram-gift-image?file_id=" + urllib.parse.quote(gift["image_file_id"], safe="")) if gift.get("image_file_id") else None}
        for gift in regular_gifts
        if 0 < float(gift.get("price_stars") or 0) <= gram_to_stars(24.0)
    ]
    max_regular_stars = gram_to_stars(3.13)
    gift_mix_items = [
        {**gift, "rarity": "common", "rarity_name": "Обычный подарок",
         "color": RARITIES["common"]["color"],
         "value_stars": float(gift.get("price_stars") or 0),
         "value_gram": float(stars_to_gram(gift.get("price_stars") or 0)),
         "image_url": ("/api/telegram-gift-image?file_id=" + urllib.parse.quote(gift["image_file_id"], safe="")) if gift.get("image_file_id") else None}
        for gift in regular_gifts
        if 0 < float(gift.get("price_stars") or 0) <= max_regular_stars
    ]
    for case in cases:
        if case.get("id") == "unique_hunt":
            case["items"] = [dict(item) for item in unique_hunt_items]
        elif case.get("id") == "gift_mix":
            case["items"] = [dict(item) for item in gift_mix_items]
        if case.get("id") in ("unique_hunt", "gift_mix") and case["items"]:
            per_item_chance = 100.0 / len(case["items"])
            for item in case["items"]:
                item["chance_percent"] = round(per_item_chance, 4)
    def normalize_gift_emoji(value):
        value = str(value or "").strip()
        return re.sub(r"[\ufe0e\ufe0f]", "", value.split()[0] if value else "")
    image_by_emoji = {normalize_gift_emoji(g.get("name")): g.get("image_file_id") for g in regular_gifts if g.get("image_file_id")}
    image_by_id = {str(g.get("id") or ""): g.get("image_file_id") for g in regular_gifts if g.get("image_file_id")}
    for gift in regular_gifts:
        if gift.get("image_file_id"):
            gift["image_url"] = "/api/telegram-gift-image?file_id=" + urllib.parse.quote(gift["image_file_id"], safe="")
    for case in cases:
        case["items"] = [
            item for item in case.get("items", [])
            if str(item.get("id") or "") != "c1"
            and not str(item.get("name") or "").strip().startswith("❤️")
        ]
        for item in case.get("items", []):
            file_id = image_by_id.get(str(item.get("id") or ""))
            if not file_id:
                emoji = normalize_gift_emoji(item.get("name"))
                file_id = image_by_emoji.get(emoji)
            if file_id:
                item["image_url"] = "/api/telegram-gift-image?file_id=" + urllib.parse.quote(file_id, safe="")
    return {
        "cases": cases,
        "rarities": get_rarity_info(),
        "regular_gifts": regular_gifts,
        "unique_gifts": unique_gifts
    }

@app.post("/api/free-case-progress")
async def api_free_case_progress(data: InitData):
    tg_user = get_user_from_init(data.initData)
    db = await get_db()
    try:
        async with db.execute("SELECT COUNT(DISTINCT r.referred_id) AS n FROM referrals r WHERE r.referrer_id=? AND EXISTS (SELECT 1 FROM opens o WHERE o.user_id=r.referred_id AND o.case_id='free')", (tg_user["id"],)) as cur:
            qualified = int((await cur.fetchone())["n"] or 0)
        async with db.execute("SELECT COUNT(*) AS n FROM opens WHERE user_id=? AND case_id='free'", (tg_user["id"],)) as cur:
            opened = int((await cur.fetchone())["n"] or 0)
        return {"opened": opened, "qualified_referrals": qualified, "unlocked": 1 + qualified // 3, "next_referrals": (3 - qualified % 3) % 3, "can_open": opened < 1 + qualified // 3}
    finally:
        await db.close()


@app.post("/api/open")
async def api_open_case(data: OpenCaseRequest):
    currency = str(data.currency or "GRAM").strip().upper()
    if currency not in SUPPORTED_CURRENCIES:
        raise HTTPException(400, "Неизвестная валюта")
    tg_user = get_user_from_init(data.initData)
    quantity = int(data.quantity)
    if quantity < 1 or quantity > 5:
        raise HTTPException(400, "Можно открыть от 1 до 5 кейсов за раз")
    case = get_case(data.case_id)
    unique_hunt_items = []
    gift_mix_items = []
    if str(data.case_id) == "gift_mix":
        try:
            regular_catalog = await get_telegram_regular_gifts()
        except HTTPException:
            regular_catalog = [dict(x) for x in _telegram_gifts_cache["items"]]
        max_regular_stars = gram_to_stars(float(case.get("price", 3.13))) if case else gram_to_stars(3.13)
        gift_mix_items = [
            {**gift, "rarity": "common", "rarity_name": "Обычный подарок",
             "color": RARITIES["common"]["color"],
             "value_stars": float(gift.get("price_stars") or 0),
             "value_gram": float(stars_to_gram(gift.get("price_stars") or 0)),
             "image_url": ("/api/telegram-gift-image?file_id=" + urllib.parse.quote(gift["image_file_id"], safe="")) if gift.get("image_file_id") else None}
            for gift in regular_catalog
            if 0 < float(gift.get("price_stars") or 0) <= max_regular_stars
        ]
        if not gift_mix_items:
            raise HTTPException(503, "Каталог обычных подарков Telegram пока недоступен")
    if str(data.case_id) == "unique_hunt":
        try:
            market_catalog = await get_market_unique_gifts()
        except HTTPException:
            market_catalog = [dict(x) for x in _market_gifts_cache["items"]]
        try:
            regular_catalog = await get_telegram_regular_gifts()
        except HTTPException:
            regular_catalog = [dict(x) for x in _telegram_gifts_cache["items"]]
        unique_hunt_items = [
            {**gift, "rarity": "epic", "rarity_name": "Уникальный подарок",
             "color": RARITIES["epic"]["color"], "kind": "unique",
             "value_gram": float(gift.get("market_price_gram") or 0),
             "value_stars": float(gift.get("value_stars") or gift.get("price_stars") or 0)}
            for gift in market_catalog
            if 0 < float(gift.get("market_price_gram") or 0) <= 24.0
        ] + [
            {**gift, "rarity": "common", "rarity_name": "Обычный подарок",
             "color": RARITIES["common"]["color"], "kind": "regular",
             "value_stars": float(gift.get("price_stars") or 0),
             "value_gram": float(stars_to_gram(gift.get("price_stars") or 0)),
             "image_url": ("/api/telegram-gift-image?file_id=" + urllib.parse.quote(gift["image_file_id"], safe="")) if gift.get("image_file_id") else None}
            for gift in regular_catalog
            if 0 < float(gift.get("price_stars") or 0) <= gram_to_stars(24.0)
        ]
        if not unique_hunt_items:
            raise HTTPException(503, "NFT-каталог временно недоступен. Попробуй немного позже")
    db = await get_db()
    try:
        await db.execute("BEGIN IMMEDIATE")
        if not case:
            async with db.execute("SELECT value FROM settings WHERE key = ?", ("custom_case:" + str(data.case_id),)) as cur:
                custom_row = await cur.fetchone()
            if custom_row:
                case = json.loads(custom_row["value"])
                case["items"] = [
                    item for item in case.get("items", [])
                    if str(item.get("id") or "") != "c1"
                    and not str(item.get("name") or "").strip().startswith("❤️")
                ]
        if not case:
            raise HTTPException(404, "Case not found")
        if str(data.case_id) == "free":
            if quantity != 1:
                raise HTTPException(400, "Бесплатный кейс можно открывать только x1")
            async with db.execute("SELECT COUNT(DISTINCT r.referred_id) AS n FROM referrals r WHERE r.referrer_id=? AND EXISTS (SELECT 1 FROM opens o WHERE o.user_id=r.referred_id AND o.case_id='free')", (tg_user["id"],)) as cur:
                qualified = int((await cur.fetchone())["n"] or 0)
            async with db.execute("SELECT COUNT(*) AS n FROM opens WHERE user_id=? AND case_id='free'", (tg_user["id"],)) as cur:
                opened = int((await cur.fetchone())["n"] or 0)
            if opened >= 1 + qualified // 3:
                remaining = 3 - qualified % 3
                raise HTTPException(403, "Чтобы открыть бесплатный кейс снова, пригласи ещё {} человек{} по своей ссылке и дождись, пока каждый откроет бесплатный кейс".format(remaining, "" if remaining == 1 else "а"))
        async with db.execute("SELECT balance, stars_balance FROM users WHERE user_id = ?", (tg_user["id"],)) as cur:
            user = await cur.fetchone()
        if not user:
            raise HTTPException(404, "User not found")
        async with db.execute("SELECT value FROM settings WHERE key = ?", ("case_price:" + str(case["id"]),)) as cur:
            price_row = await cur.fetchone()
        price_gram = 0.0 if str(case["id"]) == "free" else (float(price_row["value"]) if price_row else float(case.get("price_gram", case["price"])))
        price_stars = gram_to_stars(price_gram)
        price = price_gram if currency == "GRAM" else price_stars
        total = round(price * quantity, 2)
        total_gram = round(price_gram * quantity, 2)
        available_gram = float(user["balance"] or 0)
        available = available_gram if currency == "GRAM" else gram_to_stars(available_gram)
        # Compare at the currency's supported precision so an exact balance
        # (for example 0.90 GRAM for a 0.90 GRAM case) is not rejected
        # because of floating-point representation noise.
        if round(available, 2) + 1e-8 < round(total, 2):
            raise HTTPException(400, "Недостаточно {} для выбранного количества".format(currency))
        results = []
        for open_index in range(quantity):
            if str(data.case_id).startswith("custom_"):
                custom_pool = case["items"]
                if quantity > 1 and open_index > 0:
                    safe_pool = [item for item in custom_pool
                                 if float(stars_to_gram(item.get("price_stars") or 0)) <= float(price_gram)]
                    if safe_pool:
                        custom_pool = safe_pool
                chosen = random.choice(custom_pool)
                rarity = chosen.get("rarity", "common")
                rarity_info = RARITIES.get(rarity, RARITIES["common"])
                result = {
                    "id": chosen["id"], "name": chosen["name"], "rarity": rarity,
                    "rarity_name": rarity_info["name"], "color": rarity_info["color"],
                    "value": rarity_info.get("value", 0), "case_id": data.case_id,
                    "case_name": case["name"], "price_stars": chosen.get("price_stars")
                }
            elif str(data.case_id) == "gift_mix":
                gift_pool = gift_mix_items
                if quantity > 1 and open_index > 0:
                    safe_pool = [item for item in gift_pool
                                 if float(item.get("value_gram") or 0) <= float(price_gram)]
                    if safe_pool:
                        gift_pool = safe_pool
                chosen = random.choice(gift_pool)
                result = {
                    **chosen,
                    "id": chosen["id"], "name": chosen["name"],
                    "rarity": "common", "rarity_name": "Обычный подарок",
                    "color": RARITIES["common"]["color"],
                    "value": chosen.get("value_stars", 0),
                    "case_id": data.case_id, "case_name": case["name"],
                    "kind": "regular",
                    "price_stars": chosen.get("price_stars"),
                    "value_stars": chosen.get("value_stars"),
                    "value_gram": chosen.get("value_gram"),
                    "image_url": chosen.get("image_url"),
                    "telegram_gift_id": chosen.get("telegram_gift_id")
                }
            elif str(data.case_id) == "unique_hunt":
                unique_pool = unique_hunt_items
                if quantity > 1 and open_index > 0:
                    safe_pool = [item for item in unique_pool
                                 if float(item.get("market_price_gram") or item.get("value_gram") or 0) <= float(price_gram)]
                    if safe_pool:
                        unique_pool = safe_pool
                chosen = random.choice(unique_pool)
                result = {
                    **chosen,
                    "id": chosen["id"], "slug": chosen.get("slug"),
                    "name": chosen["name"], "rarity": "epic",
                    "rarity_name": "Уникальный подарок",
                    "color": RARITIES["epic"]["color"],
                    "value": chosen.get("value_stars", 0),
                    "case_id": data.case_id, "case_name": case["name"],
                    "kind": chosen.get("kind", "unique"),
                    "price_stars": chosen.get("price_stars") or chosen.get("value_stars"),
                    "value_stars": chosen.get("value_stars") or chosen.get("price_stars"),
                    "value_gram": chosen.get("market_price_gram") or chosen.get("value_gram"),
                    "market_price_gram": chosen.get("market_price_gram"),
                    "image_url": chosen.get("image_url"),
                    "telegram_gift_id": chosen.get("telegram_gift_id"),
                    "price_source": chosen.get("price_source"),
                    "price_date": chosen.get("price_date")
                }
            else:
                result = open_case(data.case_id, safe_only=(quantity > 1 and open_index > 0))
            if not result:
                raise HTTPException(500, "Ошибка открытия кейса")
            # Enrich the actual winning item with the same image metadata used by
            # the gift picker and case-prize preview. The open_case() result can
            # contain only id/name, so the client otherwise cannot resolve a
            # Fragment thumbnail for a unique gift.
            result = dict(result)
            result_id = str(result.get("id") or result.get("item_id") or "")
            if result.get("kind") == "balance":
                results.append(result)
                continue
            if result_id.startswith("market:"):
                slug = result_id.split(":", 1)[1]
                result["slug"] = slug
                result["kind"] = "unique"
                market_gift = next((g for g in await get_market_unique_gifts()
                                    if str(g.get("id") or "") == result_id
                                    or str(g.get("slug") or "") == slug), None)
                if market_gift:
                    result["image_url"] = market_gift.get("image_url")
            else:
                # The roulette and result screen need the real Telegram sticker
                # thumbnail too; /api/cases enriches only the case preview.
                regular_gifts = await get_telegram_regular_gifts()
                regular_id = result_id.removeprefix("telegram:")
                result_name = str(result.get("name") or "").strip()
                result_emoji = re.sub(r"[\ufe0e\ufe0f]", "", result_name.split()[0]) if result_name else ""
                regular_gift = next((g for g in regular_gifts
                                     if str(g.get("telegram_gift_id") or "") == regular_id
                                     or str(g.get("id") or "") == result_id
                                     or (result_emoji and re.sub(r"[\ufe0e\ufe0f]", "", str(g.get("name") or "").split()[0]) == result_emoji)
                                     or str(g.get("name") or "") == result_name), None)
                if regular_gift and regular_gift.get("image_file_id"):
                    result["image_url"] = "/api/telegram-gift-image?file_id=" + urllib.parse.quote(
                        regular_gift["image_file_id"], safe=""
                    )
            results.append(result)
        await db.execute(
            "UPDATE users SET balance = balance - ?, updated_at = CURRENT_TIMESTAMP WHERE user_id = ?",
            (total_gram, tg_user["id"])
        )
        await db.execute(
            "INSERT INTO transactions(user_id,amount,description,currency) VALUES(?,?,?,?)",
            (tg_user["id"], -total, "Открытие кейса «{}» ×{}".format(case["name"], quantity), currency)
        )
        for result in results:
            gram_reward = float(result.get("gram_amount") or 0) if result.get("kind") == "balance" else 0
            if gram_reward > 0:
                reward = gram_reward if currency == "GRAM" else gram_to_stars(gram_reward)
                await db.execute(
                    "UPDATE users SET balance = balance + ?, updated_at = CURRENT_TIMESTAMP WHERE user_id = ?",
                    (gram_reward, tg_user["id"])
                )
                await db.execute(
                    "INSERT INTO transactions(user_id,amount,description,currency) VALUES(?,?,?,?)",
                    (tg_user["id"], reward, "Выигрыш в кейсе «{}»: {}".format(case["name"], result["name"]), currency)
                )
            else:
                await db.execute(
                    "INSERT INTO inventory (user_id,item_id,item_name,rarity,price_stars,case_id) VALUES (?,?,?,?,?,?)",
                    (tg_user["id"], result["id"], result["name"], result["rarity"], result.get("price_stars"), data.case_id)
                )
            await db.execute(
                "INSERT INTO opens (user_id,case_id,item_id,item_name,rarity,cost) VALUES (?,?,?,?,?,?)",
                (tg_user["id"], data.case_id, result["id"], result["name"], result["rarity"], price)
            )
        await db.commit()
        async with db.execute("SELECT balance, stars_balance FROM users WHERE user_id = ?", (tg_user["id"],)) as cur:
            updated_user = await cur.fetchone()
        balance_stars = gram_to_stars(updated_user["balance"] or 0)
        new_balance = updated_user["balance"] if currency == "GRAM" else balance_stars
        inventory_items = await get_inventory(tg_user["id"])
        return {"success": True, "item": results[-1], "items": results, "inventory": inventory_items, "new_balance": new_balance, "balance_gram": updated_user["balance"], "balance_stars": balance_stars, "currency": currency, "case_price": price, "total_cost": total}
    except HTTPException:
        await db.rollback()
        raise
    except Exception:
        await db.rollback()
        raise
    finally:
        await db.close()

@app.post("/api/link-wallet")
async def api_link_wallet(data: LinkWalletRequest):
    tg_user = get_user_from_init(data.initData)
    user = await get_user(tg_user["id"])
    if not user:
        raise HTTPException(404, "User not found")
    
    address = (data.address or "").strip()
    # Accept only TON friendly (base64url) or raw workchain:hex addresses.
    if not re.fullmatch(r"(?:-?\d+:[0-9a-fA-F]{64}|[A-Za-z0-9_-]{46,50})", address):
        raise HTTPException(400, "Некорректный TON-адрес")
    
    bonus_given = await set_wallet(tg_user["id"], address)
    updated = await get_user(tg_user["id"])
    
    return {
        "success": True,
        "bonus_given": bonus_given,
        "bonus_amount": 10 if bonus_given else 0,
        "new_balance": updated["balance"],
        "wallet_address": address
    }

@app.post("/api/inventory")
async def api_inventory(data: InitData):
    tg_user = get_user_from_init(data.initData)
    items = await get_inventory(tg_user["id"])
    # Preserve Fragment unique-gift identity and artwork in the inventory response.
    # Unique gift IDs are stored as market:<slug> when awarded by an upgrade.
    for item in items:
        item_id = str(item.get("item_id") or "")
        if item_id.startswith("market:"):
            slug = item_id.split(":", 1)[1]
            item["kind"] = "unique"
            item["rarity"] = "epic"
            item["image_url"] = "https://fragment.com/file/gifts/" + urllib.parse.quote(slug, safe="") + "/thumb.webp"
    return {"items": items}

@app.post("/api/inventory/sell")
async def api_inventory_sell(data: InventorySellRequest):
    tg_user = get_user_from_init(data.initData)
    db = await get_db()
    try:
        await db.execute("BEGIN IMMEDIATE")
        async with db.execute("SELECT * FROM inventory WHERE id=? AND user_id=?", (data.inv_id, tg_user["id"])) as cur:
            item = await cur.fetchone()
        if not item:
            raise HTTPException(404, "Подарок не найден в инвентаре")
        stars_value = float(item["price_stars"] or 0)
        if stars_value <= 0:
            raise HTTPException(400, "Для этого подарка пока не указана цена")
        payout = round(stars_value / STARS_PER_GRAM, 2)
        cur = await db.execute("DELETE FROM inventory WHERE id=? AND user_id=?", (data.inv_id, tg_user["id"]))
        if cur.rowcount != 1:
            raise HTTPException(409, "Подарок уже продан или использован")
        await db.execute("UPDATE users SET balance=balance+?, updated_at=CURRENT_TIMESTAMP WHERE user_id=?", (payout, tg_user["id"]))
        await db.execute("INSERT INTO transactions(user_id,amount,description) VALUES(?,?,?)", (tg_user["id"], payout, f"Продажа подарка «{item['item_name']}»"))
        async with db.execute("SELECT balance FROM users WHERE user_id=?", (tg_user["id"],)) as cur:
            new_balance = (await cur.fetchone())["balance"]
        await db.commit()
        return {"success": True, "payout": payout, "new_balance": new_balance, "item_name": item["item_name"]}
    except HTTPException:
        await db.rollback()
        raise
    except Exception:
        await db.rollback()
        raise
    finally:
        await db.close()

@app.post("/api/presence")
async def api_presence(data: InitData):
    tg_user = get_user_from_init(data.initData)
    db = await get_db()
    await db.execute("CREATE TABLE IF NOT EXISTS online_sessions (user_id INTEGER PRIMARY KEY, seen_at TEXT NOT NULL)")
    await db.execute("INSERT INTO online_sessions(user_id,seen_at) VALUES(?,CURRENT_TIMESTAMP) ON CONFLICT(user_id) DO UPDATE SET seen_at=CURRENT_TIMESTAMP", (tg_user["id"],))
    await db.commit()
    await db.close()
    return {"success": True}

@app.post("/api/admin/set-case-price")
async def api_admin_set_case_price(data: AdminCasePriceRequest):
    tg_user = get_user_from_init(data.initData)
    if tg_user["id"] not in ADMIN_IDS: raise HTTPException(403, "Forbidden")
    db = await get_db()
    exists = bool(get_case(data.case_id))
    if not exists:
        async with db.execute("SELECT 1 FROM settings WHERE key = ?", ("custom_case:" + data.case_id,)) as cur:
            exists = await cur.fetchone() is not None
    if not exists:
        await db.close()
        raise HTTPException(404, "Case not found")
    if not (0.01 <= data.price <= 1000000):
        await db.close()
        raise HTTPException(400, "Цена должна быть от 0.01 до 1000000 GRAM")
    await db.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", ("case_price:" + data.case_id, str(round(data.price, 2))))
    await db.commit(); await db.close()
    return {"success": True, "case_id": data.case_id, "price": round(data.price,2)}

@app.post("/api/admin/create-case")
async def api_admin_create_case(data: AdminCreateCaseRequest):
    tg_user = get_user_from_init(data.initData)
    if tg_user["id"] not in ADMIN_IDS:
        raise HTTPException(403, "Forbidden")
    case_id = data.case_id.strip().lower()
    if not case_id.startswith("custom_") or len(case_id) > 40 or not all(ch.isalnum() or ch == "_" for ch in case_id):
        raise HTTPException(400, "ID кейса должен начинаться с custom_ и содержать только латинские буквы, цифры и _")
    if get_case(case_id):
        raise HTTPException(400, "Такой ID уже занят")
    if len(data.name.strip()) < 2 or len(data.name) > 40:
        raise HTTPException(400, "Название должно быть от 2 до 40 символов")
    if not (0.01 <= data.price <= 1000000):
        raise HTTPException(400, "Цена должна быть от 0.01 до 1000000 GRAM")
    selected = list(dict.fromkeys(data.gift_ids or []))
    if len(selected) < 2 or len(selected) > 100:
        raise HTTPException(400, "Выбери от 2 до 100 подарков")
    regular = await get_telegram_regular_gifts()
    unique = await get_market_unique_gifts()
    catalog = {str(g["id"]): g for g in regular + unique}
    missing = [gift_id for gift_id in selected if gift_id not in catalog]
    if missing:
        raise HTTPException(400, "Некоторые подарки больше недоступны в каталоге. Обнови страницу.")
    items = []
    for gift_id in selected:
        gift = catalog[gift_id]
        item = {"id": gift["id"], "name": gift["name"], "rarity": "epic" if gift.get("kind") == "unique" else "common", "price_stars": gift.get("price_stars")}
        stars_value = gift.get("price_stars") or gift.get("value_stars")
        gram_value = gift.get("market_price_gram") or gift.get("value_gram")
        if stars_value is not None:
            item["value_stars"] = int(round(float(stars_value)))
            item["value_gram"] = float(stars_to_gram(item["value_stars"]))
        elif gram_value is not None:
            item["value_gram"] = float(gram_value)
            item["value_stars"] = gram_to_stars(gram_value)
        if gift.get("market_price_gram") is not None:
            item["market_price_gram"] = gift["market_price_gram"]
        items.append(item)
    gram_price = round(data.price, 2)
    custom_case = {"id": case_id, "name": data.name.strip(), "description": data.description[:100], "price": gram_price, "price_gram": gram_price, "price_stars": gram_to_stars(gram_price), "image": data.image[:8] or "🎁", "items": items}
    db = await get_db()
    await db.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", ("custom_case:" + case_id, json.dumps(custom_case, ensure_ascii=False)))
    await db.commit()
    await db.close()
    return {"success": True, "case": custom_case}

@app.post("/api/admin/stats")
async def api_admin_stats(data: InitData):
    tg_user = get_user_from_init(data.initData)
    if tg_user["id"] not in ADMIN_IDS:
        raise HTTPException(403, "Forbidden")
    return await get_stats()

@app.post("/api/admin/users")
async def api_admin_users(data: InitData):
    tg_user = get_user_from_init(data.initData)
    if tg_user["id"] not in ADMIN_IDS:
        raise HTTPException(403, "Forbidden")
    return {"users": await get_all_users(100)}

@app.post("/api/admin/set-balance")
async def api_admin_set_balance(data: AdminBalanceRequest):
    tg_user = get_user_from_init(data.initData)
    if tg_user["id"] not in ADMIN_IDS:
        raise HTTPException(403, "Forbidden")
    if data.balance < 0 or data.balance > 1000000000:
        raise HTTPException(400, "Баланс должен быть от 0 до 1000000000 GRAM")
    user = await get_user(data.user_id)
    if not user:
        raise HTTPException(404, "Пользователь не найден")
    old_balance = float(user.get("balance") or 0)
    await admin_set_balance(data.user_id, data.balance)
    delta = float(data.balance) - old_balance
    if delta:
        db = await get_db()
        await db.execute("INSERT INTO transactions(user_id,amount,description) VALUES(?,?,?)", (data.user_id, delta, "Изменение баланса администратором"))
        await db.commit()
        await db.close()
    return {"success": True, "user_id": data.user_id, "balance": data.balance}

@app.post("/api/daily")
async def api_daily(data: InitData):
    tg_user = get_user_from_init(data.initData)
    # Daily rewards must come from Telegram's current official gift catalogue,
    # never from a locally invented demo prize pool.
    gifts = await get_telegram_regular_gifts()
    if not gifts:
        raise HTTPException(503, "Каталог подарков Telegram пока недоступен")
    gift = random.choice(gifts)
    rarity = "common"
    rarity_info = RARITIES[rarity]
    result = {
        "id": gift["id"], "name": gift["name"], "rarity": rarity,
        "rarity_name": rarity_info["name"], "color": rarity_info["color"],
        "value": gift["price_stars"], "case_id": "daily",
        "case_name": "Подарок дня", "price_stars": gift["price_stars"]
    }
    db = await get_db()
    try:
        await db.execute("BEGIN IMMEDIATE")
        async with db.execute("SELECT last_daily FROM user_meta WHERE user_id=?", (tg_user["id"],)) as cur:
            meta = await cur.fetchone()
        if meta and meta["last_daily"] and str(meta["last_daily"])[:10] == date.today().isoformat():
            raise HTTPException(400, "Уже получено сегодня")
        await db.execute("INSERT INTO user_meta(user_id,last_daily,tasks_claimed) VALUES(?,?, '[]') ON CONFLICT(user_id) DO UPDATE SET last_daily=excluded.last_daily", (tg_user["id"], date.today().isoformat()))
        await db.execute("INSERT INTO inventory(user_id,item_id,item_name,rarity,price_stars,case_id) VALUES(?,?,?,?,?,?)", (tg_user["id"], result["id"], result["name"], result["rarity"], result.get("price_stars"), "daily"))
        await db.execute("INSERT INTO transactions(user_id,amount,description) VALUES(?,?,?)", (tg_user["id"], 0, f"Ежедневный подарок: {result['name']}"))
        await db.commit()
        return {"success": True, "item": result}
    except HTTPException:
        await db.rollback()
        raise
    except Exception:
        await db.rollback()
        raise
    finally:
        await db.close()

@app.post("/api/daily-status")
async def api_daily_status(data: InitData):
    tg_user = get_user_from_init(data.initData)
    available = await can_claim_daily(tg_user["id"])
    return {"available": available}

@app.post("/api/tasks")
async def api_tasks(data: InitData):
    tg_user = get_user_from_init(data.initData)
    meta = await get_user_meta(tg_user["id"])
    claimed = set(meta.get("tasks_claimed") or [])
    user = await get_user(tg_user["id"])
    db = await get_db()
    async with db.execute("SELECT COUNT(*) AS n FROM opens WHERE user_id = ?", (tg_user["id"],)) as c:
        opened_count = (await c.fetchone())["n"]
    await db.close()
    referrals_count = await get_referral_count(tg_user["id"])
    tasks = []
    for t in TASKS:
        done = (f"daily_visit:{date.today().isoformat()}" in claimed) if t["id"] == "daily_visit" else t["id"] in claimed
        available = True
        reason = ""
        if t["id"] == "open_3" and opened_count < 3:
            available = False
            reason = f"Открой ещё {3 - opened_count} кейса"
        elif t["id"] == "link_wallet" and not (user and user.get("wallet_linked")):
            available = False
            reason = "Сначала привяжи TON-кошелёк"
        elif t["id"] == "invite" and referrals_count < 1:
            available = False
            reason = "Пригласи друга по своей ссылке"
        tasks.append({**t, "claimed": done, "available": available, "reason": reason, **({"referrals": referrals_count} if t["id"] == "invite" else {})})
    return {"tasks": tasks}

@app.post("/api/claim-task")
async def api_claim_task(data: TaskClaimRequest):
    tg_user = get_user_from_init(data.initData)
    task = next((t for t in TASKS if t["id"] == data.task_id), None)
    if not task:
        raise HTTPException(404, "Задание не найдено")
    db = await get_db()
    try:
        await db.execute("BEGIN IMMEDIATE")
        async with db.execute("SELECT COUNT(*) AS n FROM opens WHERE user_id=?", (tg_user["id"],)) as c:
            opened_count = (await c.fetchone())["n"]
        async with db.execute("SELECT wallet_linked FROM users WHERE user_id=?", (tg_user["id"],)) as c:
            user = await c.fetchone()
        async with db.execute("SELECT COUNT(*) AS n FROM referrals WHERE referrer_id=?", (tg_user["id"],)) as c:
            referrals_count = (await c.fetchone())["n"]
        if task["id"] == "open_3" and opened_count < 3:
            raise HTTPException(400, "Сначала открой 3 кейса")
        if task["id"] == "link_wallet" and (not user or not user["wallet_linked"]):
            raise HTTPException(400, "Сначала привяжи TON-кошелёк")
        if task["id"] == "invite" and referrals_count < 1:
            raise HTTPException(400, "Сначала пригласи друга по своей ссылке")
        task_key = f"daily_visit:{date.today().isoformat()}" if data.task_id == "daily_visit" else data.task_id
        async with db.execute("SELECT tasks_claimed FROM user_meta WHERE user_id=?", (tg_user["id"],)) as c:
            meta = await c.fetchone()
        claimed = json.loads(meta["tasks_claimed"] or "[]") if meta else []
        if task_key in claimed:
            raise HTTPException(400, "Уже получено")
        claimed.append(task_key)
        await db.execute("INSERT INTO user_meta(user_id,tasks_claimed) VALUES(?,?) ON CONFLICT(user_id) DO UPDATE SET tasks_claimed=excluded.tasks_claimed", (tg_user["id"], json.dumps(claimed)))
        await db.execute("UPDATE users SET balance=balance+?, updated_at=CURRENT_TIMESTAMP WHERE user_id=?", (task["reward"], tg_user["id"]))
        await db.execute("INSERT INTO transactions(user_id,amount,description) VALUES(?,?,?)", (tg_user["id"], task["reward"], "Награда за задание: " + task["title"]))
        async with db.execute("SELECT balance FROM users WHERE user_id=?", (tg_user["id"],)) as c:
            new_bal = (await c.fetchone())["balance"]
        await db.commit()
        return {"success": True, "reward": task["reward"], "new_balance": new_bal}
    except HTTPException:
        await db.rollback()
        raise
    except Exception:
        await db.rollback()
        raise
    finally:
        await db.close()

@app.post("/api/upgrade")
async def api_upgrade(data: UpgradeRequest):
    tg_user = get_user_from_init(data.initData)
    item = await remove_inventory_item(tg_user["id"], data.inv_id)
    if not item:
        raise HTTPException(404, "Предмет не найден")
    cost = 20
    user = await get_user(tg_user["id"])
    if user["balance"] < cost:
        # return item
        await add_to_inventory(tg_user["id"], item["item_id"], item["item_name"], item["rarity"], item.get("case_id") or "upgrade", item.get("price_stars"))
        raise HTTPException(400, "Нужно 20 GRAM")
    await update_balance(tg_user["id"], -cost)
    rarity = item["rarity"]
    try:
        idx = RARITY_ORDER.index(rarity)
    except ValueError:
        idx = 0
    # 35% chance to upgrade one tier
    success = random.random() < 0.35 and idx < len(RARITY_ORDER) - 1
    if success:
        new_rarity = RARITY_ORDER[idx + 1]
        new_name = item["item_name"] + " ★"
        await add_to_inventory(tg_user["id"], item["item_id"] + "_up", new_name, new_rarity, "upgrade", item.get("price_stars"))
        info = RARITIES.get(new_rarity, {})
        return {
            "success": True,
            "upgraded": True,
            "item": {"name": new_name, "rarity": new_rarity, "rarity_name": info.get("name", new_rarity), "color": info.get("color", "#fff")},
            "new_balance": (await get_user(tg_user["id"]))["balance"]
        }
    else:
        # fail - item lost (classic upgrade risk) or keep - we'll keep at same for friendlier UX
        await add_to_inventory(tg_user["id"], item["item_id"], item["item_name"], item["rarity"], item.get("case_id") or "upgrade")
        return {
            "success": True,
            "upgraded": False,
            "item": {"name": item["item_name"], "rarity": item["rarity"]},
            "new_balance": (await get_user(tg_user["id"]))["balance"]
        }

@app.post("/api/upgrade_gift")
async def api_upgrade_gift(data: GiftUpgradeRequest):
    """Подарок на подарок: сервер выбирает цель и определяет результат."""
    tg_user = get_user_from_init(data.initData)
    allowed_multipliers = {1.5, 2.0, 3.0, 4.0, 8.0}
    multi = float(data.multi)
    if multi not in allowed_multipliers:
        raise HTTPException(400, "Недопустимый множитель")

    # Lock the inventory row and consume it in the same transaction as the result.
    db = await get_db()
    try:
        await db.execute("BEGIN IMMEDIATE")
        async with db.execute("SELECT * FROM inventory WHERE id=? AND user_id=?", (data.inv_id, tg_user["id"])) as cur:
            item = await cur.fetchone()
        if not item:
            raise HTTPException(404, "Подарок уже отсутствует в инвентаре")
        stake_value = float(item["price_stars"] or 0)
        if stake_value <= 0:
            raise HTTPException(400, "У этого подарка не задана цена в звёздах")
        # Use the warmed cache here; external catalog calls must not hold an upgrade request.
        regular_catalog = [dict(x) for x in _telegram_gifts_cache["items"]]
        unique_catalog = [dict(x) for x in _market_gifts_cache["items"]]
        if not regular_catalog and not unique_catalog:
            schedule_catalog_refresh("telegram", get_telegram_regular_gifts)
            schedule_catalog_refresh("market", get_market_unique_gifts)
            raise HTTPException(503, "Каталог подарков загружается. Подожди несколько секунд и попробуй снова")
        candidates = []
        for gift in regular_catalog:
            value = float(gift["price_stars"])
            if value >= stake_value * multi and value > stake_value:
                candidates.append({"id": gift["id"], "name": gift["name"], "rarity": "common", "rarity_name": "Подарок", "color": RARITIES["common"]["color"], "value": value, "price_stars": value, "case_id": "telegram", "kind": "regular"})
        for gift in unique_catalog:
            comparable_value = float(gift.get("price_stars") or gift.get("value_stars") or 0)
            if comparable_value < stake_value * multi:
                continue
            candidates.append({"id": gift["id"], "name": gift["name"], "rarity": "epic", "rarity_name": "Уникальный подарок", "color": RARITIES["epic"]["color"], "value": comparable_value, "price_stars": comparable_value, "case_id": "unique", "kind": "unique", "market_price_gram": gift["market_price_gram"], "price_source": gift["price_source"], "price_date": gift["price_date"]})
        if not candidates:
            raise HTTPException(400, "Для этой цены и множителя пока нет подходящей цели")
        candidates.sort(key=lambda gift: (0 if gift["kind"] == "regular" else 1, gift["price_stars"]))
        target = next((gift for gift in candidates if str(gift["id"]) == str(data.target_id)), None) if data.target_id else None
        if data.target_id and not target:
            raise HTTPException(400, "Выбранная цель недоступна для этой ставки")
        if not target:
            target = candidates[0]
        target_value = float(target.get("price_stars") or 0)
        if target_value <= 0:
            raise HTTPException(400, "Не удалось определить стоимость выбранного подарка")
        actual_multiplier = target_value / stake_value
        if actual_multiplier + 1e-9 < multi:
            raise HTTPException(400, "Цена цели ниже выбранного множителя")
        chance = min(95.0, 92.0 / actual_multiplier)
        target["actual_multiplier"] = round(actual_multiplier, 2)
        win = random.random() < chance / 100.0
        cur = await db.execute("DELETE FROM inventory WHERE id=? AND user_id=?", (data.inv_id, tg_user["id"]))
        if cur.rowcount != 1:
            raise HTTPException(409, "Не удалось забрать подарок. Обнови инвентарь")
        await db.execute("INSERT INTO upgrade_history(user_id,mode,won) VALUES(?,?,?)", (tg_user["id"], "gift", 1 if win else 0))
        await db.execute("INSERT INTO transactions(user_id,amount,description) VALUES(?,?,?)", (tg_user["id"], 0, ("Победа" if win else "Неудача") + " в апгрейде подарка: " + str(target["name"])))
        if win:
            await db.execute("INSERT INTO inventory(user_id,item_id,item_name,rarity,price_stars,case_id) VALUES(?,?,?,?,?,?)", (tg_user["id"], target["id"], target["name"], target["rarity"], target.get("price_stars"), "upgrade"))
        await db.commit()
    except HTTPException:
        await db.rollback()
        raise
    except Exception:
        await db.rollback()
        raise
    finally:
        await db.close()

    return {
        "success": True,
        "win": win,
        "chance": round(chance, 2),
        "multiplier": round(actual_multiplier, 2),
        "stake": {
            "id": item["id"],
            "name": item["item_name"],
            "rarity": item["rarity"],
            "value": stake_value,
            "price_stars": stake_value,
        },
        "target": target,
        "message": "Выигрыш" if win else "Подарок проигран",
    }


@app.post("/api/upgrade_balance")
async def api_upgrade_balance(data: UpgradeBalanceRequest):
    tg_user = get_user_from_init(data.initData)
    try:
        amount_decimal = Decimal(data.amount)
    except (InvalidOperation, TypeError, ValueError):
        raise HTTPException(400, "Некорректная ставка")
    multi = float(data.multi)
    if not amount_decimal.is_finite() or amount_decimal < Decimal("0.1") or amount_decimal > Decimal("1000000"):
        raise HTTPException(400, "Минимальная ставка — 0.1 GRAM")
    if amount_decimal != amount_decimal.quantize(Decimal("0.01")):
        raise HTTPException(400, "Допускается не более двух знаков после запятой")
    amount = float(amount_decimal)
    if not (1.1 <= multi <= 50):
        raise HTTPException(400, "Множитель от 1.1 до 50")
    chance = (1.0 / multi) * 0.92
    win = random.random() < chance
    payout = float((amount_decimal * Decimal(str(multi))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)) if win else 0
    db = await get_db()
    try:
        await db.execute("BEGIN IMMEDIATE")
        async with db.execute("SELECT balance FROM users WHERE user_id=?", (tg_user["id"],)) as c:
            user = await c.fetchone()
        if not user or float(user["balance"] or 0) < amount:
            raise HTTPException(400, "Недостаточно GRAM")
        await db.execute("UPDATE users SET balance=balance-?+?, updated_at=CURRENT_TIMESTAMP WHERE user_id=?", (amount, payout, tg_user["id"]))
        await db.execute("INSERT INTO transactions(user_id,amount,description) VALUES(?,?,?)", (tg_user["id"], -amount, "Ставка в апгрейде GRAM"))
        if payout:
            await db.execute("INSERT INTO transactions(user_id,amount,description) VALUES(?,?,?)", (tg_user["id"], payout, "Выигрыш в апгрейде GRAM"))
        await db.execute("INSERT INTO upgrade_history(user_id,mode,won) VALUES(?,?,?)", (tg_user["id"], "gram", 1 if win else 0))
        async with db.execute("SELECT balance FROM users WHERE user_id=?", (tg_user["id"],)) as c:
            new_bal = (await c.fetchone())["balance"]
        await db.commit()
        return {"success": True, "win": win, "payout": payout, "chance": round(chance * 100, 1), "new_balance": new_bal}
    except HTTPException:
        await db.rollback()
        raise
    except Exception:
        await db.rollback()
        raise
    finally:
        await db.close()



@app.post("/api/profile")
async def api_profile(data: InitData):
    tg_user = get_user_from_init(data.initData)
    user = await get_user(tg_user["id"])
    if not user:
        raise HTTPException(404, "User not found")
    db = await get_db()
    async with db.execute("SELECT COUNT(*) AS n FROM opens WHERE user_id = ?", (tg_user["id"],)) as c:
        opens_count = (await c.fetchone())["n"]
    async with db.execute("SELECT COUNT(*) AS n FROM inventory WHERE user_id = ?", (tg_user["id"],)) as c:
        items_count = (await c.fetchone())["n"]
    async with db.execute("SELECT COUNT(*) AS n FROM upgrade_history WHERE user_id=? AND won=1", (tg_user["id"],)) as c:
        wins_count = (await c.fetchone())["n"]
    async with db.execute("SELECT amount, description, currency, created_at FROM transactions WHERE user_id = ? ORDER BY created_at DESC, id DESC LIMIT 30", (tg_user["id"],)) as c:
        history = [dict(row) for row in await c.fetchall()]
    await db.close()
    photo_url = tg_user.get("photo_url")
    if not isinstance(photo_url, str) or not photo_url.startswith("https://"):
        photo_url = None
    return {"user": {"username": user.get("username"), "first_name": user.get("first_name"), "balance": user.get("balance", 0), "stars_balance": int(user.get("stars_balance") or 0), "preferred_currency": user.get("preferred_currency") or "GRAM", "photo_url": photo_url}, "opens": opens_count, "items": items_count, "wins": wins_count, "history": history}

@app.post("/api/live")
async def api_live(data: InitData):
    tg_user = get_user_from_init(data.initData)
    db = await get_db()
    try:
        # Каждый запрос от открытого приложения обновляет heartbeat пользователя.
        await db.execute(
            "INSERT INTO online_sessions(user_id, seen_at) VALUES(?, datetime('now')) "
            "ON CONFLICT(user_id) DO UPDATE SET seen_at=excluded.seen_at",
            (tg_user["id"],)
        )
        async with db.execute("SELECT o.item_name, o.opened_at, u.username, u.first_name FROM opens o LEFT JOIN users u ON u.user_id=o.user_id ORDER BY o.opened_at DESC, o.id DESC LIMIT 25") as c:
            rows = [dict(row) for row in await c.fetchall()]
        async with db.execute("SELECT COUNT(*) AS n FROM online_sessions WHERE seen_at >= datetime('now', '-90 seconds')") as c:
            online_count = (await c.fetchone())["n"]
        await db.commit()
        return {"events": rows, "online_count": online_count}
    finally:
        await db.close()

# Раздача фронтенда (если хочешь всё в одном)
_base = os.path.dirname(__file__)
FRONTEND_DIR = os.path.join(_base, "frontend")
if not os.path.exists(FRONTEND_DIR):
    FRONTEND_DIR = os.path.join(_base, "..", "frontend")
if os.path.exists(FRONTEND_DIR):
    app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
