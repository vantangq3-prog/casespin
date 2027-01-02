"""Server-authoritative case catalogue and prize selection."""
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

GIFT_PRICES_STARS = {
    "c4": 15, "p1": 15,
    "c2": 25, "c5": 25,
    "c3": 50, "c6": 50,
    "p4": 100, "p3": 100, "p5": 100,
}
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

def _items(*keys: str) -> List[Dict[str, Any]]:
    return [dict(GIFT_ITEMS[key]) for key in keys]

def _weighted_items(**weights: int) -> List[Dict[str, Any]]:
    """Case-specific ticket weights; each case controls its own drop odds."""
    return [dict(GIFT_ITEMS[key], drop_weight=int(weight)) for key, weight in weights.items()]

# Prices are the original TonGift case prices in GRAM. Stars are derived
# centrally at 33 Stars per GRAM: 8.98 -> 296, 7.50 -> 248, etc.
CASES: Dict[str, Dict[str, Any]] = {
    "free": {
        "id": "free", "name": "Бесплатный кейс", "description": "Бесплатный кейс",
        "price": 0, "image": "🎁",
        "items": _items("gram_001", "gram_002", "teddy", "rose"),
    },
    "marriage": {
        "id": "marriage", "name": "Свадебный кейс", "description": "Доступные подарки и сюрпризы",
        "price": 0.90, "image": "💍",
        "items": _weighted_items(rose=800, cake=150, diamond=10, gift=40),
    },
    "egg": {
        "id": "egg", "name": "Таинственное яйцо", "description": "Недорогие подарки с приятными шансами",
        "price": 0.55, "image": "🥚",
        "items": _weighted_items(teddy=880, rose=60, cake=50, gram_010=10),
    },
    "spider": {
        "id": "spider", "name": "Логово паука", "description": "Шанс на редкий подарок до 3.03 GRAM",
        "price": 1.62, "image": "🕷️",
        "items": _weighted_items(cake=700, flowers=100, diamond=100, rose=100),
    },
    "pepe": {
        "id": "pepe", "name": "Кейс Pepe", "description": "Подарки Pepe по доступной цене",
        "price": 1.62, "image": "🐸",
        "items": _weighted_items(cake=700, flowers=100, diamond=100, gift=100),
    },
    "gift_mix": {
        "id": "gift_mix", "name": "Смесь подарков", "description": "Классические подарки Telegram",
        "price": 0.90, "image": "🎀",
        "items": [],
    },
    "unique_hunt": {
        "id": "unique_hunt", "name": "Охота за уникальными", "description": "Настоящие NFT-подарки Telegram с Fragment",
        "price": 24.1, "image": "💠",
        "items": [],
    },
}

def get_all_cases() -> List[Dict]:
    result = []
    for case in CASES.values():
        copied = {**case}
        copied["price_gram"] = float(case["price"])
        copied["price_stars"] = gram_to_stars(case["price"])
        copied["items"] = []
        total_weight = sum(max(1, int(item.get("drop_weight") or RARITIES.get(item["rarity"], {"weight": 1})["weight"])) for item in case["items"])
        for item in case["items"]:
            enriched = {**item}
            item_weight = max(1, int(item.get("drop_weight") or RARITIES.get(item["rarity"], {"weight": 1})["weight"]))
            enriched["chance_percent"] = round(item_weight * 100 / total_weight, 4) if total_weight else 0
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

def open_case(case_id: str, safe_only: bool = False) -> Dict | None:
    case = get_case(case_id)
    if not case:
        return None
    pool = []
    for item in case["items"]:
        explicit_stars = GIFT_PRICES_STARS.get(item["id"])
        item_gram = float(item.get("gram_amount") or 0) if item.get("kind") == "balance" else (
            float(stars_to_gram(explicit_stars)) if explicit_stars is not None else 0
        )
        # In multi-open batches, only the first roll may award a prize
        # worth more than the case price. Later rolls use the lower-value pool.
        if safe_only and item_gram > float(case["price"]):
            continue
        weight = max(1, int(item.get("drop_weight") or RARITIES.get(item["rarity"], {"weight": 1})["weight"]))
        pool.extend([item] * weight)
    if not pool:
        return None
    chosen = random.choice(pool)
    rarity_info = RARITIES[chosen["rarity"]]
    explicit_stars = GIFT_PRICES_STARS.get(chosen["id"])
    gram_value = float(chosen.get("gram_amount") or 0) if chosen.get("kind") == "balance" else (
        float(stars_to_gram(explicit_stars)) if explicit_stars is not None else None
    )
    return {
        "id": chosen["id"], "name": chosen["name"], "rarity": chosen["rarity"],
        "rarity_name": rarity_info["name"], "color": rarity_info["color"],
        "value": rarity_info.get("value", 0), "case_id": case_id,
        "case_name": case["name"], "price_stars": explicit_stars,
        "value_gram": gram_value,
        "value_stars": gram_to_stars(gram_value) if gram_value is not None else explicit_stars,
        "kind": chosen.get("kind"), "gram_amount": chosen.get("gram_amount"),
    }

def get_rarity_info():
    return RARITIES
