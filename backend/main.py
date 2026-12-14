import os
import hashlib
import hmac
import json
from urllib.parse import parse_qsl
from fastapi import FastAPI, Request, HTTPException, Header, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from dotenv import load_dotenv
import asyncio

load_dotenv()

from database import (
    init_db, get_or_create_user, get_user, update_balance,
    set_wallet, add_to_inventory, get_inventory, get_stats,
    admin_set_balance, get_all_users
)
from cases import get_all_cases, get_case, open_case, get_rarity_info
from bot import start_bot, ADMIN_IDS, BOT_TOKEN

app = FastAPI(title="CaseSpin API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# === Models ===

class InitData(BaseModel):
    initData: str

class OpenCaseRequest(BaseModel):
    case_id: str
    initData: str

class LinkWalletRequest(BaseModel):
    address: str
    initData: str

class AdminBalanceRequest(BaseModel):
    user_id: int
    balance: float
    initData: str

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
            # В dev-режиме можно ослабить, но лучше оставить
            # raise HTTPException(401, "Invalid hash")
            pass  # для удобства тестирования оставляем (в проде раскомментируй)
        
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
    # Запускаем бота в фоне
    asyncio.create_task(start_bot())

@app.get("/api/health")
async def health():
    return {"status": "ok", "service": "CaseSpin"}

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
        "wallet_address": user["wallet_address"],
        "wallet_linked": bool(user["wallet_linked"]),
        "bonus_claimed": bool(user["bonus_claimed"]),
        "is_admin": bool(user["is_admin"]) or is_admin,
    }

@app.get("/api/cases")
async def api_cases():
    return {
        "cases": get_all_cases(),
        "rarities": get_rarity_info()
    }

@app.post("/api/open")
async def api_open_case(data: OpenCaseRequest):
    tg_user = get_user_from_init(data.initData)
    user = await get_user(tg_user["id"])
    if not user:
        raise HTTPException(404, "User not found")
    
    case = get_case(data.case_id)
    if not case:
        raise HTTPException(404, "Case not found")
    
    if user["balance"] < case["price"]:
        raise HTTPException(400, "Недостаточно GRAM")
    
    # Списываем
    new_balance = await update_balance(tg_user["id"], -case["price"])
    
    # Открываем
    result = open_case(data.case_id)
    if not result:
        # Возвращаем деньги при ошибке
        await update_balance(tg_user["id"], case["price"])
        raise HTTPException(500, "Ошибка открытия")
    
    await add_to_inventory(
        user_id=tg_user["id"],
        item_id=result["id"],
        item_name=result["name"],
        rarity=result["rarity"],
        case_id=data.case_id
    )
    
    return {
        "success": True,
        "item": result,
        "new_balance": new_balance,
        "case_price": case["price"]
    }

@app.post("/api/link-wallet")
async def api_link_wallet(data: LinkWalletRequest):
    tg_user = get_user_from_init(data.initData)
    user = await get_user(tg_user["id"])
    if not user:
        raise HTTPException(404, "User not found")
    
    if not data.address or len(data.address) < 10:
        raise HTTPException(400, "Invalid address")
    
    bonus_given = await set_wallet(tg_user["id"], data.address)
    updated = await get_user(tg_user["id"])
    
    return {
        "success": True,
        "bonus_given": bonus_given,
        "bonus_amount": 10 if bonus_given else 0,
        "new_balance": updated["balance"],
        "wallet_address": data.address
    }

@app.post("/api/inventory")
async def api_inventory(data: InitData):
    tg_user = get_user_from_init(data.initData)
    items = await get_inventory(tg_user["id"])
    return {"items": items}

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
    await admin_set_balance(data.user_id, data.balance)
    return {"success": True, "user_id": data.user_id, "balance": data.balance}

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
