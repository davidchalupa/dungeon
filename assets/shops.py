import random
from assets.items import ITEMS


SHOP_CONFIGS = {
    "aldenbrook_blacksmith": {
        "name": "Aldenbrook Blacksmith",
        "blocked_types": {"potion", "ring"},
        "fixed_stock": {
            "dagger": 2,
            "stiletto": 2,
            "crude_sword": 2,
            "longsword": 2,
            "leather_armor": 2,
            "hand_axe": 2,
            "scale_armor": 2,
            "small_shield": 2,
        },
        "random_bonus": {
            "count": 4,
            "levels": {1},
            "types": {"weapon", "armor"},
            "allow_duplicates": True,
        },
    },
}


def build_shop_stock(shop_id: str, rng: random.Random | None = None) -> list[dict]:
    """Builds a fresh mutable stock list: [{"item_id": ..., "qty": ...}, ...]."""
    rand = rng if rng is not None else random
    cfg = SHOP_CONFIGS.get(shop_id)
    if not cfg:
        return []

    blocked = set(cfg.get("blocked_types") or ())
    stock_map: dict[str, int] = {}

    for item_id, qty in (cfg.get("fixed_stock") or {}).items():
        item_data = ITEMS.get(item_id)
        if not item_data or item_data.get("type") in blocked:
            continue
        stock_map[item_id] = stock_map.get(item_id, 0) + int(qty)

    bonus_cfg = cfg.get("random_bonus")
    if bonus_cfg:
        count = int(bonus_cfg.get("count", 0))
        levels = set(bonus_cfg.get("levels") or ())
        allowed_types = set(bonus_cfg.get("types") or ())
        allow_dupes = bool(bonus_cfg.get("allow_duplicates", True))

        pool = [
            item_id
            for item_id, data in ITEMS.items()
            if data.get("type") not in blocked
            and (not levels or data.get("level") in levels)
            and (not allowed_types or data.get("type") in allowed_types)
        ]

        picked: list[str] = []
        for _ in range(count):
            if not pool:
                break
            candidates = pool if allow_dupes else [i for i in pool if i not in picked]
            if not candidates:
                candidates = pool
            chosen = rand.choice(candidates)
            picked.append(chosen)
            stock_map[chosen] = stock_map.get(chosen, 0) + 1

    return [{"item_id": item_id, "qty": qty} for item_id, qty in stock_map.items() if qty > 0]
