import pygame
import random


def create_cobblestone_texture():
    """Rounded cobblestones for town streets."""
    tex_size = 256
    surf = pygame.Surface((tex_size, tex_size))
    tex_rng = random.Random(31)

    surf.fill((74, 72, 68))  # dirt between stones

    stone = 32
    for gy in range(0, tex_size, stone):
        offset = (gy // stone % 2) * (stone // 2)
        for gx in range(-stone + offset, tex_size + stone, stone):
            c = tex_rng.randint(-16, 16)
            col = (max(100, 138 + c), max(96, 132 + c), max(92, 124 + c))
            pad = tex_rng.randint(2, 4)
            rect = (gx + pad, gy + pad, stone - pad * 2, stone - pad * 2)
            pygame.draw.ellipse(surf, col, rect)
            pygame.draw.ellipse(surf, (max(70, col[0] - 30),) * 3, rect, 1)
    return surf


import math


def create_cobblestone_cavern_pit_texture(base_surface: pygame.Surface | None = None) -> pygame.Surface:
    """Floor-projected cavern entrance baked over cobblestone for FloorCaster."""
    base = base_surface.copy() if base_surface is not None else create_cobblestone_texture()
    tex_size = base.get_width()
    surf = pygame.Surface((tex_size, tex_size), pygame.SRCALPHA)
    surf.blit(base, (0, 0))

    overlay = pygame.Surface((tex_size, tex_size), pygame.SRCALPHA)
    rng = random.Random(58)
    cx, cy = tex_size // 2, tex_size // 2

    # Soft dirt apron so the pit breaks the regular cobble grid without harsh edges
    for rad, alpha in [(116, 70), (102, 135), (88, 210)]:
        pygame.draw.ellipse(
            overlay,
            (62, 58, 52, alpha),
            (cx - rad, cy - int(rad * 0.96), rad * 2, int(rad * 1.92)),
        )

    # Recessed stone rim + subtle moss tufts
    for _ in range(10):
        ang = rng.uniform(0, math.tau)
        rad = rng.randint(84, 104)
        mx = cx + int(math.cos(ang) * rad)
        my = cy + int(math.sin(ang) * rad)
        pygame.draw.circle(overlay, (92, 114, 82, 180), (mx, my), rng.randint(3, 6))

    # Concentric depth rings for the shaft
    rings = [
        ((52, 48, 46, 235), (56, 52, 144, 152)),
        ((32, 30, 30, 250), (72, 66, 112, 122)),
        ((16, 15, 18, 255), (88, 80, 80, 90)),
        ((6, 6, 9, 255), (102, 94, 52, 58)),
    ]
    for col, rect in rings:
        pygame.draw.ellipse(overlay, col, rect)

    # Descending trapezoidal steps on the near side so direction reads at a glance
    step_y = 146
    for i in range(4):
        top_w = 78 - i * 10
        bot_w = top_w - 8
        h = 14
        shade = max(18, 116 - i * 26)
        pts = [
            (cx - top_w // 2, step_y + i * h),
            (cx + top_w // 2, step_y + i * h),
            (cx + bot_w // 2, step_y + (i + 1) * h),
            (cx - bot_w // 2, step_y + (i + 1) * h),
        ]
        pygame.draw.polygon(overlay, (shade, shade - 4, shade - 8, 255), pts)
        pygame.draw.line(
            overlay,
            (min(255, shade + 35), min(255, shade + 30), min(255, shade + 24), 220),
            pts[0],
            pts[1],
            2,
        )

    surf.blit(overlay, (0, 0))
    return surf
