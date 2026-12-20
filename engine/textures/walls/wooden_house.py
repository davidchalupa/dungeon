import pygame
import random


def create_wooden_house_door_texture():
    """Plastered wall with timber frame and a wooden door: marks a shop."""
    tex_size = 256
    surf = pygame.Surface((tex_size, tex_size))
    tex_rng = random.Random(77)

    surf.fill((196, 178, 148))  # warm plaster

    # plaster mottling
    for _ in range(500):
        px, py = tex_rng.randint(0, tex_size - 1), tex_rng.randint(0, tex_size - 1)
        v = tex_rng.randint(-10, 10)
        c = surf.get_at((px, py))
        surf.set_at((px, py), (max(0, c[0] + v), max(0, c[1] + v), max(0, c[2] + v)))

    # timber frame: corner posts + horizontal beams
    timber = (94, 62, 38)
    pygame.draw.rect(surf, timber, (0, 0, 14, tex_size))            # left post
    pygame.draw.rect(surf, timber, (tex_size - 14, 0, 14, tex_size))  # right post
    pygame.draw.rect(surf, timber, (0, 0, tex_size, 16))            # top beam
    pygame.draw.rect(surf, timber, (0, tex_size - 20, tex_size, 20))  # base

    # wooden door, centered
    door = (72, 46, 26)
    dx, dy, dw, dh = 88, 66, 80, 170
    pygame.draw.rect(surf, (40, 26, 14), (dx - 4, dy - 4, dw + 8, dh + 8))  # frame
    pygame.draw.rect(surf, door, (dx, dy, dw, dh))
    for i in range(1, 4):  # vertical planks
        pygame.draw.line(surf, (52, 33, 18), (dx + i * dw // 4, dy),
                         (dx + i * dw // 4, dy + dh), 2)
    # handle
    pygame.draw.circle(surf, (200, 180, 90), (dx + dw - 14, dy + dh // 2), 5)
    # small shop sign above the door
    pygame.draw.rect(surf, (110, 78, 44), (dx + 8, dy - 30, dw - 16, 22))
    pygame.draw.rect(surf, (60, 40, 20), (dx + 8, dy - 30, dw - 16, 22), 2)
    return surf


def create_wooden_house_window_texture():
    """Plastered, timber-framed house wall with a window: no door."""
    tex_size = 256
    surf = pygame.Surface((tex_size, tex_size))
    tex_rng = random.Random(78)

    surf.fill((196, 178, 148))  # same warm plaster as the door variant

    for _ in range(500):
        px, py = tex_rng.randint(0, tex_size - 1), tex_rng.randint(0, tex_size - 1)
        v = tex_rng.randint(-10, 10)
        c = surf.get_at((px, py))
        surf.set_at((px, py), (max(0, c[0] + v), max(0, c[1] + v), max(0, c[2] + v)))

    timber = (94, 62, 38)
    pygame.draw.rect(surf, timber, (0, 0, 14, tex_size))
    pygame.draw.rect(surf, timber, (tex_size - 14, 0, 14, tex_size))
    pygame.draw.rect(surf, timber, (0, 0, tex_size, 16))
    pygame.draw.rect(surf, timber, (0, tex_size - 20, tex_size, 20))

    # small-paned window
    wx, wy, ww, wh = 92, 76, 72, 64
    pygame.draw.rect(surf, timber, (wx - 5, wy - 5, ww + 10, wh + 10))
    pygame.draw.rect(surf, (52, 66, 78), (wx, wy, ww, wh))  # dim glass
    pygame.draw.line(surf, timber, (wx + ww // 2, wy), (wx + ww // 2, wy + wh), 3)
    pygame.draw.line(surf, timber, (wx, wy + wh // 2), (wx + ww, wy + wh // 2), 3)
    # faint glass glint
    pygame.draw.line(surf, (120, 140, 155), (wx + 8, wy + wh - 10),
                     (wx + 22, wy + 8), 2)
    return surf


def create_wooden_house_plain_texture():
    """Plastered, timber-framed house wall: no window, no door."""
    tex_size = 256
    surf = pygame.Surface((tex_size, tex_size))
    tex_rng = random.Random(79)

    surf.fill((196, 178, 148))  # same warm plaster as the other variants

    for _ in range(500):
        px, py = tex_rng.randint(0, tex_size - 1), tex_rng.randint(0, tex_size - 1)
        v = tex_rng.randint(-10, 10)
        c = surf.get_at((px, py))
        surf.set_at((px, py), (max(0, c[0] + v), max(0, c[1] + v), max(0, c[2] + v)))

    timber = (94, 62, 38)
    pygame.draw.rect(surf, timber, (0, 0, 14, tex_size))
    pygame.draw.rect(surf, timber, (tex_size - 14, 0, 14, tex_size))
    pygame.draw.rect(surf, timber, (0, 0, tex_size, 16))
    pygame.draw.rect(surf, timber, (0, tex_size - 20, tex_size, 20))

    return surf
