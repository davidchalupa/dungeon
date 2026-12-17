import pygame
import random


def _tiled(surf, draw_fn):
    """Run draw_fn at 9 offsets so patterns wrap seamlessly when tiled."""
    tex_size = surf.get_width()
    for ox in (-tex_size, 0, tex_size):
        for oy in (-tex_size, 0, tex_size):
            draw_fn(ox, oy)


def create_stone_texture():
    """Courser stone-block wall: big irregular blocks, mortar gaps, weathering."""
    tex_size = 256
    surf = pygame.Surface((tex_size, tex_size))
    tex_rng = random.Random(55)

    surf.fill((70, 70, 74))  # mortar

    block_h = 42
    block_w = 84
    for y in range(0, tex_size, block_h):
        row_idx = y // block_h
        offset = (row_idx % 2) * (block_w // 2)
        for x in range(-block_w + offset, tex_size + block_w, block_w):
            c = tex_rng.randint(-14, 14)
            col = (
                max(90, min(170, 128 + c)),
                max(88, min(166, 124 + c)),
                max(86, min(162, 120 + c)),
            )
            pygame.draw.rect(surf, col, (x + 3, y + 3, block_w - 6, block_h - 6),
                             border_radius=6)
            # subtle top highlight + bottom shade for chiseled look
            pygame.draw.line(surf, (min(200, col[0] + 25),) * 3,
                             (x + 6, y + 5), (x + block_w - 6, y + 5), 2)
            pygame.draw.line(surf, (max(40, col[0] - 30),) * 3,
                             (x + 6, y + block_h - 5), (x + block_w - 6, y + block_h - 5), 2)
    # weathering speckles
    for _ in range(220):
        px, py = tex_rng.randint(0, tex_size - 1), tex_rng.randint(0, tex_size - 1)
        v = tex_rng.randint(-18, 12)
        c = surf.get_at((px, py))
        surf.set_at((px, py), (max(0, c[0] + v), max(0, c[1] + v), max(0, c[2] + v)))
    return surf
