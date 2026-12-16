from typing import List, Dict, Any
import random

RARITIES = {
    "common": {"name": "Обычный", "weight": 48, "color": "#8b9bb8", "value": 5},
    "uncommon": {"name": "Необычный", "weight": 28, "color": "#5b9cff", "value": 15},
    "rare": {"name": "Редкий", "weight": 14, "color": "#a78bfa", "value": 40},
    "epic": {"name": "Уникальный", "weight": 7, "color": "#f472b6", "value": 90},
    "legendary": {"name": "Легендарный", "weight": 3, "color": "#fbbf24", "value": 200},
}


GIFT_PRICES_STARS = {
    "c1": 15, "c4": 15, "p1": 15,   # Heart / Teddy
    "c2": 25, "c5": 25,         # Rose / Gift
    "c3": 50, "c6": 50,        # Cake / Flowers
    "p4": 100, "l1": 100,      # Diamond
    "p3": 100,                 # Ring
    "p5": 100,                 # Cup
}

CASES: Dict[str, Dict[str, Any]] = {
    "start": {
        "id": "start",
        "name": "Старт",
        "description": "Базовые подарки Telegram",
        "price": 10,
        "image": "🎁",
        "items": [
            {"id": "c1", "name": "❤️ Heart", "rarity": "common"},
            {"id": "c2", "name": "🌹 Rose", "rarity": "common"},
            {"id": "c3", "name": "🎂 Cake", "rarity": "common"},
            {"id": "c4", "name": "🧸 Teddy", "rarity": "uncommon"},
            {"id": "c5", "name": "🎁 Подарок", "rarity": "uncommon"},
            {"id": "c6", "name": "💐 Цветы", "rarity": "rare"},
        ]
    },
    "premium": {
        "id": "premium",
        "name": "Премиум",
        "description": "Ценные подарки",
        "price": 35,
        "image": "✨",
        "items": [
            {"id": "p1", "name": "🧸 Teddy", "rarity": "common"},
            {"id": "p2", "name": "🚀 Rocket", "rarity": "uncommon"},
            {"id": "p3", "name": "💍 Ring", "rarity": "uncommon"},
            {"id": "p4", "name": "💎 Diamond", "rarity": "rare"},
            {"id": "p5", "name": "🏆 Кубок", "rarity": "rare"},
            {"id": "p6", "name": "👑 Crown", "rarity": "epic"},
            {"id": "p7", "name": "⭐ Star", "rarity": "legendary"},
        ]
    },
    "unique": {
        "id": "unique",
        "name": "Уникальный",
        "description": "Редкие коллекционные",
        "price": 70,
        "image": "💜",
        "items": [
            {"id": "u1", "name": "🚀 Rocket", "rarity": "uncommon"},
            {"id": "u2", "name": "🔮 Crystal", "rarity": "rare"},
            {"id": "u3", "name": "🦁 Lion", "rarity": "rare"},
            {"id": "u4", "name": "🕯️ Torch", "rarity": "epic"},
            {"id": "u5", "name": "🪞 Mirror", "rarity": "epic"},
            {"id": "u6", "name": "🌌 Galaxy", "rarity": "legendary"},
            {"id": "u7", "name": "∞ Infinity", "rarity": "legendary"},
        ]
    },
    "legend": {
        "id": "legend",
        "name": "Легенда",
        "description": "Только топовые дропы",
        "price": 120,
        "image": "👑",
        "items": [
            {"id": "l1", "name": "💎 Diamond", "rarity": "rare"},
            {"id": "l2", "name": "👑 Crown", "rarity": "epic"},
            {"id": "l3", "name": "🕯️ Torch", "rarity": "epic"},
            {"id": "l4", "name": "⭐ Star", "rarity": "legendary"},
            {"id": "l5", "name": "🌌 Galaxy", "rarity": "legendary"},
            {"id": "l6", "name": "🖤 Dark Heart", "rarity": "legendary"},
            {"id": "l7", "name": "∞ Infinity", "rarity": "legendary"},
        ]
    },
}

def get_all_cases() -> List[Dict]:
    # Передаём в интерфейс цены только для подарков с заданной ценой каталога.
    result = []
    for case in CASES.values():
        copied = {**case}
        copied["items"] = [
            {
                **item,
                **({"price_stars": GIFT_PRICES_STARS[item["id"]]} if item["id"] in GIFT_PRICES_STARS else {})
            }
            for item in case["items"]
        ]
        result.append(copied)
    return result

def get_case(case_id: str) -> Dict | None:
    return CASES.get(case_id)

def open_case(case_id: str) -> Dict | None:
    case = get_case(case_id)
    if not case:
        return None
    pool = []
    for item in case["items"]:
        weight = RARITIES.get(item["rarity"], {"weight": 1})["weight"]
        pool.extend([item] * weight)
    chosen = random.choice(pool)
    rarity_info = RARITIES[chosen["rarity"]]
    return {
        "id": chosen["id"],
        "name": chosen["name"],
        "rarity": chosen["rarity"],
        "rarity_name": rarity_info["name"],
        "color": rarity_info["color"],
        "value": rarity_info.get("value", 0),
        "case_id": case_id,
        "case_name": case["name"],
        "price_stars": GIFT_PRICES_STARS.get(chosen["id"]),
    }

def get_rarity_info():
    return RARITIES
