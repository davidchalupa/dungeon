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
        dir_x: float | None = None,
        dir_y: float | None = None,
        cos_tolerance: float = 0.25,
    ) -> bool:
        """Marks the current cell and facing radius-1 neighbors as visited.

        Returns True if at least one newly discovered cell was added.
        """
        cx = math.floor(pos_x)
        cy = math.floor(pos_y)

        rows = len(world_map) if world_map else 0
        cols = len(world_map[0]) if rows > 0 else 0

        def in_bounds(col: int, row: int) -> bool:
            if not world_map:
                return True
            return 0 <= row < rows and 0 <= col < cols

        if not in_bounds(cx, cy):
            return False

        visited = self.get_visited(level_id)
        added = False

        current_cell = (cx, cy)
        if current_cell not in visited:
            visited.add(current_cell)
            added = True

        if dir_x is None or dir_y is None:
            return added

        facing_len = math.hypot(dir_x, dir_y)
        if facing_len == 0:
            return added
        fdx = dir_x / facing_len
        fdy = dir_y / facing_len

        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dx == 0 and dy == 0:
                    continue
                nx, ny = cx + dx, cy + dy
                if not in_bounds(nx, ny):
                    continue

                step_len = math.hypot(dx, dy)
                alignment = (fdx * dx + fdy * dy) / step_len
                if alignment >= cos_tolerance:
                    cell = (nx, ny)
                    if cell not in visited:
                        visited.add(cell)
                        added = True

        return added
