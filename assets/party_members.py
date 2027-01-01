import pygame
from assets.items import get_item
from engine.common import INVENTORY_SLOTS


BASE_STAT_VALUE = 15

BASE_HP_PER_LEVEL = {
    "Warrior": 10,
    "Ranger": 8,
    "Mage": 5,
}

BASE_MP_PER_LEVEL = {
    "Mage": 9,
    "Ranger": 3,
}


def get_strength_attack_bonus(strength: int) -> int:
    """Returns bonus attack damage from Strength (+1 at 20, +1 per 5 above 20)."""
    if strength < 20:
        return 0
    return 1 + (strength - 20) // 5


def get_hp_per_level(hero: dict) -> int:
    """Calculates HP per level from class baseline at 15 Endurance + 1 per 5 points."""
    hero_class = hero.get("class", "")
    base_hp = BASE_HP_PER_LEVEL.get(hero_class, hero.get("hp_per_level", 8))
    endurance = hero.get("stats", {}).get("endurance", BASE_STAT_VALUE)
    bonus = (endurance - BASE_STAT_VALUE) // 5
    return max(1, base_hp + bonus)


def get_mp_per_level(hero: dict) -> int:
    """Calculates MP per level from class baseline at 15 Intellect + 1 per 5 points."""
    hero_class = hero.get("class", "")
    if hero_class not in BASE_MP_PER_LEVEL:
        return 0
    base_mp = BASE_MP_PER_LEVEL[hero_class]
    intellect = hero.get("stats", {}).get("intellect", BASE_STAT_VALUE)
    bonus = (intellect - BASE_STAT_VALUE) // 5
    return max(0, base_mp + bonus)


def get_exp_for_next_level(level: int) -> int:
    """Returns cumulative EXP required to advance from `level` to `level + 1`."""
    return level * (level + 1) * 500


party_members = [
    {
        "name": "Thorne",
        "class": "Warrior",
        "path": "images/male-warrior.jpg",
        "level": 1,
        "exp": 0,
        "hp_per_level": 10,
        "mp_per_level": 0,
        "hp": 10,
        "max_hp": 10,
        "mp": 0,
        "max_mp": 0,
        "stats": {
            "strength": 20,
            "intellect": 10,
            "endurance": 15,
            "speed": 15,
        },
        "weapon": get_item("crude_sword"),
        "armor": get_item("scale_armor"),
        "spells": [],
        "inventory": [None] * INVENTORY_SLOTS,
    },
    {
        "name": "Lyra",
        "class": "Mage",
        "path": "images/female-mage.jpg",
        "level": 1,
        "exp": 0,
        "hp_per_level": 5,
        "mp_per_level": 10,
        "hp": 5,
        "max_hp": 5,
        "mp": 10,
        "max_mp": 10,
        "stats": {
            "strength": 10,
            "intellect": 20,
            "endurance": 15,
            "speed": 15,
        },
        "weapon": get_item("dagger"),
        "armor": get_item("leather_armor"),
        "spells": ["Magic Arrow", "Heal"],
        "inventory": [get_item("bronze_ring"), None, None, None, None, None, None, None, None, None],
    },
    {
        "name": "Reece",
        "class": "Warrior",
        "path": "images/male-warrior-2.jpg",
        "level": 1,
        "exp": 0,
        "hp_per_level": 10,
        "mp_per_level": 0,
        "hp": 10,
        "max_hp": 10,
        "mp": 0,
        "max_mp": 0,
        "stats": {
            "strength": 20,
            "intellect": 10,
            "endurance": 15,
            "speed": 15,
        },
        "weapon": get_item("crude_sword"),
        "armor": get_item("scale_armor"),
        "spells": [],
        "inventory": [None] * INVENTORY_SLOTS,
    },
    {
        "name": "Vesper",
        "class": "Ranger",
        "path": "images/female-ranger.jpg",
        "level": 1,
        "exp": 0,
        "hp_per_level": 8,
        "mp_per_level": 3,
        "hp": 8,
        "max_hp": 8,
        "mp": 3,
        "max_mp": 3,
        "stats": {
            "strength": 15,
            "intellect": 15,
            "endurance": 15,
            "speed": 15,
        },
        "weapon": get_item("crude_sword"),
        "armor": get_item("scale_armor"),
        "spells": ["Magic Arrow", "Heal"],
        "inventory": [None] * INVENTORY_SLOTS,
    },
]


def get_class_abbrev_str(allowed_classes):
    """Converts a list of allowed class names into W, R, M format."""
    if not allowed_classes:
        return "None"
    abbrevs = []
    for c in allowed_classes:
        c_lower = c.lower()
        if "warrior" in c_lower:
            abbrevs.append("W")
        elif "ranger" in c_lower:
            abbrevs.append("R")
        elif "mage" in c_lower:
            abbrevs.append("M")
    return ", ".join(abbrevs)


HERO_PORTRAIT_SIZE = 96


def initialize_hero_avatars():
    for hero in party_members:
        hero["heal_flash"] = 0
        hero.setdefault("stats", {})
        for stat_key in ("strength", "intellect", "endurance", "speed"):
            hero["stats"].setdefault(stat_key, BASE_STAT_VALUE)

        # Derive per-level rates from the hero's own attributes + class baseline
        hero["hp_per_level"] = get_hp_per_level(hero)
        hero["mp_per_level"] = get_mp_per_level(hero)
        hero["max_hp"] = hero["level"] * hero["hp_per_level"]
        hero["max_mp"] = hero["level"] * hero["mp_per_level"]
        hero["hp"] = min(hero["hp"], hero["max_hp"])
        hero["mp"] = min(hero["mp"], hero["max_mp"])

        try:
            surf = pygame.image.load(hero["path"]).convert_alpha()
            hero["avatar"] = pygame.transform.scale(surf, (HERO_PORTRAIT_SIZE, HERO_PORTRAIT_SIZE))
        except Exception:
            fallback = pygame.Surface((HERO_PORTRAIT_SIZE, HERO_PORTRAIT_SIZE))
            fallback.fill((100, 100, 120))
            hero["avatar"] = fallback
