from typing import List, Dict, Any
import random

# Редкости и их цвета (для фронта)
RARITIES = {
    "common": {"name": "Common", "weight": 55, "color": "#9e9e9e"},
    "uncommon": {"name": "Uncommon", "weight": 25, "color": "#b0b0b0"},
    "rare": {"name": "Rare", "weight": 12, "color": "#d0d0d0"},
    "epic": {"name": "Epic", "weight": 6, "color": "#f0f0f0"},
    "legendary": {"name": "Legendary", "weight": 2, "color": "#ffffff"},
}

CASES: Dict[str, Dict[str, Any]] = {
    "starter": {
        "id": "starter",
        "name": "Starter Case",
        "description": "Базовый кейс для новичков",
        "price": 10,
        "image": "📦",
        "items": [
            {"id": "s1", "name": "Gray Shard", "rarity": "common"},
            {"id": "s2", "name": "Silver Coin", "rarity": "common"},
            {"id": "s3", "name": "Stone Fragment", "rarity": "common"},
            {"id": "s4", "name": "Iron Key", "rarity": "uncommon"},
            {"id": "s5", "name": "Steel Badge", "rarity": "uncommon"},
            {"id": "s6", "name": "Crystal Dust", "rarity": "rare"},
            {"id": "s7", "name": "Shadow Blade", "rarity": "epic"},
            {"id": "s8", "name": "Void Core", "rarity": "legendary"},
        ]
    },
    "shadow": {
        "id": "shadow",
        "name": "Shadow Case",
        "description": "Тёмный кейс с редкими предметами",
        "price": 25,
        "image": "🌑",
        "items": [
            {"id": "sh1", "name": "Dark Cloak", "rarity": "common"},
            {"id": "sh2", "name": "Night Vision", "rarity": "common"},
            {"id": "sh3", "name": "Smoke Bomb", "rarity": "uncommon"},
            {"id": "sh4", "name": "Phantom Mask", "rarity": "uncommon"},
            {"id": "sh5", "name": "Silent Dagger", "rarity": "rare"},
            {"id": "sh6", "name": "Eclipse Ring", "rarity": "epic"},
            {"id": "sh7", "name": "Abyss Soul", "rarity": "legendary"},
        ]
    },
    "mono": {
        "id": "mono",
        "name": "Monochrome Case",
        "description": "Премиум кейс в чёрно-белых тонах",
        "price": 50,
        "image": "◼️",
        "items": [
            {"id": "m1", "name": "White Noise", "rarity": "common"},
            {"id": "m2", "name": "Black Mirror", "rarity": "common"},
            {"id": "m3", "name": "Gray Matter", "rarity": "uncommon"},
            {"id": "m4", "name": "Ink Blade", "rarity": "rare"},
            {"id": "m5", "name": "Ivory Crown", "rarity": "epic"},
            {"id": "m6", "name": "Obsidian Heart", "rarity": "legendary"},
            {"id": "m7", "name": "Absolute Zero", "rarity": "legendary"},
        ]
    },
    "void": {
        "id": "void",
        "name": "Void Case",
        "description": "Самый дорогой и ценный кейс",
        "price": 100,
        "image": "🕳️",
        "items": [
            {"id": "v1", "name": "Null Fragment", "rarity": "common"},
            {"id": "v2", "name": "Empty Shell", "rarity": "uncommon"},
            {"id": "v3", "name": "Singularity", "rarity": "rare"},
            {"id": "v4", "name": "Event Horizon", "rarity": "epic"},
            {"id": "v5", "name": "God Particle", "rarity": "legendary"},
            {"id": "v6", "name": "The End", "rarity": "legendary"},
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
    
    # Строим weighted list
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
