"""Loads level definitions from JSON files and compiles character grids for the engine."""

from pathlib import Path
import json
import numpy as np
import math
import random

from assets import cell_types
from assets.cell_types import CellSpec, parse_legend
from assets.items import roll_chest_loot
from engine.floor_and_sky import build_floor_luts, surface_to_array
from engine.textures.floor_textures import FLOOR_TEXTURES
from assets.enemies import ENEMY_STATS
from assets.items import ITEMS, get_item

import engine.combat as combat
import engine.movement as movement


LEVELS_DIR = Path(__file__).resolve().parent / "levels"


def _to_frames(entry):
    return entry if isinstance(entry, list) else [entry]


FLOOR_ARRAYS: dict[str, list[np.ndarray]] = {
    key: [surface_to_array(frame) for frame in _to_frames(entry)]
    for key, entry in FLOOR_TEXTURES.items()
}


# Simplified resolve functions to just validate strings
def resolve_wall_texture_key(raw_key: str | None, fallback: str = "mossy_stone") -> str:
    if isinstance(raw_key, str):
        return raw_key
    return fallback

def resolve_floor_texture_key(raw_key: str | None, fallback: str | None = None) -> str | None:
    if isinstance(raw_key, str):
        return raw_key
    return fallback


def load_levels_from_dir(levels_dir: Path = LEVELS_DIR) -> dict[int, dict]:
    """Loads all *.json level files in levels_dir, keyed by integer level 'id'."""
    levels: dict[int, dict] = {}
    if not levels_dir.exists():
        return levels

    for path in sorted(levels_dir.glob("*.json")):
        with path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
        level_id = int(data["id"])
        levels[level_id] = data
    return levels


def compile_level(level_data: dict) -> dict:
    """Compiles a raw level dict (from JSON or legacy Python) into runtime structures."""
    rows = level_data["map"]
    if not rows or not isinstance(rows[0], str):
        # Support legacy list[list[int]] if ever passed
        numeric_map = [list(r) for r in rows]
        solid_grid = [[cell_types.is_wall(cell) for cell in r] for r in numeric_map]
        wall_tex_grid = [[None for _ in r] for r in numeric_map]
        floor_tex_grid = [[None for _ in r] for r in numeric_map]
        actions_by_cell = {}
        step_actions_by_cell = {}
        foliage_cells = []
    else:
        legend = parse_legend(level_data.get("legend"))
        default_wall_key = resolve_wall_texture_key(
            level_data.get("default_wall", level_data.get("texture_id", "mossy_stone"))
        )
        default_floor_key = resolve_floor_texture_key(
            level_data.get("default_floor", level_data.get("floor_texture_id")),
            fallback=None,
        )

        numeric_map: list[list[int]] = []
        solid_grid: list[list[bool]] = []
        wall_tex_grid: list[list[str | None]] = []
        floor_tex_grid: list[list[str | None]] = []
        actions_by_cell: dict[tuple[int, int], dict] = {}
        step_actions_by_cell: dict[tuple[int, int], dict] = {}
        door_cells: set[tuple[int, int]] = set()
        foliage_cells: list[tuple[int, int, CellSpec]] = []

        for y, row in enumerate(rows):
            num_row: list[int] = []
            s_row: list[bool] = []
            w_row: list[str | None] = []
            f_row: list[str | None] = []
            for x, ch in enumerate(row):
                spec = legend.get(ch)
                if spec is None:
                    raise ValueError(
                        f"Unknown map character {ch!r} at ({x}, {y}) in level {level_data.get('name')}"
                    )

                is_solid = spec.is_solid()
                num_row.append(1 if is_solid else 0)
                s_row.append(is_solid)
                if spec.kind == "door":
                    door_cells.add((x, y))

                if is_solid:
                    w_key = resolve_wall_texture_key(spec.wall_texture, fallback=default_wall_key)
                else:
                    w_key = None
                w_row.append(w_key)

                if spec.kind == "water":
                    f_key = resolve_floor_texture_key(spec.floor_texture, fallback="water")
                else:
                    f_key = resolve_floor_texture_key(spec.floor_texture, fallback=default_floor_key)
                f_row.append(f_key)

                if spec.action:
                    actions_by_cell[(x, y)] = spec.action
                if spec.step_action:
                    step_actions_by_cell[(x, y)] = spec.step_action
                if spec.prop:
                    foliage_cells.append((x, y, spec))

            numeric_map.append(num_row)
            solid_grid.append(s_row)
            wall_tex_grid.append(w_row)
            floor_tex_grid.append(f_row)

        # Merge explicit "doors" dict from JSON if present (e.g. {"5,3": "blacksmith"} or {"(5,3)": ...})
        for raw_coord, action_val in (level_data.get("doors") or {}).items():
            if isinstance(raw_coord, tuple):
                cx, cy = raw_coord
            else:
                cleaned = str(raw_coord).strip("() ")
                cx_s, cy_s = cleaned.split(",")
                cx, cy = int(cx_s), int(cy_s)
            if isinstance(action_val, str):
                actions_by_cell[(cx, cy)] = {"type": "open_ui", "ui": action_val}
            elif isinstance(action_val, dict):
                actions_by_cell[(cx, cy)] = action_val

    # Build floor LUTs keyed by floor texture name instead of hardcoded 0 / 2
    used_floor_keys: list[str] = []
    for row in floor_tex_grid:
        for fk in row:
            if fk and fk in FLOOR_ARRAYS and fk not in used_floor_keys:
                used_floor_keys.append(fk)

    floor_kind_lut = None
    floor_luts: list = []
    if used_floor_keys and floor_tex_grid:
        max_w = max(len(row) for row in floor_tex_grid)
        key_to_idx = {fk: idx for idx, fk in enumerate(used_floor_keys)}
        id_grid = np.array(
            [
                [key_to_idx.get(fk, -1) for fk in row] + [-1] * (max_w - len(row))
                for row in floor_tex_grid
            ],
            dtype=np.int32,
        )
        tex_arrays_by_idx = {idx: FLOOR_ARRAYS[fk] for fk, idx in key_to_idx.items()}
        floor_kind_lut, floor_luts = build_floor_luts(id_grid, tex_arrays_by_idx)

    row_lengths = {len(r) for r in numeric_map}
    if len(row_lengths) > 1:
        raise ValueError(
            f"Ragged map rows in level {level_data.get('name', '?')}: lengths {sorted(row_lengths)}"
        )

    return {
        "name": level_data.get("name", f"Level {level_data.get('id', '?')}"),
        "sky": bool(level_data.get("sky", False)),
        "default_wall": resolve_wall_texture_key(
            level_data.get("default_wall", level_data.get("texture_id", "mossy_stone"))
        ),
        "world_map": numeric_map,
        "solid_grid": solid_grid,
        "wall_tex_grid": wall_tex_grid,
        "floor_tex_grid": floor_tex_grid,
        "actions_by_cell": actions_by_cell,
        "door_cells": door_cells,
        "step_actions_by_cell": step_actions_by_cell,
        "foliage_cells": foliage_cells,
        "floor_kind_lut": floor_kind_lut,
        "floor_luts": floor_luts,
        "init_pos": dict(level_data.get("init_pos", {"x": 1.5, "y": 1.5})),
        "opponents": list(level_data.get("opponents", [])),
        "chests": list(level_data.get("chests", [])),
        "entrances": list(level_data.get("entrances", [])),
    }


RAW_LEVELS: dict[int, dict] = load_levels_from_dir()

# ==========================================
# LEVEL & GAMEPLAY HELPERS
# ==========================================
def _expand_opponents(opponent_list):
    """Merges shorthand opponent data with global stats."""
    expanded = []
    for idx, opp in enumerate(opponent_list):
        full_opp = dict(ENEMY_STATS[opp["type"]])
        full_opp.update({k: v for k, v in opp.items() if k != "type"})
        full_opp["type"] = opp["type"]
        full_opp["spawn_key"] = f"{opp['type']}#{idx}@{round(float(opp['x']), 2)}:{round(float(opp['y']), 2)}"
        if "alive" not in full_opp:
            full_opp["alive"] = True
        expanded.append(full_opp)
    return expanded


def _expand_chests(chest_list):
    """Fills chest shorthand with randomized gold and items at level load."""
    expanded = []
    for chest in chest_list:
        count = int(chest.get("item_count", 3))
        item_level = chest.get("item_level")
        item_levels = chest.get("item_levels")
        allowed_types = chest.get("allowed_types")
        allow_duplicates = chest.get("allow_duplicates", False)

        if item_level is not None or item_levels is not None:
            items = roll_chest_loot({
                "item_count": count,
                "item_level": item_level if item_level is not None else 1,
                "item_levels": item_levels,
                "allowed_types": allowed_types,
                "allow_duplicates": allow_duplicates,
            })
        else:
            pool = chest.get("item_pool") or list(ITEMS.keys())
            pick_count = min(count, len(pool))
            items = [get_item(item_id) for item_id in random.sample(pool, pick_count)]

        entry = {
            "x": chest["x"],
            "y": chest["y"],
            "gold": random.randint(*chest.get("gold_range", (0, 0))),
            "items": items,
            "open": False,
        }
        if "spawn_key" in chest:
            entry["spawn_key"] = chest["spawn_key"]
        expanded.append(entry)
    return expanded


def _apply_orientation(world, dir_x: float, dir_y: float):
    """Sets normalized facing vector and perpendicular camera plane."""
    length = math.hypot(dir_x, dir_y)
    if length <= 1e-6:
        dir_x, dir_y = -1.0, 0.0
    else:
        dir_x, dir_y = dir_x / length, dir_y / length

    plane_scale = 0.4
    world.dir_x = dir_x
    world.dir_y = dir_y
    world.plane_x = dir_y * plane_scale
    world.plane_y = -dir_x * plane_scale


def load_level(
    world,
    combat_state,
    party_state,
    level_id,
    spawn: dict | None = None,
    level_state=None,
):
    raw_level = RAW_LEVELS[level_id]
    compiled = compile_level(raw_level)
    world_map = compiled["world_map"]

    combat.WORLD_MAP = world_map
    combat.SOLID_GRID = compiled["solid_grid"]
    combat.FLOOR_TEX_GRID = compiled["floor_tex_grid"]

    world.level_id = level_id
    world.level_data = raw_level
    world.world_map = world_map
    world.solid_grid = compiled["solid_grid"]
    world.wall_tex_grid = compiled["wall_tex_grid"]
    world.floor_tex_grid = compiled.get("floor_tex_grid")
    world.entrances = compiled.get("entrances", [])
    world.actions_by_cell = compiled["actions_by_cell"]
    world.step_actions_by_cell = compiled["step_actions_by_cell"]
    world.door_cells = compiled.get("door_cells", set())
    world.active_texture_id = resolve_wall_texture_key(
        raw_level.get("default_wall", raw_level.get("texture_id", compiled["default_wall"])),
        fallback=compiled["default_wall"],
    )

    init_pos = compiled["init_pos"]
    if spawn:
        world.pos_x = float(spawn.get("x", init_pos["x"]))
        world.pos_y = float(spawn.get("y", init_pos["y"]))
        if "dir_x" in spawn or "dir_y" in spawn:
            _apply_orientation(
                world,
                float(spawn.get("dir_x", -1.0)),
                float(spawn.get("dir_y", 0.0)),
            )
        else:
            _apply_orientation(world, -1.0, 0.0)
    else:
        world.pos_x = float(init_pos["x"])
        world.pos_y = float(init_pos["y"])
        _apply_orientation(world, -1.0, 0.0)

    world.opponents = _expand_opponents(compiled["opponents"])
    world.chests = _expand_chests(compiled["chests"])
    if level_state is not None:
        level_state.sync_opponents(level_id, world.opponents)
        level_state.sync_chests(level_id, world.chests)

    movement.SOLID_GRID = world.solid_grid
    movement.CHEST_COLLIDERS = [(c["x"], c["y"]) for c in world.chests]

    ## Register warp cells as pits. These are non-solid but should block walking (pit floor).
    PIT_COLLIDERS = []
    for cell, action in compiled.get("actions_by_cell", {}).items():
        if isinstance(action, dict) and action.get("type") == "warp":
            PIT_COLLIDERS.append(cell)  # e.g., (12, 4)
    movement.PIT_COLLIDERS = tuple(PIT_COLLIDERS)  # or keep as list; movement.py reads it directly

    combat_state.in_combat = False
    combat_state.current_opponent = None
    party_state.combat_message = "Exploring the dungeon... Press [R] to Rest."

    world.floor_kind_lut = compiled["floor_kind_lut"]
    world.floor_luts = compiled["floor_luts"]
    world.last_step_cell = (int(world.pos_x), int(world.pos_y))
