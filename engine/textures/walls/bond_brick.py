import pygame
import random


def create_running_bond_brick_texture():
    tex_size = 256
    surf = pygame.Surface((tex_size, tex_size))
    surf.fill((80, 80, 90))
    brick_h = 32
    brick_w = 64
    tex_rng = random.Random(42)

    for y in range(0, tex_size, brick_h):
        row_idx = y // brick_h
        offset = (row_idx % 2) * (brick_w // 2)
        pygame.draw.line(surf, (45, 45, 55), (0, y), (tex_size, y), 3)

        for x in range(-brick_w + offset, tex_size + brick_w, brick_w):
            bx = x + 2
            by = y + 3
            bw = brick_w - 4
            bh = brick_h - 4
            c_var = tex_rng.randint(-10, 10)
            brick_color = (
                max(100, min(190, 135 + c_var)),
                max(100, min(190, 135 + c_var)),
                max(110, min(200, 145 + c_var)),
            )
            pygame.draw.rect(surf, brick_color, (bx, by, bw, bh))
            pygame.draw.line(
                surf, (45, 45, 55), (x + brick_w, y), (x + brick_w, y + brick_h), 3
            )
    return surf


def create_running_bond_brick_texture_alternative(mortar=(45, 45, 55), base=(135, 135, 145),
                                                  bg=(80, 80, 90), seed=42):
    tex_size = 256
    surf = pygame.Surface((tex_size, tex_size))
    surf.fill(bg)
    brick_h = 32
    brick_w = 64
    tex_rng = random.Random(seed)

    for y in range(0, tex_size, brick_h):
        row_idx = y // brick_h
        offset = (row_idx % 2) * (brick_w // 2)
        pygame.draw.line(surf, mortar, (0, y), (tex_size, y), 3)

        for x in range(-brick_w + offset, tex_size + brick_w, brick_w):
            bx = x + 2
            by = y + 3
            bw = brick_w - 4
            bh = brick_h - 4
            c_var = tex_rng.randint(-10, 10)
            brick_color = (
                max(base[0] - 40, min(base[0] + 55, base[0] + c_var)),
                max(base[1] - 40, min(base[1] + 55, base[1] + c_var)),
                max(base[2] - 40, min(base[2] + 55, base[2] + c_var)),
            )
            pygame.draw.rect(surf, brick_color, (bx, by, bw, bh))
            pygame.draw.line(
                surf, mortar, (x + brick_w, y), (x + brick_w, y + brick_h), 3
            )
    return surf
