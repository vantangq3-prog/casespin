"""Real Telegram gift case pools.

Only gifts explicitly priced for this project are included in built-in cases.
Dynamic official Telegram gifts and Fragment unique gifts are loaded separately
by the API for the upgrade selector and admin case builder.
"""
from typing import List, Dict, Any
import random
from currency import gram_to_stars, stars_to_gram

RARITIES = {
    "common": {"name": "Обычный", "weight": 48, "color": "#8b9bb8", "value": 5},
    "uncommon": {"name": "Необычный", "weight": 28, "color": "#5b9cff", "value": 15},
    "rare": {"name": "Редкий", "weight": 14, "color": "#a78bfa", "value": 40},
    "epic": {"name": "Эпический", "weight": 7, "color": "#f472b6", "value": 90},
    "legendary": {"name": "Легендарный", "weight": 3, "color": "#fbbf24", "value": 200},
}

# Prices supplied for the real Telegram gifts in this project (Telegram Stars).
GIFT_PRICES_STARS = {
    "c4": 15, "p1": 15,   # Teddy
    "c2": 25, "c5": 25,             # Rose, Gift
    "c3": 50, "c6": 50,             # Cake, Flowers
    "p4": 100, "p3": 100, "p5": 100,  # Diamond, Ring, Cup
}

# No invented gift names: every item below is from the project's confirmed list.
GIFT_ITEMS = {
    "teddy": {"id": "c4", "name": "🧸 Мишка", "rarity": "common"},
    "rose": {"id": "c2", "name": "🌹 Роза", "rarity": "uncommon"},
    "gift": {"id": "c5", "name": "🎁 Подарок", "rarity": "uncommon"},
    "cake": {"id": "c3", "name": "🎂 Торт", "rarity": "rare"},
    "flowers": {"id": "c6", "name": "💐 Цветы", "rarity": "rare"},
    "diamond": {"id": "p4", "name": "💎 Бриллиант", "rarity": "epic"},
    "ring": {"id": "p3", "name": "💍 Кольцо", "rarity": "epic"},
    "cup": {"id": "p5", "name": "🏆 Кубок", "rarity": "epic"},
    "gram_001": {"id": "gram_001", "name": "0.01 GRAM", "rarity": "common", "kind": "balance", "gram_amount": 0.01},
    "gram_002": {"id": "gram_002", "name": "0.02 GRAM", "rarity": "uncommon", "kind": "balance", "gram_amount": 0.02},
    "gram_010": {"id": "gram_010", "name": "0.1 GRAM", "rarity": "rare", "kind": "balance", "gram_amount": 0.1},
    "gram_020": {"id": "gram_020", "name": "0.2 GRAM", "rarity": "epic", "kind": "balance", "gram_amount": 0.2},
}

def _items(*keys: str) -> List[Dict[str, str]]:
    return [dict(GIFT_ITEMS[key]) for key in keys]

CASES: Dict[str, Dict[str, Any]] = {
    "start": {
        "id": "start", "name": "Начало", "description": "Подарки Telegram и призы в GRAM",
        "price": 0.3, "image": "🎁",
        "items": _items("teddy", "gram_001", "gram_002", "gram_010", "gram_020", "rose", "cake"),
    },
    "premium": {
        "id": "premium", "name": "Премиум", "description": "Подарки от 15 до 100 звёзд",
        "price": 35, "image": "✨",
        "items": _items("teddy", "rose", "gift", "cake", "flowers", "diamond", "ring", "cup"),
    },
    "unique": {
        "id": "unique", "name": "Коллекция", "description": "Ценные подарки Telegram",
        "price": 70, "image": "💜",
        "items": _items("rose", "gift", "cake", "flowers", "diamond", "ring", "cup"),
    },
    "legend": {
        "id": "legend", "name": "Топ подарки", "description": "Три подарка по 100 звёзд",
        "price": 120, "image": "👑",
        "items": _items("diamond", "ring", "cup"),
    },
}

def get_all_cases() -> List[Dict]:
    result = []
    for case in CASES.values():
        copied = {**case}
        copied["price_gram"] = float(case["price"])
        copied["price_stars"] = gram_to_stars(case["price"])
        copied["items"] = []
        for item in case["items"]:
            enriched = {**item}
            explicit_stars = GIFT_PRICES_STARS.get(item["id"])
            if item.get("kind") == "balance":
                enriched["value_gram"] = float(item.get("gram_amount") or 0)
                enriched["value_stars"] = gram_to_stars(enriched["value_gram"])
            elif explicit_stars is not None:
                enriched["value_stars"] = int(explicit_stars)
                enriched["value_gram"] = float(stars_to_gram(explicit_stars))
            enriched["price_stars"] = explicit_stars
            copied["items"].append(enriched)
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
        "value_gram": float(chosen.get("gram_amount") or 0) if chosen.get("kind") == "balance" else (
            float(stars_to_gram(GIFT_PRICES_STARS[chosen["id"]])) if chosen["id"] in GIFT_PRICES_STARS else None
        ),
        "value_stars": gram_to_stars(chosen.get("gram_amount") or 0) if chosen.get("kind") == "balance" else GIFT_PRICES_STARS.get(chosen["id"]),
        "kind": chosen.get("kind"),
        "gram_amount": chosen.get("gram_amount"),
    }

def get_rarity_info():
    return RARITIES
