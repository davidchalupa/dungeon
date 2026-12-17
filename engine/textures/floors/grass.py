import pygame
import random


def _tiled(surf, draw_fn):
    """Run draw_fn at 9 offsets so patterns wrap seamlessly when tiled."""
    tex_size = surf.get_width()
    for ox in (-tex_size, 0, tex_size):
        for oy in (-tex_size, 0, tex_size):
            draw_fn(ox, oy)


def create_grass_texture():
    tex_size = 256
    surf = pygame.Surface((tex_size, tex_size))
    tex_rng = random.Random(7)

    surf.fill((62, 106, 48))

    # Soft blotches for patchiness
    for _ in range(36):
        cx, cy = tex_rng.randint(0, tex_size - 1), tex_rng.randint(0, tex_size - 1)
        r = tex_rng.randint(14, 44)
        shade = tex_rng.randint(-16, 14)
        col = (max(30, 62 + shade), max(72, 106 + shade + 8), max(30, 48 + shade))
        _tiled(surf, lambda ox, oy: pygame.draw.circle(surf, col, (cx + ox, cy + oy), r))

    # Grass blades: short strokes in two greens
    for _ in range(700):
        bx, by = tex_rng.randint(0, tex_size - 1), tex_rng.randint(0, tex_size - 1)
        col = (74, 128, 56) if tex_rng.random() < 0.5 else (48, 90, 40)
        dx, bh = tex_rng.randint(-1, 1), tex_rng.randint(2, 5)
        _tiled(surf, lambda ox, oy: pygame.draw.line(
            surf, col, (bx + ox, by + oy), (bx + ox + dx, by + oy - bh)))

    # # A few tiny flowers
    # for _ in range(18):
    #     fx_, fy_ = tex_rng.randint(0, tex_size - 1), tex_rng.randint(0, tex_size - 1)
    #     col = tex_rng.choice([(235, 230, 120), (235, 235, 235), (200, 120, 180)])
    #     _tiled(surf, lambda ox, oy: pygame.draw.rect(surf, col, (fx_ + ox, fy_ + oy, 2, 2)))
    return surf


def create_grass_flowers_texture(seed: int = 17):
    """Grass surface dotted with wildflowers for outdoor clearings and meadows."""
    surf = create_grass_texture()
    tex_size = surf.get_width()
    tex_rng = random.Random(seed)
    flower_colors = [(235, 230, 120), (240, 240, 245), (210, 130, 190)]

    for _ in range(24):
        fx = tex_rng.randint(0, tex_size - 1)
        fy = tex_rng.randint(0, tex_size - 1)
        col = tex_rng.choice(flower_colors)
        _tiled(surf, lambda ox, oy: pygame.draw.rect(surf, col, (fx + ox, fy + oy, 2, 2)))
    return surf
