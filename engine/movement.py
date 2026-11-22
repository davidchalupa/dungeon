import pygame
import math

import engine.combat as combat


MOVE_SPEED = 0.04
ROT_SPEED = 0.035
PLAYER_RADIUS = 0.22

# Chest colliders, registered by dungeon.py at level load (list of (x, y) centers).
# Same sync pattern as combat.WORLD_MAP.
CHEST_COLLIDERS = []
CHEST_BLOCK_RADIUS = 0.5  # chest's own half-extent


def _chests_clear(x, y):
    for cx, cy in CHEST_COLLIDERS:
        if math.hypot(x - cx, y - cy) < CHEST_BLOCK_RADIUS + PLAYER_RADIUS:
            return False
    return True


def _can_stand(x, y):
    """Combined solid check: walls (via combat) + chests."""
    return combat.can_move_to(x, y, PLAYER_RADIUS) and _chests_clear(x, y)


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
        planeY = oldPlaneX * math.sin(-ROT_SPEED) + planeY * math.cos(ROT_SPEED)
    return posX, posY, dirX, dirY, planeX, planeY
