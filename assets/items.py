import random
import pygame


# ==========================================
# ITEM TEMPLATES & ASSETS REGISTRY
# ==========================================
ITEMS = {
    "crude_sword": {
        "name": "Crude sword",
        "type": "weapon",
        "level": 1,
        "two_handed": False,
        "min_atk": 4,
        "max_atk": 8,
        "allowed_classes": ["Warrior", "Ranger"],  # W, R
        "path": "images/crudesword.png",
        "price": 50,
    },
    "longsword": {
        "name": "Longsword",
        "type": "weapon",
        "level": 1,
        "two_handed": False,
        "min_atk": 6,
        "max_atk": 10,
        "allowed_classes": ["Warrior", "Ranger"],  # W, R
        "path": "images/longsword.png",
        "price": 120,
    },
    "iron_broadsword": {
        "name": "Iron broadsword",
        "type": "weapon",
        "level": 2,
        "two_handed": False,
        "min_atk": 9,
        "max_atk": 14,
        "allowed_classes": ["Warrior", "Ranger"],  # W, R
        "path": "images/iron-broadsword.png",
        "price": 300,
    },
    "dagger": {
        "name": "Dagger",
        "type": "weapon",
        "level": 1,
        "two_handed": False,
        "min_atk": 2,
        "max_atk": 4,
        "allowed_classes": ["Warrior", "Ranger", "Mage"],  # W, R, M (All)
        "path": "images/dagger.png",
        "price": 40,
    },
    "stiletto": {
        "name": "Stiletto",
        "type": "weapon",
        "level": 1,
        "two_handed": False,
        "min_atk": 2,
        "max_atk": 8,
        "allowed_classes": ["Warrior", "Ranger", "Mage"],  # W, R, M (All)
        "path": "images/stiletto.png",
        "price": 120,
    },
    "crystal_dagger": {
        "name": "Crystal dagger",
        "type": "weapon",
        "level": 2,
        "two_handed": False,
        "min_atk": 5,
        "max_atk": 9,
        "allowed_classes": ["Warrior", "Ranger", "Mage"],  # W, R, M (All)
        "path": "images/crystal-dagger.png",
        "price": 300,
    },
    "leather_armor": {
        "name": "Leather Armor",
        "type": "armor",
        "level": 1,
        "min_def": 2,
        "max_def": 3,
        "allowed_classes": ["Warrior", "Ranger", "Mage"],  # W, R, M (All)
        "path": "images/leather-armor.png",
        "price": 60,
    },
    "scale_armor": {
        "name": "Scale Armor",
        "type": "armor",
        "level": 1,
        "min_def": 3,
        "max_def": 5,
        "allowed_classes": ["Warrior", "Ranger"],  # W, R
        "path": "images/scale-armor.png",
        "price": 150,
    },
    "steel_scale_armor": {
        "name": "Steel Scale Armor",
        "type": "armor",
        "level": 2,
        "min_def": 5,
        "max_def": 7,
        "allowed_classes": ["Warrior", "Ranger"],  # W, R
        "path": "images/steel-scale-armor.png",
        "price": 400,
    },
    "bronze_ring": {
        "name": "Bronze Ring",
        "type": "ring",
        "level": 1,
        "allowed_classes": ["Warrior", "Ranger", "Mage"],  # All classes
        "path": "images/bronzering.png",
        "price": 50,
    },
    "small_shield": {
        "name": "Small shield",
        "type": "shield",
        "level": 1,
        "min_def": 1,
        "max_def": 2,
        "allowed_classes": ["Warrior"],  # W only
        "path": "images/small-shield.png",
        "price": 40,
    },
    "bardiche": {
        "name": "Bardiche",
        "type": "weapon",
        "level": 1,
        "two_handed": True,
        "min_atk": 6,
        "max_atk": 16,
        "allowed_classes": ["Warrior", "Ranger"],
        "path": "images/bardiche.png",
        "price": 180,
    },
    "hand_axe": {
        "name": "Hand axe",
        "type": "weapon",
        "level": 1,
        "two_handed": False,
        "min_atk": 7,
        "max_atk": 10,
        "allowed_classes": ["Warrior", "Ranger"],
        "path": "images/hand-axe.png",
        "price": 130,
    },
    "broad_axe": {
        "name": "Broad axe",
        "type": "weapon",
        "level": 2,
        "two_handed": False,
        "min_atk": 9,
        "max_atk": 13,
        "allowed_classes": ["Warrior", "Ranger"],
        "path": "images/broad-axe.png",
        "price": 260,
    },
    "nunchaku": {
        "name": "Nunchaku",
        "type": "weapon",
        "level": 1,
        "two_handed": True,
        "min_atk": 4,
        "max_atk": 12,
        "allowed_classes": ["Warrior"],
        "path": "images/nunchaku.png",
        "price": 100,
    },
    "sharpened_staff": {
        "name": "Sharpened staff",
        "type": "weapon",
        "level": 1,
        "two_handed": True,
        "min_atk": 2,
        "max_atk": 10,
        "allowed_classes": ["Warrior", "Ranger"],  # W, R
        "path": "images/sharpened-staff.png",
        "price": 80,
    },
    "healing_potion": {
        "name": "Healing potion",
        "type": "potion",
        "level": 1,
        "heal": 10,
        "allowed_classes": ["Warrior", "Ranger", "Mage"],
        "path": "images/healing-potion.png",
        "price": 10,
    },
    "mana_potion": {
        "name": "Mana potion",
        "type": "potion",
        "level": 1,
        "mana": 10,
        "allowed_classes": ["Warrior", "Ranger", "Mage"],
        "path": "images/mana-potion.png",
        "price": 10,
    },
    "poison-antidote": {
        "name": "Poison antidote",
        "type": "potion",
        "level": 1,
        "allowed_classes": ["Warrior", "Ranger", "Mage"],
        "path": "images/poison-antidote.png",
        "price": 50,
    },
}

ITEM_ICONS = {}
_FALLBACK_ICON = None


def get_item(item_id: str) -> dict:
    """Returns a fresh data-only instance copy of an item by its internal ID."""
    if item_id not in ITEMS:
        raise KeyError(f"Unknown item_id: '{item_id}'")

    item = ITEMS[item_id].copy()
    item["id"] = item_id
    return item


def get_items_by_level(level: int, item_type: str | None = None) -> list[str]:
    """Returns item IDs matching `level` (and optional `type`)."""
    return [
        item_id
        for item_id, data in ITEMS.items()
        if data.get("level") == level
        and (item_type is None or data.get("type") == item_type)
    ]


def roll_chest_loot(
    chest_cfg: dict,
    rng: random.Random | None = None,
) -> list[dict]:
    """Generates loot items from a per-chest config dict.

    Expected keys:
      - `item_count`: int (number of items to roll)
      - `item_level`: int (default level for all items in this chest)
      - optional `item_levels`: list[int] (per-slot override if you want mixed tiers)
      - optional `allowed_types`: list[str] (e.g. ["weapon", "armor", "potion"])
      - optional `allow_duplicates`: bool (default True)
    """
    rand = rng if rng is not None else random
    count = max(0, int(chest_cfg.get("item_count", 1)))
    default_level = int(chest_cfg.get("item_level", 1))
    slot_levels = chest_cfg.get("item_levels") or []
    allowed_types = chest_cfg.get("allowed_types")

    picked_ids: list[str] = []
    for i in range(count):
        lvl = int(slot_levels[i]) if i < len(slot_levels) else default_level
        pool = [
            item_id
            for item_id, data in ITEMS.items()
            if data.get("level") == lvl
            and (allowed_types is None or data.get("type") in allowed_types)
        ]
        if not pool:
            continue
        if not chest_cfg.get("allow_duplicates", True):
            remaining = [iid for iid in pool if iid not in picked_ids]
            if remaining:
                pool = remaining
        picked_ids.append(rand.choice(pool))

    return [get_item(item_id) for item_id in picked_ids]


def get_item_icon(item: dict) -> pygame.Surface:
    """Returns the preloaded icon surface for an item dict."""
    global _FALLBACK_ICON
    item_id = item.get("id")
    if item_id in ITEM_ICONS:
        return ITEM_ICONS[item_id]

    if _FALLBACK_ICON is None:
        _FALLBACK_ICON = pygame.Surface((34, 34))
        _FALLBACK_ICON.fill((140, 140, 160))
    return _FALLBACK_ICON


def initialize_item_assets():
    """Loads item icon surfaces AFTER pygame.display.set_mode() has been called."""
    for item_id, item_data in ITEMS.items():
        try:
            surf = pygame.image.load(item_data["path"]).convert_alpha()
            ITEM_ICONS[item_id] = pygame.transform.scale(surf, (34, 34))
        except Exception as e:
            print(f"Failed to load '{item_id}' ({item_data['path']}): {e}")
            fallback = pygame.Surface((34, 34))
            fallback.fill((140, 140, 160))
            ITEM_ICONS[item_id] = fallback
