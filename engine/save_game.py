from datetime import datetime, timezone
import json
import os
from pathlib import Path
from typing import Any

import pygame

from assets.items import get_item
from engine.common import INVENTORY_SLOTS


SAVES_DIR = Path(__file__).resolve().parent.parent / "saves"
DEFAULT_SLOT = 1
SCHEMA_VERSION = 1

SKIP_HERO_KEYS = {"avatar", "heal_flash"}
SKIP_ITEM_KEYS = {"icon", "surface"}


def get_save_path(slot: int = DEFAULT_SLOT, saves_dir: Path = SAVES_DIR) -> Path:
    """Returns the JSON save file path for `slot` (extensible for multi-slot)."""
    slot_num = int(slot)
    if slot_num < 1:
        raise ValueError(f"Save slot must be >= 1, got {slot!r}")
    return saves_dir / f"slot_{slot_num}.json"


def _sanitize_json_value(value: Any) -> Any:
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, pygame.Surface):
        return None
    if isinstance(value, dict):
        return {
            str(k): _sanitize_json_value(v)
            for k, v in value.items()
            if not isinstance(v, pygame.Surface)
        }
    if isinstance(value, (list, tuple)):
        return [_sanitize_json_value(v) for v in value]
    return str(value)


def _item_to_save_data(item: Any) -> dict[str, Any] | None:
    if item is None:
        return None
    if isinstance(item, str):
        return {"id": item}
    if not isinstance(item, dict):
        return None

    item_id = item.get("id") or item.get("item_id") or item.get("name")
    data: dict[str, Any] = {}
    if item_id is not None:
        data["id"] = item_id

    for k, v in item.items():
        if k in SKIP_ITEM_KEYS or k == "id":
            continue
        if isinstance(v, pygame.Surface):
            continue
        data[k] = _sanitize_json_value(v)
    return data


def _sanitize_shops_data(shops_data: Any) -> dict[str, list[dict[str, Any]]]:
    if not isinstance(shops_data, dict):
        return {}
    clean: dict[str, list[dict[str, Any]]] = {}
    for shop_id, slots in shops_data.items():
        if not isinstance(slots, list):
            continue
        clean_slots: list[dict[str, Any]] = []
        for slot in slots:
            if not isinstance(slot, dict):
                continue
            item_id = slot.get("item_id")
            if not item_id:
                continue
            try:
                qty = int(slot.get("qty", 0))
            except (TypeError, ValueError):
                continue
            if qty > 0:
                clean_slots.append({"item_id": str(item_id), "qty": qty})
        clean[str(shop_id)] = clean_slots
    return clean


def serialize_hero(hero: dict[str, Any]) -> dict[str, Any]:
    """Serializes a party member dict into JSON-safe fields + extensible skills."""
    skills = hero.get("skills")
    if not isinstance(skills, dict):
        skills = {}

    normalized_skills = {
        "weapon": dict(skills.get("weapon") or {}),
        "armor": dict(skills.get("armor") or {}),
        "magic": dict(skills.get("magic") or {}),
        "misc": dict(skills.get("misc") or {}),
    }
    for category, entries in skills.items():
        if category not in normalized_skills and isinstance(entries, dict):
            normalized_skills[category] = dict(entries)

    inventory = [
        _item_to_save_data(slot_item)
        for slot_item in (hero.get("inventory") or [])
    ]

    payload: dict[str, Any] = {
        "name": hero.get("name"),
        "class": hero.get("class"),
        "path": hero.get("path"),
        "level": hero.get("level", 1),
        "exp": hero.get("exp", 0),
        "hp_per_level": hero.get("hp_per_level", 0),
        "mp_per_level": hero.get("mp_per_level", 0),
        "hp": hero.get("hp", 0),
        "max_hp": hero.get("max_hp", 0),
        "mp": hero.get("mp", 0),
        "max_mp": hero.get("max_mp", 0),
        "stats": dict(hero.get("stats") or {}),
        "skills": _sanitize_json_value(normalized_skills),
        "spells": list(hero.get("spells") or []),
        "weapon": _item_to_save_data(hero.get("weapon")),
        "armor": _item_to_save_data(hero.get("armor")),
        "inventory": inventory,
    }

    for k, v in hero.items():
        if k in payload or k in SKIP_HERO_KEYS:
            continue
        if isinstance(v, pygame.Surface):
            continue
        payload[k] = _sanitize_json_value(v)

    return payload


def serialize_level_state(level_state: Any) -> dict[str, Any]:
    """Serializes LevelStateTracker and guarantees an extensible `objects` bucket."""
    if level_state is None:
        return {}
    if hasattr(level_state, "to_save_dict"):
        raw = _sanitize_json_value(level_state.to_save_dict())
    else:
        raw = _sanitize_json_value(level_state)

    if not isinstance(raw, dict):
        return {}

    for _lvl_key, rec in raw.items():
        if not isinstance(rec, dict):
            continue
        rec.setdefault("visited", False)
        rec.setdefault("opponents", {})
        rec.setdefault("objects", {})
        if "chests" in rec and not rec["objects"]:
            rec["objects"] = {
                f"chest:{k}": {"kind": "chest", "state": v}
                for k, v in (rec["chests"] or {}).items()
            }
    return raw


def build_save_payload(
    *,
    world: Any,
    party_members: list[dict[str, Any]],
    party_state: Any,
    clock_state: Any = None,
    exploration_state: Any = None,
    level_state: Any = None,
    shops_data: dict[str, list[dict[str, Any]]] | None = None,
    slot: int = DEFAULT_SLOT,
) -> dict[str, Any]:
    """Builds the full versioned save dictionary."""
    clock_data = None
    if clock_state is not None:
        if hasattr(clock_state, "to_dict"):
            clock_data = _sanitize_json_value(clock_state.to_dict())
        elif isinstance(clock_state, dict):
            clock_data = _sanitize_json_value(clock_state)

    exploration_data = {}
    if exploration_state is not None and hasattr(exploration_state, "to_save_dict"):
        exploration_data = _sanitize_json_value(exploration_state.to_save_dict())

    return {
        "schema_version": SCHEMA_VERSION,
        "slot": int(slot),
        "saved_at": datetime.now(timezone.utc).isoformat(),
        "gold": getattr(party_state, "gold", 0),
        "food_portions": getattr(party_state, "food_portions", 0),
        "clock": clock_data,
        "world": {
            "level_id": getattr(world, "level_id", None),
            "pos_x": getattr(world, "pos_x", 0.0),
            "pos_y": getattr(world, "pos_y", 0.0),
            "dir_x": getattr(world, "dir_x", -1.0),
            "dir_y": getattr(world, "dir_y", 0.0),
            "plane_x": getattr(world, "plane_x", 0.0),
            "plane_y": getattr(world, "plane_y", 0.4),
        },
        "party": [serialize_hero(h) for h in party_members],
        "exploration": exploration_data,
        "levels": serialize_level_state(level_state),
        "shops": _sanitize_shops_data(shops_data),
    }


def save_game(
    *,
    world: Any,
    party_members: list[dict[str, Any]],
    party_state: Any,
    clock_state: Any = None,
    exploration_state: Any = None,
    level_state: Any = None,
    shops_data: dict[str, list[dict[str, Any]]] | None = None,
    slot: int = DEFAULT_SLOT,
    saves_dir: Path = SAVES_DIR,
) -> Path:
    """Atomically writes the current game state to `saves/slot_<slot>.json`."""
    saves_dir.mkdir(parents=True, exist_ok=True)
    target_path = get_save_path(slot=slot, saves_dir=saves_dir)
    temp_path = target_path.with_suffix(".json.tmp")

    payload = build_save_payload(
        world=world,
        party_members=party_members,
        party_state=party_state,
        clock_state=clock_state,
        exploration_state=exploration_state,
        level_state=level_state,
        shops_data=shops_data,
        slot=slot,
    )

    try:
        with temp_path.open("w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2, ensure_ascii=False)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(temp_path, target_path)
    except Exception:
        if temp_path.exists():
            try:
                temp_path.unlink()
            except OSError:
                pass
        raise

    return target_path


def has_save(slot: int = DEFAULT_SLOT, saves_dir: Path = SAVES_DIR) -> bool:
    """Returns True if a save file exists for `slot`."""
    return get_save_path(slot=slot, saves_dir=saves_dir).exists()


def _migrate_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Runs ordered schema migrations up to SCHEMA_VERSION."""
    version = int(payload.get("schema_version", 1))
    data = dict(payload)

    if "shops" not in data or not isinstance(data.get("shops"), dict):
        data["shops"] = {}

    data["schema_version"] = max(version, SCHEMA_VERSION)
    return data


def _hydrate_item(saved_item: Any) -> dict[str, Any] | None:
    if not saved_item:
        return None
    if isinstance(saved_item, str):
        item_id, extra = saved_item, {}
    elif isinstance(saved_item, dict):
        item_id = saved_item.get("id") or saved_item.get("item_id") or saved_item.get("name")
        extra = {k: v for k, v in saved_item.items() if k not in {"id", "item_id"}}
    else:
        return None

    if not item_id:
        return None

    try:
        base = get_item(item_id)
    except KeyError:
        base = None

    if isinstance(base, dict):
        hydrated = dict(base)
        hydrated.update(extra)
        hydrated.setdefault("id", item_id)
        return hydrated

    hydrated = {"id": item_id, "name": str(item_id)}
    hydrated.update(extra)
    return hydrated


def _hydrate_hero(saved_hero: dict[str, Any]) -> dict[str, Any]:
    hero = dict(saved_hero)

    raw_skills = hero.get("skills") if isinstance(hero.get("skills"), dict) else {}
    skills: dict[str, dict[str, Any]] = {
        "weapon": dict(raw_skills.get("weapon") or {}),
        "armor": dict(raw_skills.get("armor") or {}),
        "magic": dict(raw_skills.get("magic") or {}),
        "misc": dict(raw_skills.get("misc") or {}),
    }
    for cat, entries in raw_skills.items():
        if cat not in skills and isinstance(entries, dict):
            skills[cat] = dict(entries)
    hero["skills"] = skills

    hero["stats"] = dict(hero.get("stats") or {})
    hero["spells"] = list(hero.get("spells") or [])
    hero["weapon"] = _hydrate_item(hero.get("weapon"))
    hero["armor"] = _hydrate_item(hero.get("armor"))

    hydrated_inv = [_hydrate_item(slot) for slot in (hero.get("inventory") or [])]
    if len(hydrated_inv) < INVENTORY_SLOTS:
        hydrated_inv.extend([None] * (INVENTORY_SLOTS - len(hydrated_inv)))
    elif len(hydrated_inv) > INVENTORY_SLOTS:
        hydrated_inv = hydrated_inv[:INVENTORY_SLOTS]
    hero["inventory"] = hydrated_inv
    hero["heal_flash"] = 0
    return hero


def load_game(
    *,
    world: Any,
    party_members: list[dict[str, Any]],
    party_state: Any,
    clock_state: Any = None,
    exploration_state: Any = None,
    level_state: Any = None,
    load_shops_fn: Any = None,
    load_level_fn: Any = None,
    initialize_avatars_fn: Any = None,
    slot: int = DEFAULT_SLOT,
    saves_dir: Path = SAVES_DIR,
) -> dict[str, Any]:
    """Loads `saves/slot_<slot>.json` and applies state to live game objects."""
    save_path = get_save_path(slot=slot, saves_dir=saves_dir)
    with save_path.open("r", encoding="utf-8") as fh:
        raw_payload = json.load(fh)

    payload = _migrate_payload(raw_payload)

    party_state.gold = payload.get("gold", getattr(party_state, "gold", 0))
    party_state.food_portions = payload.get(
        "food_portions", getattr(party_state, "food_portions", 0)
    )

    clock_data = payload.get("clock")
    if clock_state is not None and isinstance(clock_data, dict):
        if hasattr(clock_state, "from_dict"):
            clock_state.from_dict(clock_data)
        else:
            for k, v in clock_data.items():
                if hasattr(clock_state, k):
                    setattr(clock_state, k, v)

    levels_data = payload.get("levels") or {}
    if level_state is not None and hasattr(level_state, "from_save_dict"):
        normalized_levels = {}
        for lvl_key, rec in levels_data.items():
            if not isinstance(rec, dict):
                continue
            rec_copy = dict(rec)
            if not rec_copy.get("chests") and isinstance(rec_copy.get("objects"), dict):
                rec_copy["chests"] = {
                    k: v.get("state", v) if isinstance(v, dict) else v
                    for k, v in rec_copy["objects"].items()
                    if isinstance(v, dict) and v.get("kind") == "chest"
                }
            normalized_levels[lvl_key] = rec_copy
        level_state.from_save_dict(normalized_levels)

    exploration_data = payload.get("exploration") or {}
    if exploration_state is not None and hasattr(exploration_state, "from_save_dict"):
        exploration_state.from_save_dict(exploration_data)

    shops_data = _sanitize_shops_data(payload.get("shops"))
    if callable(load_shops_fn):
        load_shops_fn(shops_data)

    saved_party = payload.get("party") or []
    hydrated_party = [_hydrate_hero(h) for h in saved_party]
    if hydrated_party:
        party_members[:] = hydrated_party
    if callable(initialize_avatars_fn):
        initialize_avatars_fn()

    world_data = payload.get("world") or {}
    target_level_id = world_data.get("level_id", getattr(world, "level_id", 1))
    spawn = {
        "x": float(world_data.get("pos_x", getattr(world, "pos_x", 1.5))),
        "y": float(world_data.get("pos_y", getattr(world, "pos_y", 1.5))),
        "dir_x": float(world_data.get("dir_x", -1.0)),
        "dir_y": float(world_data.get("dir_y", 0.0)),
    }

    if callable(load_level_fn):
        load_level_fn(target_level_id, spawn=spawn, level_state=level_state)

    if "plane_x" in world_data and hasattr(world, "plane_x"):
        world.plane_x = float(world_data["plane_x"])
    if "plane_y" in world_data and hasattr(world, "plane_y"):
        world.plane_y = float(world_data["plane_y"])

    party_state.combat_message = f"Loaded save from {save_path.name}."
    return payload
