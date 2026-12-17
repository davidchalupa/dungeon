import pygame
import random
import math


def _tiled(surf, draw_fn):
    """Run draw_fn at 9 offsets so patterns wrap seamlessly when tiled."""
    tex_size = surf.get_width()
    for ox in (-tex_size, 0, tex_size):
        for oy in (-tex_size, 0, tex_size):
            draw_fn(ox, oy)


WATER_FRAME_COUNT = 4

def create_water_texture(frame=0):
    tex_size = 256
    surf = pygame.Surface((tex_size, tex_size))
    tex_rng = random.Random(99)
    shift = tex_size * frame // WATER_FRAME_COUNT  # horizontal scroll per frame

    # Depth gradient (exactly one sine period vertically, so it wraps)
    for y in range(tex_size):
        g = int(12 * math.sin(y * math.tau / tex_size))
        surf.fill((26 + g // 2, 68 + g, 138 + g), (0, y, tex_size, 1))

    # Ripple highlights; integer wave counts + horizontal shift keep the wrap seamless
    for i in range(16):
        base_y = i * tex_size // 16 + tex_rng.randint(-3, 3)
        k = tex_rng.randint(2, 5)
        amp = tex_rng.randint(2, 4)
        off = tex_rng.uniform(0, math.tau)
        col = tex_rng.choice([(98, 170, 216), (120, 190, 236), (84, 152, 206)])
        pts = [
            (x, base_y + int(amp * math.sin((x + shift) * k * math.tau / tex_size + off)))
            for x in range(0, tex_size + 4, 4)
        ]
        _tiled(surf, lambda ox, oy: pygame.draw.lines(
            surf, col, False, [(px + ox, py + oy) for (px, py) in pts], 1))
    return surf
