import aiosqlite
import os
from datetime import datetime
from typing import Optional, List, Dict, Any

DB_PATH = os.getenv("DATABASE_URL", "sqlite:///../data/casebot.db").replace("sqlite:///", "")

async def get_db():
    os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
    db = await aiosqlite.connect(DB_PATH)
    db.row_factory = aiosqlite.Row
    return db

async def init_db():
    db = await get_db()
    await db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            first_name TEXT,
            last_name TEXT,
            balance REAL DEFAULT 0,
            stars_balance INTEGER NOT NULL DEFAULT 0,
            preferred_currency TEXT NOT NULL DEFAULT 'GRAM' CHECK (preferred_currency IN ('GRAM','STARS')),
            wallet_address TEXT,
            wallet_linked INTEGER DEFAULT 0,
            bonus_claimed INTEGER DEFAULT 0,
            is_admin INTEGER DEFAULT 0,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS inventory (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            item_id TEXT,
            item_name TEXT,
            rarity TEXT,
            price_stars REAL,
            case_id TEXT,
            obtained_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(user_id)
        );

        CREATE TABLE IF NOT EXISTS opens (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            case_id TEXT,
            item_id TEXT,
            item_name TEXT,
            rarity TEXT,
            cost REAL,
            opened_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT
        );

        CREATE TABLE IF NOT EXISTS user_meta (
            user_id INTEGER PRIMARY KEY,
            last_daily TEXT,
            tasks_claimed TEXT DEFAULT '[]',
            FOREIGN KEY (user_id) REFERENCES users(user_id)
        );

        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            amount REAL NOT NULL,
            description TEXT NOT NULL,
            currency TEXT NOT NULL DEFAULT 'GRAM' CHECK (currency IN ('GRAM','STARS')),
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS referrals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            referrer_id INTEGER NOT NULL,
            referred_id INTEGER NOT NULL UNIQUE,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS stars_payments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            invoice_payload TEXT NOT NULL UNIQUE,
            amount INTEGER NOT NULL CHECK (amount > 0),
            currency TEXT NOT NULL DEFAULT 'XTR' CHECK (currency = 'XTR'),
            status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','paid','failed')),
            telegram_payment_charge_id TEXT UNIQUE,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            paid_at TEXT,
            FOREIGN KEY (user_id) REFERENCES users(user_id)
        );
    """)
    # Additive currency migration: existing balances and transaction rows remain GRAM.
    async with db.execute("PRAGMA table_info(users)") as cursor:
        user_columns = {row["name"] for row in await cursor.fetchall()}
    if "stars_balance" not in user_columns:
        await db.execute("ALTER TABLE users ADD COLUMN stars_balance INTEGER NOT NULL DEFAULT 0")
    if "preferred_currency" not in user_columns:
        await db.execute("ALTER TABLE users ADD COLUMN preferred_currency TEXT NOT NULL DEFAULT 'GRAM'")
    async with db.execute("PRAGMA table_info(transactions)") as cursor:
        transaction_columns = {row["name"] for row in await cursor.fetchall()}
    if "currency" not in transaction_columns:
        await db.execute("ALTER TABLE transactions ADD COLUMN currency TEXT NOT NULL DEFAULT 'GRAM'")

    # Migrate existing databases without losing inventory rows.
    async with db.execute("PRAGMA table_info(inventory)") as cursor:
        inventory_columns = {row["name"] for row in await cursor.fetchall()}
    if "price_stars" not in inventory_columns:
        await db.execute("ALTER TABLE inventory ADD COLUMN price_stars REAL")
    # Backfill prices for existing case prizes using the prices explicitly supplied for this project.
    await db.execute("""UPDATE inventory SET price_stars = CASE item_id
        WHEN 'c1' THEN 15 WHEN 'c4' THEN 15 WHEN 'p1' THEN 15
        WHEN 'c2' THEN 25 WHEN 'c5' THEN 25
        WHEN 'c3' THEN 50 WHEN 'c6' THEN 50
        WHEN 'p3' THEN 100 WHEN 'p4' THEN 100
        WHEN 'p5' THEN 100 WHEN 'l1' THEN 100
        ELSE price_stars END
        WHERE item_id IN ('c1','c2','c3','c4','c5','c6','p1','p3','p4','p5','l1')""")
    await db.commit()
    await db.close()

async def get_or_create_user(user_id: int, username: str = None, first_name: str = None, last_name: str = None, is_admin: bool = False) -> Dict:
    db = await get_db()
    async with db.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)) as cursor:
        row = await cursor.fetchone()
    
    if row:
        user = dict(row)
        # Update name if changed
        await db.execute(
            "UPDATE users SET username=?, first_name=?, last_name=?, updated_at=? WHERE user_id=?",
            (username, first_name, last_name, datetime.utcnow().isoformat(), user_id)
        )
        await db.commit()
        await db.close()
        return user
    
    await db.execute(
        """INSERT INTO users (user_id, username, first_name, last_name, is_admin, balance)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (user_id, username, first_name, last_name, 1 if is_admin else 0, 50.0)  # стартовый баланс 50 GRAM
    )
    await db.commit()
    
    async with db.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)) as cursor:
        row = await cursor.fetchone()
    await db.close()
    return dict(row)

async def get_user(user_id: int) -> Optional[Dict]:
    db = await get_db()
    async with db.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)) as cursor:
        row = await cursor.fetchone()
    await db.close()
    return dict(row) if row else None

async def update_balance(user_id: int, amount: float) -> float:
    db = await get_db()
    await db.execute(
        "UPDATE users SET balance = balance + ?, updated_at = ? WHERE user_id = ?",
        (amount, datetime.utcnow().isoformat(), user_id)
    )
    if abs(float(amount)) > 0:
        description = "Начисление GRAM" if amount > 0 else "Списание GRAM"
        await db.execute("INSERT INTO transactions(user_id,amount,description) VALUES(?,?,?)", (user_id, amount, description))
    await db.commit()
    async with db.execute("SELECT balance FROM users WHERE user_id = ?", (user_id,)) as cursor:
        row = await cursor.fetchone()
    await db.close()
    return row["balance"] if row else 0

async def set_wallet(user_id: int, address: str) -> bool:
    db = await get_db()
    async with db.execute("SELECT wallet_linked, bonus_claimed FROM users WHERE user_id = ?", (user_id,)) as cursor:
        row = await cursor.fetchone()
    
    if not row:
        await db.close()
        return False
    
    already_linked = row["wallet_linked"]
    bonus_claimed = row["bonus_claimed"]
    
    await db.execute(
        "UPDATE users SET wallet_address = ?, wallet_linked = 1, updated_at = ? WHERE user_id = ?",
        (address, datetime.utcnow().isoformat(), user_id)
    )
    
    # Даём бонус 10 GRAM только один раз
    if not bonus_claimed:
        await db.execute(
            "UPDATE users SET balance = balance + 10, bonus_claimed = 1 WHERE user_id = ?",
            (user_id,)
        )
        await db.execute("INSERT INTO transactions(user_id,amount,description) VALUES(?,?,?)", (user_id, 10, "Бонус за привязку кошелька"))
    
    await db.commit()
    await db.close()
    return not bonus_claimed  # True если бонус выдан

async def add_to_inventory(user_id: int, item_id: str, item_name: str, rarity: str, case_id: str, price_stars: float = None):
    db = await get_db()
    await db.execute(
        "INSERT INTO inventory (user_id, item_id, item_name, rarity, price_stars, case_id) VALUES (?, ?, ?, ?, ?, ?)",
        (user_id, item_id, item_name, rarity, price_stars, case_id)
    )
    await db.execute(
        "INSERT INTO opens (user_id, case_id, item_id, item_name, rarity, cost) VALUES (?, ?, ?, ?, ?, ?)",
        (user_id, case_id, item_id, item_name, rarity, 0)  # cost заполняется снаружи
    )
    await db.commit()
    await db.close()

async def get_inventory(user_id: int) -> List[Dict]:
    db = await get_db()
    async with db.execute(
        "SELECT * FROM inventory WHERE user_id = ? ORDER BY obtained_at DESC LIMIT 100",
        (user_id,)
    ) as cursor:
        rows = await cursor.fetchall()
    await db.close()
    return [dict(r) for r in rows]

async def get_stats() -> Dict[str, Any]:
    db = await get_db()
    async with db.execute("SELECT COUNT(*) as cnt FROM users") as c:
        users = (await c.fetchone())["cnt"]
    async with db.execute("SELECT COUNT(*) as cnt FROM opens") as c:
        opens = (await c.fetchone())["cnt"]
    async with db.execute("SELECT SUM(balance) as total FROM users") as c:
        total_balance = (await c.fetchone())["total"] or 0
    await db.close()
    return {"users": users, "opens": opens, "total_balance": round(total_balance, 2)}

async def admin_set_balance(user_id: int, balance: float):
    db = await get_db()
    await db.execute(
        "UPDATE users SET balance = ?, updated_at = ? WHERE user_id = ?",
        (balance, datetime.utcnow().isoformat(), user_id)
    )
    await db.commit()
    await db.close()

async def get_all_users(limit: int = 50) -> List[Dict]:
    db = await get_db()
    async with db.execute(
        "SELECT user_id, username, first_name, balance, wallet_linked, created_at FROM users ORDER BY created_at DESC LIMIT ?",
        (limit,)
    ) as cursor:
        rows = await cursor.fetchall()
    await db.close()
    return [dict(r) for r in rows]

import json
from datetime import date

async def get_user_meta(user_id: int) -> Dict:
    db = await get_db()
    async with db.execute("SELECT * FROM user_meta WHERE user_id = ?", (user_id,)) as c:
        row = await c.fetchone()
    if not row:
        await db.execute("INSERT INTO user_meta (user_id, last_daily, tasks_claimed) VALUES (?, NULL, '[]')", (user_id,))
        await db.commit()
        await db.close()
        return {"user_id": user_id, "last_daily": None, "tasks_claimed": []}
    await db.close()
    d = dict(row)
    try:
        d["tasks_claimed"] = json.loads(d.get("tasks_claimed") or "[]")
    except Exception:
        d["tasks_claimed"] = []
    return d

async def can_claim_daily(user_id: int) -> bool:
    meta = await get_user_meta(user_id)
    last = meta.get("last_daily")
    if not last:
        return True
    return last[:10] != date.today().isoformat()

async def set_daily_claimed(user_id: int):
    db = await get_db()
    await get_user_meta(user_id)
    await db.execute(
        "UPDATE user_meta SET last_daily = ? WHERE user_id = ?",
        (datetime.utcnow().isoformat(), user_id)
    )
    await db.commit()
    await db.close()

async def claim_task(user_id: int, task_id: str) -> bool:
    meta = await get_user_meta(user_id)
    claimed = meta.get("tasks_claimed") or []
    if task_id in claimed:
        return False
    claimed.append(task_id)
    db = await get_db()
    await db.execute(
        "UPDATE user_meta SET tasks_claimed = ? WHERE user_id = ?",
        (json.dumps(claimed), user_id)
    )
    await db.commit()
    await db.close()
    return True

async def remove_inventory_item(user_id: int, inv_id: int) -> Optional[Dict]:
    db = await get_db()
    async with db.execute("SELECT * FROM inventory WHERE id = ? AND user_id = ?", (inv_id, user_id)) as c:
        row = await c.fetchone()
    if not row:
        await db.close()
        return None
    item = dict(row)
    await db.execute("DELETE FROM inventory WHERE id = ?", (inv_id,))
    await db.commit()
    await db.close()
    return item


async def record_referral(referrer_id: int, referred_id: int) -> bool:
    if int(referrer_id) == int(referred_id):
        return False
    db = await get_db()
    cur = await db.execute(
        "INSERT OR IGNORE INTO referrals(referrer_id,referred_id) SELECT ?,? WHERE EXISTS(SELECT 1 FROM users WHERE user_id=?)",
        (int(referrer_id), int(referred_id), int(referrer_id))
    )
    await db.commit()
    created = cur.rowcount > 0
    await db.close()
    return created

async def get_referral_count(user_id: int) -> int:
    db = await get_db()
    async with db.execute("SELECT COUNT(*) AS n FROM referrals WHERE referrer_id = ?", (int(user_id),)) as c:
        count = (await c.fetchone())["n"]
    await db.close()
    return int(count)
