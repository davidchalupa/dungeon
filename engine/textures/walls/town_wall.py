import pygame
import random


def _tiled(surf, draw_fn):
    """Run draw_fn at 9 offsets so patterns wrap seamlessly when tiled."""
    tex_size = surf.get_width()
    for ox in (-tex_size, 0, tex_size):
        for oy in (-tex_size, 0, tex_size):
            draw_fn(ox, oy)


def create_mossy_fieldstone_texture():
    """Organic fieldstone wall: irregular rounded stones, moss, creeping vines."""
    tex_size = 256
    surf = pygame.Surface((tex_size, tex_size))
    tex_rng = random.Random(55)

    surf.fill((88, 82, 70))  # packed earth between stones

    # Irregular rounded stones in loose rows
    stone_h = 38
    for row in range(tex_size // stone_h + 1):
        y = row * stone_h
        x = -tex_rng.randint(0, 30)
        while x < tex_size:
            w = tex_rng.randint(30, 58)
            h = stone_h - tex_rng.randint(4, 10)
            c = tex_rng.randint(-16, 14)
            col = (
                max(96, min(176, 132 + c)),
                max(92, min(170, 126 + c)),
                max(86, min(160, 114 + c)),
            )
            rect = (x + 2, y + 2, w - 4, h)
            pygame.draw.ellipse(surf, col, rect)
            # top-left highlight for a lichen-kissed look
            pygame.draw.ellipse(
                surf, (min(200, col[0] + 22), min(196, col[1] + 22), min(180, col[2] + 18)),
                (rect[0] + 4, rect[1] + 3, rect[2] // 2, rect[3] // 3))
            x += w - tex_rng.randint(0, 8)  # overlap rows slightly for irregularity

    # Moss patches hugging the mortar lines
    for _ in range(22):
        mx, my = tex_rng.randint(0, tex_size - 1), tex_rng.randint(0, tex_size - 1)
        r = tex_rng.randint(2, 6)
        shade = tex_rng.randint(-6, 6)
        moss = (max(84, 104 + shade), max(104, 124 + shade), max(78, 92 + shade))
        _tiled(surf, lambda ox, oy: pygame.draw.circle(surf, moss, (mx + ox, my + oy), r))

    # Creeping vine
    vine = (58, 96, 48)
    vx = tex_rng.randint(20, tex_size - 20)
    vy = 0
    while vy < tex_size:
        step = tex_rng.randint(10, 18)
        nx = vx + tex_rng.randint(-9, 9)
        pygame.draw.line(surf, vine, (vx, vy), (nx, vy + step), 3)
        # little leaves off the vine
        pygame.draw.ellipse(surf, (74, 118, 58),
                            (nx + tex_rng.choice((-7, 5)), vy + step - 4, 7, 4))
        vx, vy = nx, vy + step

    return surf


def create_mossy_fieldstone_door_texture():
    """Mossy fieldstone wall with a recessed wooden entrance: town doorways."""
    tex_size = 256
    surf = pygame.Surface((tex_size, tex_size))
    tex_rng = random.Random(56)

    surf.fill((88, 82, 70))

    # Same fieldstone base as texture 3
    stone_h = 38
    for row in range(tex_size // stone_h + 1):
        y = row * stone_h
        x = -tex_rng.randint(0, 30)
        while x < tex_size:
            w = tex_rng.randint(30, 58)
            h = stone_h - tex_rng.randint(4, 10)
            c = tex_rng.randint(-16, 14)
            col = (
                max(96, min(176, 132 + c)),
                max(92, min(170, 126 + c)),
                max(86, min(160, 114 + c)),
            )
            rect = (x + 2, y + 2, w - 4, h)
            pygame.draw.ellipse(surf, col, rect)
            pygame.draw.ellipse(
                surf, (min(200, col[0] + 22), min(196, col[1] + 22), min(180, col[2] + 18)),
                (rect[0] + 4, rect[1] + 3, rect[2] // 2, rect[3] // 3))
            x += w - tex_rng.randint(0, 8)

    # Subtle moss
    for _ in range(22):
        mx, my = tex_rng.randint(0, tex_size - 1), tex_rng.randint(0, tex_size - 1)
        r = tex_rng.randint(2, 6)
        shade = tex_rng.randint(-6, 6)
        moss = (max(84, 104 + shade), max(104, 124 + shade), max(78, 92 + shade))
        _tiled(surf, lambda ox, oy: pygame.draw.circle(surf, moss, (mx + ox, my + oy), r))

    # Recessed arched wooden door, centered
    dx, dy, dw, dh = 84, 70, 88, 176
    # dark recess around the door so it reads as inset
    pygame.draw.rect(surf, (52, 48, 42), (dx - 10, dy - 10, dw + 20, dh + 10))
    # arch: stacked shrinking slabs + rounded top
    pygame.draw.rect(surf, (70, 46, 26), (dx, dy + 24, dw, dh - 24))
    pygame.draw.ellipse(surf, (70, 46, 26), (dx, dy - 10, dw, 70))
    pygame.draw.rect(surf, (52, 34, 18), (dx, dy + 24, dw, dh - 24), 3)
    # vertical planks
    for i in range(1, 4):
        pygame.draw.line(surf, (54, 36, 20), (dx + i * dw // 4, dy + 14),
                         (dx + i * dw // 4, dy + dh), 2)
    # iron hinges and handle
    pygame.draw.rect(surf, (90, 90, 96), (dx + 4, dy + 40, 12, 5))
    pygame.draw.rect(surf, (90, 90, 96), (dx + dw - 16, dy + 40, 12, 5))
    pygame.draw.circle(surf, (140, 130, 100), (dx + dw - 14, dy + 110), 5)
    # stone step
    pygame.draw.rect(surf, (120, 116, 108), (dx - 14, dy + dh - 4, dw + 28, 14))
    return surf


def create_town_gate_texture():
    """Fortified town gate: wide double doors, crenellated header, heavy iron."""
    tex_size = 256
    surf = pygame.Surface((tex_size, tex_size))
    tex_rng = random.Random(57)

    surf.fill((88, 82, 70))

    # Fieldstone base (same recipe as textures 3 and 7)
    stone_h = 38
    for row in range(tex_size // stone_h + 1):
        y = row * stone_h
        x = -tex_rng.randint(0, 30)
        while x < tex_size:
            w = tex_rng.randint(30, 58)
            h = stone_h - tex_rng.randint(4, 10)
            c = tex_rng.randint(-16, 14)
            col = (
                max(96, min(176, 132 + c)),
                max(92, min(170, 126 + c)),
                max(86, min(160, 114 + c)),
            )
            rect = (x + 2, y + 2, w - 4, h)
            pygame.draw.ellipse(surf, col, rect)
            pygame.draw.ellipse(
                surf, (min(200, col[0] + 22), min(196, col[1] + 22), min(180, col[2] + 18)),
                (rect[0] + 4, rect[1] + 3, rect[2] // 2, rect[3] // 3))
            x += w - tex_rng.randint(0, 8)

    # Crenellated stone header across the top: instantly reads "gate", not "door"
    pygame.draw.rect(surf, (118, 114, 106), (0, 0, tex_size, 34))
    for mx in range(6, tex_size, 44):
        pygame.draw.rect(surf, (134, 130, 122), (mx, 0, 30, 20))
        pygame.draw.rect(surf, (70, 66, 60), (mx, 18, 30, 4))

    # Wide recess: the opening spans most of the wall face
    pygame.draw.rect(surf, (48, 44, 38), (24, 34, tex_size - 48, tex_size - 34))

    # Two massive door leaves
    gate_wood = (74, 48, 27)
    pygame.draw.rect(surf, gate_wood, (30, 60, 96, 196))
    pygame.draw.rect(surf, gate_wood, (130, 60, 96, 196))
    # arch the top of the opening
    pygame.draw.ellipse(surf, gate_wood, (30, 34, 96, 60))
    pygame.draw.ellipse(surf, gate_wood, (130, 34, 96, 60))
    # plank lines per leaf
    for lx in (30, 130):
        for i in (1, 2):
            pygame.draw.line(surf, (52, 34, 19), (lx + i * 32, 70), (lx + i * 32, 256), 2)
    # heavy iron hinges near the outer edges
    for hy in (90, 150, 210):
        pygame.draw.rect(surf, (80, 80, 88), (34, hy, 60, 9))
        pygame.draw.rect(surf, (80, 80, 88), (162, hy, 60, 9))
    # big central iron bands where the leaves meet
    for by in (100, 180):
        pygame.draw.rect(surf, (95, 95, 104), (120, by, 16, 10))
    # ring handles, one per leaf
    pygame.draw.circle(surf, (160, 150, 110), (108, 160), 10, 4)
    pygame.draw.circle(surf, (160, 150, 110), (148, 160), 10, 4)
    # stone threshold
    pygame.draw.rect(surf, (126, 122, 114), (20, 246, tex_size - 40, 10))
    return surf
