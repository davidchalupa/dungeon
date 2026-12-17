import math

from assets import cell_types
import engine.combat as combat

MAX_WALL_LAYERS = 4       # wall layers recorded per column (nearest first)
MAX_RAY_DISTANCE = 40.0   # stop marching past this many cells


def cast_rays(posX, posY, dirX, dirY, planeX, planeY, WORLD_MAP, RENDER_WIDTH):
    """Perform raycasting, recording EVERY wall hit along each ray.

    Each cache entry keeps the nearest hit in the legacy top-level fields
    ("perpWallDist", "side", "wallX", ...) so existing callers (sprite
    occlusion, _resolve_ray_cell) keep working, and adds a "hits" list
    ordered nearest-to-farthest so the renderer can draw walls
    back-to-front. This makes a town wall standing behind a mountain cell
    visible through the transparent sky band above the ridge silhouette.
    """
    ray_cache = []
    map_w = len(WORLD_MAP[0])
    map_h = len(WORLD_MAP)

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
        while len(hits) < MAX_WALL_LAYERS:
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
            if cell_types.is_wall(cell_type) or combat.is_wall(mapX, mapY):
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
                })
                if perpWallDist > MAX_RAY_DISTANCE:
                    break
            # Water (2) and floor cells: ray passes through, keep marching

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
