"""Loads level definitions from JSON files and compiles character grids for the engine."""

from pathlib import Path
import json
import numpy as np

from assets import cell_types
from assets.cell_types import CellSpec, parse_legend
from engine.floor_and_sky import build_floor_luts, surface_to_array
from engine.textures.wall_textures import LEGACY_WALL_TEXTURE_KEYS, WALL_TEXTURES
from engine.textures.floor_textures import FLOOR_TEXTURES, LEGACY_FLOOR_TEXTURE_KEYS

LEVELS_DIR = Path(__file__).resolve().parent / "levels"


def _to_frames(entry):
    return entry if isinstance(entry, list) else [entry]


FLOOR_ARRAYS: dict[str, list[np.ndarray]] = {
    key: [surface_to_array(frame) for frame in _to_frames(entry)]
    for key, entry in FLOOR_TEXTURES.items()
}


def resolve_wall_texture_key(raw_key: str | int | None, fallback: str = "mossy_stone") -> str:
    if isinstance(raw_key, int):
        return LEGACY_WALL_TEXTURE_KEYS.get(raw_key, fallback)
    if isinstance(raw_key, str) and raw_key in WALL_TEXTURES:
        return raw_key
    return fallback


def resolve_floor_texture_key(raw_key: str | int | None, fallback: str | None = None) -> str | None:
    if isinstance(raw_key, int):
        return LEGACY_FLOOR_TEXTURE_KEYS.get(raw_key, fallback)
    if isinstance(raw_key, str) and raw_key in FLOOR_TEXTURES:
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

                num_row.append(
                    spec.legacy_id if spec.legacy_id is not None else cell_types.CellType.EMPTY
                )

                is_solid = spec.is_solid()
                s_row.append(is_solid)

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
        "step_actions_by_cell": step_actions_by_cell,
        "foliage_cells": foliage_cells,
        "floor_kind_lut": floor_kind_lut,
        "floor_luts": floor_luts,
        "init_pos": dict(level_data.get("init_pos", {"x": 1.5, "y": 1.5})),
        "opponents": list(level_data.get("opponents", [])),
        "chests": list(level_data.get("chests", [])),
        "entrances": list(level_data.get("entrances", [])),
    }
