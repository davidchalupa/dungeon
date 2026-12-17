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
