from datetime import datetime, timezone
import json
import os
from pathlib import Path
from typing import Any

import pygame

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

    # Preserve any extra custom hero fields while stripping runtime surfaces/flags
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
        # Keep backward-compatible chest entries if present in memory records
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
    }


def save_game(
    *,
    world: Any,
    party_members: list[dict[str, Any]],
    party_state: Any,
    clock_state: Any = None,
    exploration_state: Any = None,
    level_state: Any = None,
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
        slot=slot,
    )

    with temp_path.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, ensure_ascii=False)
        fh.flush()
        os.fsync(fh.fileno())

    os.replace(temp_path, target_path)
    return target_path
