import math

from assets import cell_types
import engine.combat as combat

MAX_WALL_LAYERS = 2       # tune per visual needs
MAX_INTERIOR_RUN = 2      # stacked ridges drawn per contiguous structure run
MAX_RAY_DISTANCE = 40.0   # stop marching past this many cells
MAX_MARCH_STEPS = 512     # safety cap on DDA steps per ray


def _structure_key(wall_tex_grid, map_x, map_y, cell_type):
    if wall_tex_grid is not None and 0 <= map_y < len(wall_tex_grid):
        row = wall_tex_grid[map_y]
        if 0 <= map_x < len(row):
            tex = row[map_x]
            if tex:
                return tex
    return cell_type


def _is_solid_cell(world_map, solid_grid, map_x, map_y, cell_type):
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
    max_wall_layers=MAX_WALL_LAYERS,
    stop_on_opaque_keys=None,
):
    ray_cache = []
    map_h = len(WORLD_MAP)
    map_w = len(WORLD_MAP[0]) if map_h else 0
    if map_h == 0 or map_w == 0:
        return ray_cache

    inv_width = 2.0 / RENDER_WIDTH
    floor_fn = math.floor
    combat_is_wall = combat.is_wall
    has_tex_grid = wall_tex_grid is not None
    has_solid_grid = solid_grid is not None
    use_multi_layer = max_wall_layers > 1
    start_map_x = int(posX)
    start_map_y = int(posY)

    for x in range(RENDER_WIDTH):
        cameraX = x * inv_width - 1.0
        rayDirX = dirX + planeX * cameraX
        rayDirY = dirY + planeY * cameraX

        mapX = start_map_x
        mapY = start_map_y

        deltaDistX = abs(1.0 / rayDirX) if rayDirX != 0.0 else 1e30
        deltaDistY = abs(1.0 / rayDirY) if rayDirY != 0.0 else 1e30

        if rayDirX < 0.0:
            stepX = -1
            sideDistX = (posX - mapX) * deltaDistX
        else:
            stepX = 1
            sideDistX = (mapX + 1.0 - posX) * deltaDistX

        if rayDirY < 0.0:
            stepY = -1
            sideDistY = (posY - mapY) * deltaDistY
        else:
            stepY = 1
            sideDistY = (mapY + 1.0 - posY) * deltaDistY

        hits = []
        if 0 <= mapY < map_h and 0 <= mapX < map_w:
            start_cell = WORLD_MAP[mapY][mapX]
            prev_is_wall = (
                bool(solid_grid[mapY][mapX])
                if has_solid_grid and mapY < len(solid_grid) and mapX < len(solid_grid[mapY])
                else cell_types.is_wall(start_cell)
            ) or combat_is_wall(mapX, mapY)
        else:
            prev_is_wall = False

        prev_key = None
        side_by_structure = {} if use_multi_layer else None
        interior_run = 0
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

            if mapX < 0 or mapX >= map_w or mapY < 0 or mapY >= map_h:
                break

            cell_type = WORLD_MAP[mapY][mapX]
            if has_solid_grid and mapY < len(solid_grid) and mapX < len(solid_grid[mapY]):
                is_wall_cell = bool(solid_grid[mapY][mapX]) or combat_is_wall(mapX, mapY)
            else:
                is_wall_cell = cell_types.is_wall(cell_type) or combat_is_wall(mapX, mapY)

            key = None
            if is_wall_cell:
                if has_tex_grid and mapY < len(wall_tex_grid) and mapX < len(wall_tex_grid[mapY]):
                    tex = wall_tex_grid[mapY][mapX]
                    key = tex if tex else cell_type
                else:
                    key = cell_type

                is_interface = (not prev_is_wall) or (key != prev_key)

                record = False
                if not use_multi_layer:
                    if not hits:
                        record = True
                else:
                    stored_side = side_by_structure.get(key)
                    if is_interface:
                        if len(hits) >= max_wall_layers:
                            drop = next(
                                (i for i in range(len(hits) - 1, -1, -1) if hits[i]["interior"]),
                                len(hits) - 1,
                            )
                            del hits[drop]
                        record = True
                        interior_run = 0
                        if key not in side_by_structure:
                            side_by_structure[key] = side
                    elif stored_side is None or side == stored_side:
                        if len(hits) < max_wall_layers and interior_run < MAX_INTERIOR_RUN:
                            record = True
                            interior_run += 1

                if record:
                    if side == 0:
                        perpWallDist = (mapX - posX + (1 - stepX) * 0.5) / rayDirX
                        wallX = posY + perpWallDist * rayDirY
                    else:
                        perpWallDist = (mapY - posY + (1 - stepY) * 0.5) / rayDirY
                        wallX = posX + perpWallDist * rayDirX
                    wallX -= floor_fn(wallX)

                    hits.append({
                        "perpWallDist": perpWallDist,
                        "side": side,
                        "wallX": wallX,
                        "mapX": mapX,
                        "mapY": mapY,
                        "cell_type": cell_type,
                        "interior": not is_interface,
                    })

                    if (
                        stop_on_opaque_keys
                        and key in stop_on_opaque_keys
                        and (not use_multi_layer or not is_interface)
                    ):
                        break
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
                "perpWallDist": float("inf"),
                "side": 0,
                "wallX": 0,
                "rayDirX": rayDirX,
                "rayDirY": rayDirY,
                "cell_type": 0,
                "hits": [],
            })

    return ray_cache
