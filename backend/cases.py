from typing import List, Dict, Any
import random

# Редкости (обычные + уникальные подарки Telegram)
RARITIES = {
    "common": {"name": "Обычный", "weight": 50, "color": "#8a8a8a"},
    "uncommon": {"name": "Необычный", "weight": 25, "color": "#b0b0b0"},
    "rare": {"name": "Редкий", "weight": 14, "color": "#d4d4d4"},
    "epic": {"name": "Уникальный", "weight": 8, "color": "#f0f0f0"},
    "legendary": {"name": "Лимитированный", "weight": 3, "color": "#ffffff"},
}

CASES: Dict[str, Dict[str, Any]] = {
    "gift_box": {
        "id": "gift_box",
        "name": "Gift Box",
        "description": "Обычные подарки Telegram",
        "price": 15,
        "image": "🎁",
        "items": [
            {"id": "g1", "name": "❤️ Heart", "rarity": "common"},
            {"id": "g2", "name": "🌹 Rose", "rarity": "common"},
            {"id": "g3", "name": "🎂 Cake", "rarity": "common"},
            {"id": "g4", "name": "🧸 Teddy Bear", "rarity": "uncommon"},
            {"id": "g5", "name": "🍾 Champagne", "rarity": "uncommon"},
            {"id": "g6", "name": "💎 Gem", "rarity": "rare"},
            {"id": "g7", "name": "🏆 Trophy", "rarity": "epic"},
            {"id": "g8", "name": "👑 Crown", "rarity": "legendary"},
        ]
    },
    "premium_gifts": {
        "id": "premium_gifts",
        "name": "Premium Gifts",
        "description": "Более ценные подарки",
        "price": 40,
        "image": "✨",
        "items": [
            {"id": "p1", "name": "🎀 Gift Box", "rarity": "common"},
            {"id": "p2", "name": "🌸 Sakura", "rarity": "common"},
            {"id": "p3", "name": "🦄 Unicorn", "rarity": "uncommon"},
            {"id": "p4", "name": "🚀 Rocket", "rarity": "uncommon"},
            {"id": "p5", "name": "💍 Ring", "rarity": "rare"},
            {"id": "p6", "name": "🔮 Crystal Ball", "rarity": "epic"},
            {"id": "p7", "name": "⭐ Golden Star", "rarity": "legendary"},
            {"id": "p8", "name": "🖤 Dark Heart", "rarity": "legendary"},
        ]
    },
    "unique_drop": {
        "id": "unique_drop",
        "name": "Unique Drop",
        "description": "Уникальные и коллекционные",
        "price": 75,
        "image": "🖤",
        "items": [
            {"id": "u1", "name": "🎨 Art Piece", "rarity": "uncommon"},
            {"id": "u2", "name": "🧿 Evil Eye", "rarity": "uncommon"},
            {"id": "u3", "name": "🕯️ Candle", "rarity": "rare"},
            {"id": "u4", "name": "🗝️ Antique Key", "rarity": "rare"},
            {"id": "u5", "name": "🪙 Rare Coin", "rarity": "epic"},
            {"id": "u6", "name": "📜 Scroll", "rarity": "epic"},
            {"id": "u7", "name": "🦁 Lion", "rarity": "legendary"},
            {"id": "u8", "name": "🌌 Galaxy Gift", "rarity": "legendary"},
        ]
    },
    "limited": {
        "id": "limited",
        "name": "Limited Series",
        "description": "Лимитированные подарки",
        "price": 120,
        "image": "⬜",
        "items": [
            {"id": "l1", "name": "🧊 Ice Cube", "rarity": "rare"},
            {"id": "l2", "name": "⚡ Lightning", "rarity": "rare"},
            {"id": "l3", "name": "🪞 Mirror", "rarity": "epic"},
            {"id": "l4", "name": "♟️ Chess King", "rarity": "epic"},
            {"id": "l5", "name": "🕊️ White Dove", "rarity": "legendary"},
            {"id": "l6", "name": "🌑 Eclipse", "rarity": "legendary"},
            {"id": "l7", "name": "∞ Infinity", "rarity": "legendary"},
        ]
    },
}

def get_all_cases() -> List[Dict]:
    return list(CASES.values())

def get_case(case_id: str) -> Dict | None:
    return CASES.get(case_id)

def open_case(case_id: str) -> Dict | None:
    case = get_case(case_id)
    if not case:
        return None

    pool = []
    for item in case["items"]:
        rarity = item["rarity"]
        weight = RARITIES.get(rarity, {"weight": 1})["weight"]
        pool.extend([item] * weight)

    chosen = random.choice(pool)
    rarity_info = RARITIES[chosen["rarity"]]

    return {
        "id": chosen["id"],
        "name": chosen["name"],
        "rarity": chosen["rarity"],
        "rarity_name": rarity_info["name"],
        "color": rarity_info["color"],
        "case_id": case_id,
        "case_name": case["name"],
    }

def get_rarity_info():
    return RARITIES
