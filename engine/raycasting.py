import math

from assets import cell_types
import engine.combat as combat

MAX_WALL_LAYERS = 6       # total wall layers recorded per column (nearest first)
MAX_INTERIOR_RUN = 2      # stacked ridges drawn per contiguous structure run
MAX_RAY_DISTANCE = 40.0   # stop marching past this many cells
MAX_MARCH_STEPS = 512     # safety cap on DDA steps per ray


def _structure_key(wall_tex_grid, map_x, map_y, cell_type):
    """Cells of the same structure (same wall texture) share a key.

    Texture names, not raw cell types, identify a structure: in levels where
    mountains and town walls share the same legacy cell id, only the
    wall_tex_grid entry distinguishes them.
    """
    if wall_tex_grid:
        if 0 <= map_y < len(wall_tex_grid) and 0 <= map_x < len(wall_tex_grid[map_y]):
            tex = wall_tex_grid[map_y][map_x]
            if tex:
                return tex
    return f"cell{cell_type}"


def _is_solid_cell(WORLD_MAP, solid_grid, map_x, map_y, cell_type):
    """Single source of truth for solidity, preferring compiled solid_grid."""
    if solid_grid is not None:
        if 0 <= map_y < len(solid_grid) and 0 <= map_x < len(solid_grid[map_y]):
            return bool(solid_grid[map_y][map_x])
        return False
    return cell_types.is_wall(cell_type)


def cast_rays(
    posX,
    posY,
    dirX,
    dirY,
    planeX,
    planeY,
    WORLD_MAP,
    RENDER_WIDTH,
    wall_tex_grid=None,
    solid_grid=None,
):
    """Perform raycasting, recording wall layers along each ray for
    back-to-front rendering, with structure-aware interior face culling.

    Layer rules per ray:
    - The first face of a wall run (previous cell walkable) is always drawn.
    - A boundary between two DIFFERENT structures (e.g. a town wall emerging
      behind a mountain massif) is a real interface: always drawn, never
      counted against the interior-ridge budget, and it does not disturb the
      orientation already tracked for either structure.
    - A boundary inside one structure (same wall texture) is only drawn when
      parallel to the orientation that structure was first seen with;
      perpendicular interior seams (the fake "grid" of rotated mountain
      planes) are culled and the ray marches straight through them.
    - Interior ridge layers are capped per structure run; when a more
      important interface face needs a slot, the farthest interior layer is
      evicted (it is the least visible one).

    The nearest hit is duplicated into the legacy top-level fields so
    existing callers (sprite occlusion, _resolve_ray_cell) keep working.
    Pass wall_tex_grid so structures are told apart by texture, and
    solid_grid so raycasting doesn't depend on legacy CellType IDs.
    """
    ray_cache = []
    map_h = len(WORLD_MAP)
    map_w = len(WORLD_MAP[0]) if map_h else 0

    for x in range(RENDER_WIDTH):
        cameraX = 2 * x / RENDER_WIDTH - 1
        rayDirX = dirX + planeX * cameraX
        rayDirY = dirY + planeY * cameraX

        mapX = int(posX)
        mapY = int(posY)

        deltaDistX = abs(1 / rayDirX) if rayDirX != 0 else 1e30
        deltaDistY = abs(1 / rayDirY) if rayDirY != 0 else 1e30

        stepX = -1 if rayDirX < 0 else 1
        sideDistX = (
            (posX - mapX) * deltaDistX if rayDirX < 0 else (mapX + 1.0 - posX) * deltaDistX
        )
        stepY = -1 if rayDirY < 0 else 1
        sideDistY = (
            (posY - mapY) * deltaDistY if rayDirY < 0 else (mapY + 1.0 - posY) * deltaDistY
        )

        hits = []
        start_cell = (
            WORLD_MAP[mapY][mapX]
            if (0 <= mapY < map_h and 0 <= map_x_ok(mapX, map_w))
            else 0
        )
        prev_is_wall = (
            _is_solid_cell(WORLD_MAP, solid_grid, mapX, mapY, start_cell)
            or combat.is_wall(mapX, mapY)
        )
        prev_key = None
        side_by_structure = {}   # orientation of the last drawn face, per structure
        interior_run = 0         # stacked interior ridges since the last interface
        steps = 0

        while steps < MAX_MARCH_STEPS:
            steps += 1
            if sideDistX < sideDistY:
                sideDistX += deltaDistX
                mapX += stepX
                side = 0
            else:
                sideDistY += deltaDistY
                mapY += stepY
                side = 1

            # Out of bounds: open sky, stop marching
            if not (0 <= mapX < map_w and 0 <= mapY < map_h):
                break

            cell_type = WORLD_MAP[mapY][mapX]
            is_wall_cell = (
                _is_solid_cell(WORLD_MAP, solid_grid, mapX, mapY, cell_type)
                or combat.is_wall(mapX, mapY)
            )

            key = None
            if is_wall_cell:
                key = _structure_key(wall_tex_grid, mapX, mapY, cell_type)
                is_interface = (not prev_is_wall) or (key != prev_key)
                stored_side = side_by_structure.get(key)

                record = False
                if is_interface:
                    # Outer face of a structure, or a real boundary between
                    # two different structures: always drawn.
                    if len(hits) >= MAX_WALL_LAYERS:
                        # Evict the farthest interior (least visible) layer.
                        drop = next(
                            (i for i in range(len(hits) - 1, -1, -1) if hits[i]["interior"]),
                            len(hits) - 1,
                        )
                        del hits[drop]
                    record = True
                    interior_run = 0
                    if key not in side_by_structure:
                        # Remember this structure's viewing orientation, but
                        # keep the old one when re-entering a structure seen
                        # earlier along the ray.
                        side_by_structure[key] = side
                elif stored_side is None or side == stored_side:
                    # Interior face parallel to the structure's viewing
                    # orientation: a deeper ridge of the same range.
                    if len(hits) < MAX_WALL_LAYERS and interior_run < MAX_INTERIOR_RUN:
                        record = True
                        interior_run += 1
                    # else: ridge budget spent; keep marching unrecorded
                # else: interior seam perpendicular to the viewing plane (the
                # fake "grid" faces): culled, the ray marches straight through.

                if record:
                    if side == 0:
                        perpWallDist = (mapX - posX + (1 - stepX) / 2) / rayDirX
                        wallX = posY + perpWallDist * rayDirY
                    else:
                        perpWallDist = (mapY - posY + (1 - stepY) / 2) / rayDirY
                        wallX = posX + perpWallDist * rayDirX
                    wallX -= math.floor(wallX)

                    hits.append({
                        "perpWallDist": perpWallDist,
                        "side": side,
                        "wallX": wallX,
                        "mapX": mapX,
                        "mapY": mapY,
                        "cell_type": cell_type,
                        "interior": not is_interface,
                    })
                    if perpWallDist > MAX_RAY_DISTANCE:
                        break

            prev_is_wall = is_wall_cell
            prev_key = key

        if hits:
            nearest = hits[0]
            ray_cache.append({
                "hit": 1,
                "perpWallDist": nearest["perpWallDist"],
                "side": nearest["side"],
                "wallX": nearest["wallX"],
                "rayDirX": rayDirX,
                "rayDirY": rayDirY,
                "cell_type": nearest["cell_type"],
                "mapX": nearest["mapX"],
                "mapY": nearest["mapY"],
                "hits": hits,
            })
        else:
            ray_cache.append({
                "hit": 2,
                "perpWallDist": float('inf'),
                "side": 0,
                "wallX": 0,
                "rayDirX": rayDirX,
                "rayDirY": rayDirY,
                "cell_type": 0,
                "hits": [],
            })
    return ray_cache


def map_x_ok(map_x, map_w):
    return 0 <= map_x < map_w
