"""Cell definitions, character-legend parsing, and transition/interaction specs."""

from dataclasses import dataclass, field


class CellType(int):
    """Numeric cell IDs used by existing raycasting, movement, and map subsystems."""

    EMPTY = 0
    BRICK_WALL = 1
    WATER = 2
    STONE_WALL = 3
    SHOP_DOOR = 4
    SHOP_WALL = 6
    TOWN_DOOR = 7
    TOWN_GATE = 8
    CAVERN_LADDER = 10


WALL_TYPES = {CellType.BRICK_WALL, CellType.STONE_WALL, CellType.SHOP_WALL, CellType.CAVERN_LADDER}
DOOR_TYPES = {CellType.SHOP_DOOR, CellType.TOWN_DOOR, CellType.TOWN_GATE}
SOLID_WALLS = WALL_TYPES | DOOR_TYPES
INTERACTABLE_TYPES = DOOR_TYPES


@dataclass(frozen=True)
class CellSpec:
    """Describes how a single map character behaves and renders."""

    char: str
    kind: str = "floor"  # "floor" | "wall" | "water" | "door" | "foliage"
    solid: bool | None = None
    wall_texture: str | None = None
    floor_texture: str | None = None
    prop: str | None = None  # e.g. "tree", "bush" for outdoor/foliage cells
    action: dict = field(default_factory=dict)       # triggered on interact ([SPACE])
    step_action: dict = field(default_factory=dict)  # triggered on stepping into cell
    legacy_id: int | None = None

    def is_solid(self) -> bool:
        if self.solid is not None:
            return self.solid
        return self.kind in ("wall", "door")

    def is_interactable(self) -> bool:
        return bool(self.action) or self.kind == "door"


def default_legend() -> dict[str, CellSpec]:
    """Fallback legend matching existing numeric level maps."""
    return {
        ".": CellSpec(char=".", kind="floor", solid=False, floor_texture="cobblestone", legacy_id=CellType.EMPTY),
        "0": CellSpec(char="0", kind="floor", solid=False, floor_texture="cobblestone", legacy_id=CellType.EMPTY),
        "1": CellSpec(char="1", kind="wall", solid=True, wall_texture="brick", legacy_id=CellType.BRICK_WALL),
        "2": CellSpec(char="2", kind="water", solid=False, floor_texture="water", legacy_id=CellType.WATER),
        "3": CellSpec(char="3", kind="wall", solid=True, wall_texture="mossy_stone", legacy_id=CellType.STONE_WALL),
        "4": CellSpec(char="4", kind="door", solid=True, wall_texture="shop_front", legacy_id=CellType.SHOP_DOOR),
        "6": CellSpec(char="6", kind="wall", solid=True, wall_texture="shop_wall", legacy_id=CellType.SHOP_WALL),
        "7": CellSpec(char="7", kind="door", solid=True, wall_texture="town_door", legacy_id=CellType.TOWN_DOOR),
        "8": CellSpec(char="8", kind="door", solid=True, wall_texture="town_gate", legacy_id=CellType.TOWN_GATE),
    }


def parse_legend(raw_legend: dict | None) -> dict[str, CellSpec]:
    """Builds a char -> CellSpec mapping from level JSON legend entries."""
    legend = default_legend()
    if not raw_legend:
        return legend

    for ch, spec in raw_legend.items():
        if len(ch) != 1:
            raise ValueError(f"Legend key must be a single character, got {ch!r}")
        if isinstance(spec, str):
            spec = {"kind": spec}

        kind = spec.get("kind", "floor")
        legacy_id = spec.get("legacy_id")
        if legacy_id is None:
            if kind == "wall":
                legacy_id = CellType.STONE_WALL
            elif kind == "door":
                legacy_id = CellType.TOWN_DOOR
            elif kind == "water":
                legacy_id = CellType.WATER
            else:
                legacy_id = CellType.EMPTY

        legend[ch] = CellSpec(
            char=ch,
            kind=kind,
            solid=spec.get("solid"),
            wall_texture=spec.get("wall_texture"),
            floor_texture=spec.get("floor_texture"),
            prop=spec.get("prop"),
            action=dict(spec.get("action") or {}),
            step_action=dict(spec.get("step_action") or {}),
            legacy_id=legacy_id,
        )
    return legend


def int_to_cell_type(value: int) -> CellType | None:
    return CellType(value) if isinstance(value, (int, CellType)) else None


def is_wall(cell_type: int) -> bool:
    ct = int_to_cell_type(cell_type)
    return ct in SOLID_WALLS if ct is not None else False


def is_water(cell_type: int) -> bool:
    ct = int_to_cell_type(cell_type)
    return ct == CellType.WATER if ct is not None else False
