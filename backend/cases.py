from typing import List, Dict, Any
import random

RARITIES = {
    "common": {"name": "Обычный", "weight": 48, "color": "#8b9bb8", "value": 5},
    "uncommon": {"name": "Необычный", "weight": 28, "color": "#5b9cff", "value": 15},
    "rare": {"name": "Редкий", "weight": 14, "color": "#a78bfa", "value": 40},
    "epic": {"name": "Уникальный", "weight": 7, "color": "#f472b6", "value": 90},
    "legendary": {"name": "Легендарный", "weight": 3, "color": "#fbbf24", "value": 200},
}


UNIQUE_GIFTS = [
    {"id":"ug01","name":"🐻 Toy Bear","rarity":"epic","value":250},
    {"id":"ug02","name":"🌹 Eternal Rose","rarity":"epic","value":300},
    {"id":"ug03","name":"💍 Signet Ring","rarity":"epic","value":350},
    {"id":"ug04","name":"🎩 Top Hat","rarity":"epic","value":400},
    {"id":"ug05","name":"🍾 Vintage Cigar","rarity":"epic","value":450},
    {"id":"ug06","name":"🍑 Precious Peach","rarity":"epic","value":500},
    {"id":"ug07","name":"🧸 Plush Pepe","rarity":"epic","value":550},
    {"id":"ug08","name":"🧢 Durov's Cap","rarity":"epic","value":600},
    {"id":"ug09","name":"💖 Heart Locket","rarity":"epic","value":650},
    {"id":"ug10","name":"🧪 Love Potion","rarity":"epic","value":700},
    {"id":"ug11","name":"💎 Diamond Ring","rarity":"epic","value":750},
    {"id":"ug12","name":"🧹 Flying Broom","rarity":"epic","value":800},
    {"id":"ug13","name":"🌸 Sakura Flower","rarity":"epic","value":850},
    {"id":"ug14","name":"⌚ Swiss Watch","rarity":"epic","value":900},
    {"id":"ug15","name":"💀 Electric Skull","rarity":"epic","value":950},
    {"id":"ug16","name":"🏆 Mini Oscar","rarity":"epic","value":1000},
    {"id":"ug17","name":"❤️‍🔥 Trapped Heart","rarity":"epic","value":1100},
    {"id":"ug18","name":"💠 Ion Gem","rarity":"epic","value":1200},
    {"id":"ug19","name":"👜 Loot Bag","rarity":"epic","value":1300},
    {"id":"ug20","name":"🎇 Party Sparkler","rarity":"epic","value":1400},
    {"id":"ug21","name":"🗓️ Desk Calendar","rarity":"epic","value":1500},
    {"id":"ug22","name":"🥤 Holiday Drink","rarity":"epic","value":1600},
    {"id":"ug23","name":"🍪 Cookie Heart","rarity":"epic","value":1700},
    {"id":"ug24","name":"🐍 Lunar Snake","rarity":"epic","value":1800},
    {"id":"ug25","name":"🥚 Easter Egg","rarity":"epic","value":1900},
    {"id":"ug26","name":"🔮 Crystal Ball","rarity":"legendary","value":2000},
    {"id":"ug27","name":"🪄 Magic Potion","rarity":"legendary","value":2200},
    {"id":"ug28","name":"🎁 Big Year","rarity":"legendary","value":2400},
    {"id":"ug29","name":"❄️ Snow Globe","rarity":"legendary","value":2600},
    {"id":"ug30","name":"⚔️ Light Sword","rarity":"legendary","value":2800},
    {"id":"ug31","name":"🌌 Galaxy","rarity":"legendary","value":3000},
    {"id":"ug32","name":"♾️ Infinity","rarity":"legendary","value":3500},
]

def get_unique_gifts():
    return [dict(gift) for gift in sorted(UNIQUE_GIFTS, key=lambda item: item["value"])]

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
            {"id": "c5", "name": "🍾 Champagne", "rarity": "uncommon"},
            {"id": "c6", "name": "💎 Gem", "rarity": "rare"},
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
            {"id": "p5", "name": "🏆 Trophy", "rarity": "rare"},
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
    return list(CASES.values())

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
    }

def get_rarity_info():
    return RARITIES
