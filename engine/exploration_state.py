from dataclasses import dataclass, field
import math


@dataclass
class ExplorationState:
    """Tracks visited map cells per level for fog-of-war and save-game export."""

    visited_by_level: dict[int, set[tuple[int, int]]] = field(default_factory=dict)

    def get_visited(self, level_id: int) -> set[tuple[int, int]]:
        return self.visited_by_level.setdefault(int(level_id), set())

    def mark_position(
        self,
        level_id: int,
        pos_x: float,
        pos_y: float,
        world_map: list | None = None,
    ) -> bool:
        """Marks the cell containing (pos_x, pos_y) as visited.

        Returns True if this was a newly discovered cell.
        """
        cx = math.floor(pos_x)
        cy = math.floor(pos_y)

        if world_map:
            rows = len(world_map)
            cols = len(world_map[0]) if rows > 0 else 0
            if cy < 0 or cy >= rows or cx < 0 or cx >= cols:
                return False

        cell = (cx, cy)
        visited = self.get_visited(level_id)
        if cell in visited:
            return False
        visited.add(cell)
        return True

    def is_visited(self, level_id: int, col: int, row: int) -> bool:
        return (col, row) in self.get_visited(level_id)

    def to_save_dict(self) -> dict[str, list[list[int]]]:
        """Serializes per-level visited cells for JSON save files."""
        return {
            str(level_id): [[c, r] for c, r in sorted(cells)]
            for level_id, cells in sorted(self.visited_by_level.items())
        }

    def from_save_dict(self, data: dict | None) -> None:
        """Restores per-level visited cells from a loaded save dictionary."""
        self.visited_by_level.clear()
        if not data:
            return
        for level_key, coords in data.items():
            try:
                level_id = int(level_key)
            except (TypeError, ValueError):
                continue
            cells: set[tuple[int, int]] = set()
            for pair in coords or []:
                if isinstance(pair, (list, tuple)) and len(pair) == 2:
                    cells.add((int(pair[0]), int(pair[1])))
            self.visited_by_level[level_id] = cells
