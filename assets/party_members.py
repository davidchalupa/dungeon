import pygame
from assets.items import get_item

BASE_STAT_VALUE = 15

CLASS_STAT_OVERRIDES = {
    "Warrior": {"strength": 20, "intellect": 10},
    "Mage": {"strength": 10, "intellect": 20},
}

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


def get_default_stats(hero_class):
    """Returns default core attributes for a hero class."""
    stats = {
        "strength": BASE_STAT_VALUE,
        "intellect": BASE_STAT_VALUE,
        "endurance": BASE_STAT_VALUE,
        "speed": BASE_STAT_VALUE,
    }
    stats.update(CLASS_STAT_OVERRIDES.get(hero_class, {}))
    return stats


def get_exp_for_next_level(level: int) -> int:
    """Returns cumulative EXP required to advance from `level` to `level + 1`."""
    return level * (level + 1) * 500


def apply_exp_and_level_up(hero: dict, exp_amount: int) -> int:
    """Adds `exp_amount`, levels up as many times as earned, and updates HP/MP.

    Returns the number of levels gained.
    """
    if exp_amount <= 0:
        return 0

    hero["exp"] = hero.get("exp", 0) + exp_amount
    levels_gained = 0

    while hero["exp"] >= get_exp_for_next_level(hero.get("level", 1)):
        hero["level"] = hero.get("level", 1) + 1
        levels_gained += 1

        hp_gain = get_hp_per_level(hero)
        mp_gain = get_mp_per_level(hero)

        hero["hp_per_level"] = hp_gain
        hero["mp_per_level"] = mp_gain

        hero["max_hp"] = hero.get("max_hp", 0) + hp_gain
        hero["max_mp"] = hero.get("max_mp", 0) + mp_gain

        # Restore gained HP/MP without exceeding new caps (keeps fainted heroes at 0 HP)
        if hero.get("hp", 0) > 0:
            hero["hp"] = min(hero["max_hp"], hero["hp"] + hp_gain)
        if hero.get("max_mp", 0) > 0:
            hero["mp"] = min(hero["max_mp"], hero.get("mp", 0) + mp_gain)

    return levels_gained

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
        "stats": get_default_stats("Warrior"),
        "weapon": get_item("crude_sword"),
        "armor": get_item("scale_armor"),
        "spells": [],
        "inventory": [None] * 10,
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
        "stats": get_default_stats("Mage"),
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
        "stats": get_default_stats("Warrior"),
        "weapon": get_item("crude_sword"),
        "armor": get_item("scale_armor"),
        "spells": [],
        "inventory": [None] * 10,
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
        "stats": get_default_stats("Ranger"),
        "weapon": get_item("crude_sword"),
        "armor": get_item("scale_armor"),
        "spells": ["Magic Arrow", "Heal"],
        "inventory": [None] * 10,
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
        defaults = get_default_stats(hero.get("class", ""))
        hero.setdefault("stats", {})
        for stat_key, default_val in defaults.items():
            hero["stats"].setdefault(stat_key, default_val)

        # Calculate stats based on level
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
