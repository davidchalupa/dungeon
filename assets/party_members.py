import pygame
from assets.items import get_item

BASE_STAT_VALUE = 15

CLASS_STAT_OVERRIDES = {
    "Warrior": {"strength": 20, "intellect": 10},
    "Mage": {"strength": 10, "intellect": 20},
}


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
