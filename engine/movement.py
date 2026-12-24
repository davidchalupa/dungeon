import pygame
import math

import engine.combat as combat


MOVE_SPEED = 0.04
ROT_SPEED = 0.035
PLAYER_RADIUS = 0.22

# Chest colliders, registered by dungeon.py at level load (list of (x, y) centers).
# Same sync pattern as combat.WORLD_MAP.
CHEST_COLLIDERS = []
CHEST_BLOCK_RADIUS = 0.75

# Pit/entrance colliders, registered by dungeon.py at level load (list of (x, y) centers).
PIT_COLLIDERS = []
PIT_BLOCK_RADIUS = 0.75

# Compiled boolean grid [y][x], synced from world.solid_grid at level load.
SOLID_GRID: list[list[bool]] | None = None


def _chests_clear(x, y):
    for cx, cy in CHEST_COLLIDERS:
        if math.hypot(x - cx, y - cy) < CHEST_BLOCK_RADIUS + PLAYER_RADIUS:
            return False
    return True


def _pits_clear(x, y):
    """Check distance to any pit center. Return True if no pits nearby."""
    for px, py in PIT_COLLIDERS:
        if math.hypot(x - px, y - py) < PIT_BLOCK_RADIUS + PLAYER_RADIUS:
            return False
    return True


def _grid_clear(x, y, radius=PLAYER_RADIUS):
    """Circle-vs-grid collision against SOLID_GRID (plus any combat wall overrides)."""
    if SOLID_GRID is None:
        return combat.can_move_to(x, y, radius)

    rows = len(SOLID_GRID)
    if rows == 0:
        return False

    min_gx = int(math.floor(x - radius))
    max_gx = int(math.floor(x + radius))
    min_gy = int(math.floor(y - radius))
    max_gy = int(math.floor(y + radius))

    for gy in range(min_gy, max_gy + 1):
        if gy < 0 or gy >= rows:
            return False
        row = SOLID_GRID[gy]
        cols = len(row)
        for gx in range(min_gx, max_gx + 1):
            if gx < 0 or gx >= cols:
                return False
            if row[gx] or combat.is_wall(gx, gy) or combat.is_water(gx, gy):
                # Closest point on cell [gx, gx+1] x [gy, gy+1] to (x, y)
                closest_x = min(max(x, float(gx)), float(gx + 1))
                closest_y = min(max(y, float(gy)), float(gy + 1))
                if math.hypot(x - closest_x, y - closest_y) < radius:
                    return False
    return True


def _can_stand(x, y):
    """Combined solid check: solid_grid + combat overrides + chests + pits."""
    return _grid_clear(x, y, PLAYER_RADIUS) and _chests_clear(x, y) and _pits_clear(x, y)


def handle_player_movement(posX, posY, dirX, dirY, planeX, planeY):
    """Handle player movement and rotation based on keyboard input."""
    keys = pygame.key.get_pressed()
    if keys[pygame.K_UP]:
        newX = posX + dirX * MOVE_SPEED
        newY = posY + dirY * MOVE_SPEED
        if _can_stand(newX, posY):
            posX = newX
        if _can_stand(posX, newY):
            posY = newY
    if keys[pygame.K_DOWN]:
        newX = posX - dirX * MOVE_SPEED
        newY = posY - dirY * MOVE_SPEED
        if _can_stand(newX, posY):
            posX = newX
        if _can_stand(posX, newY):
            posY = newY

    if keys[pygame.K_LEFT]:
        oldDirX = dirX
        dirX = dirX * math.cos(ROT_SPEED) - dirY * math.sin(ROT_SPEED)
        dirY = oldDirX * math.sin(ROT_SPEED) + dirY * math.cos(ROT_SPEED)
        oldPlaneX = planeX
        planeX = planeX * math.cos(ROT_SPEED) - planeY * math.sin(ROT_SPEED)
        planeY = oldPlaneX * math.sin(ROT_SPEED) + planeY * math.cos(ROT_SPEED)
    if keys[pygame.K_RIGHT]:
        oldDirX = dirX
        dirX = dirX * math.cos(-ROT_SPEED) - dirY * math.sin(-ROT_SPEED)
        dirY = oldDirX * math.sin(-ROT_SPEED) + dirY * math.cos(-ROT_SPEED)
        oldPlaneX = planeX
        planeX = planeX * math.cos(-ROT_SPEED) - planeY * math.sin(-ROT_SPEED)
        planeY = oldPlaneX * math.sin(-ROT_SPEED) + planeY * math.cos(-ROT_SPEED)
    return posX, posY, dirX, dirY, planeX, planeY
