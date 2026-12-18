import pygame
import random
import math


def create_organic_texture():
    tex_size = 256
    surf = pygame.Surface((tex_size, tex_size))
    tex_rng = random.Random(123)

    for y in range(tex_size):
        for x in range(tex_size):
            noise = (
                140
                + int(20 * math.sin(x * 0.1) * math.cos(y * 0.1))
                + tex_rng.randint(-15, 15)
            )
            color_val = max(80, min(230, noise))
            surf.set_at((x, y), (color_val, color_val, color_val + 10))
    return surf


def create_organic_ladder_texture():
    """Organic cavern wall with a recessed shaft and ladder climbing up."""
    surf = create_organic_texture()
    tex_size = surf.get_width()

    # Recessed opening in the center of the wall strip
    shaft_x = tex_size // 4
    shaft_w = tex_size // 2
    shaft_rect = pygame.Rect(shaft_x, 0, shaft_w, tex_size)

    # Vertical depth gradient inside the opening (darker toward the top/shaft)
    for y in range(tex_size):
        t = y / max(1, tex_size - 1)
        shade = int(18 + 42 * t)
        pygame.draw.line(surf, (shade, shade, shade + 6), (shaft_x, y), (shaft_x + shaft_w - 1, y))

    # Subtle inner bevel / rim along the organic rock edges
    pygame.draw.line(surf, (70, 70, 78), (shaft_x, 0), (shaft_x, tex_size - 1), 3)
    pygame.draw.line(surf, (95, 95, 106), (shaft_x + shaft_w - 1, 0), (shaft_x + shaft_w - 1, tex_size - 1), 3)

    # Ladder side rails (warm timber so it pops against cool gray cavern stone)
    rail_offset = shaft_w // 4
    left_rail_x = shaft_x + rail_offset
    right_rail_x = shaft_x + shaft_w - rail_offset
    rail_w = 10

    rail_base = (128, 88, 52)
    rail_highlight = (168, 122, 78)
    rail_shadow = (76, 50, 28)

    for rx in (left_rail_x, right_rail_x):
        pygame.draw.rect(surf, rail_shadow, (rx - rail_w // 2 - 2, 0, rail_w + 4, tex_size))
        pygame.draw.rect(surf, rail_base, (rx - rail_w // 2, 0, rail_w, tex_size))
        pygame.draw.line(surf, rail_highlight, (rx - rail_w // 2 + 1, 0), (rx - rail_w // 2 + 1, tex_size - 1), 2)

    # Ladder rungs going up
    rung_spacing = 28
    rung_h = 8
    for y in range(14, tex_size - 8, rung_spacing):
        # Drop shadow beneath rung
        pygame.draw.rect(surf, (22, 20, 24), (left_rail_x, y + 3, right_rail_x - left_rail_x, rung_h))
        # Rung body
        pygame.draw.rect(surf, rail_base, (left_rail_x, y, right_rail_x - left_rail_x, rung_h))
        # Top highlight to suggest climbing up
        pygame.draw.line(surf, rail_highlight, (left_rail_x + 2, y + 1), (right_rail_x - 2, y + 1), 2)

    # Small upward chevrons above the shaft mouth as a subtle affordance
    arrow_color = (210, 195, 150)
    cx = tex_size // 2
    for offset_y in (10, 22):
        pygame.draw.lines(
            surf,
            arrow_color,
            False,
            [(cx - 14, offset_y + 8), (cx, offset_y), (cx + 14, offset_y + 8)],
            2,
        )

    return surf
