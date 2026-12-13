import pygame
import random
import math


# ==========================================
# PROCEDURAL TEXTURES & CACHING
# ==========================================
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


def create_shop_front_texture():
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

def create_shop_wall_texture():
    """Plastered, timber-framed shop wall with a window: no door."""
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


def create_hills_texture():
    """Realistic, cohesive crystalline slate-gray mountain rock texture (256x256 SRCALPHA).
    Uses irregular triangulated rock facets, ridge-crease elevation, crevice ambient
    occlusion, and directional stone micro-grain."""
    tex_size = 256
    surf = pygame.Surface((tex_size, tex_size), pygame.SRCALPHA)
    rng = random.Random(91)

    # 1. Craggy, multi-stepped silhouette with two prominent spires near the top
    # Left (x=0) and right (x=256) share y=112 for seamless horizontal tiling
    ridge_pts = [
        (0, 112),
        (12, 102),
        (24, 106),
        (38, 86),
        (48, 92),
        (64, 66),
        (74, 72),
        (90, 34),     # Secondary spire
        (102, 54),
        (114, 48),
        (124, 62),
        (136, 30),
        (148, 10),    # Primary spire near top of cell
        (160, 38),
        (172, 34),
        (184, 58),
        (196, 52),
        (212, 78),
        (224, 74),
        (240, 98),
        (256, 112),
    ]

    def ridge_y_at(x: float) -> float:
        x = max(0.0, min(float(tex_size), x))
        for i in range(len(ridge_pts) - 1):
            x0, y0 = ridge_pts[i]
            x1, y1 = ridge_pts[i + 1]
            if x0 <= x <= x1:
                if x1 == x0:
                    return float(y0)
                t = (x - x0) / (x1 - x0)
                return y0 + t * (y1 - y0)
        return float(ridge_pts[-1][1])

    # 2. Pseudo-3D geological heightfield with sharp ridge creases + primary spines
    spines = [
        (90.0, 56.0, 28.0, 44.0),     # Secondary spire main ridge
        (90.0, 118.0, 15.0, 34.0),    # Secondary spire inner spur
        (148.0, 132.0, 38.0, 54.0),   # Primary spire central arête
        (148.0, 194.0, 24.0, 44.0),   # Primary spire right buttress
        (64.0, 24.0, 18.0, 38.0),     # Left shoulder ridge
        (212.0, 236.0, 17.0, 38.0),   # Right shoulder ridge
    ]

    # Deterministic phase offsets for folded-sine "ridge noise" (creates sharp fault creases)
    p1, p2, p3, p4 = (rng.uniform(0, math.tau) for _ in range(4))

    def sample_elevation(px: float, py: float) -> tuple[float, float]:
        """Return (z_height, ridge_factor 0..1) for 3D normals and crevice occlusion."""
        ry = ridge_y_at(px)
        depth = max(0.0, py - ry)

        # Base rock mass thickness
        z = min(46.0, depth * 0.25)
        ridge_accum = 0.0

        # Major arêtes descending from spires
        for sx_top, sx_bot, strength, width in spines:
            t = max(0.0, min(1.0, (py - 10.0) / (tex_size - 10.0)))
            sx = sx_top + (sx_bot - sx_top) * t
            dist = abs(px - sx)
            if dist < width:
                falloff = (1.0 - dist / width) ** 1.45
                z += strength * falloff
                ridge_accum = max(ridge_accum, falloff)

        # Sharp crystalline ridge-crease field: 1 - |sin(...)| produces crisp V-valleys & sharp ridges
        u = px * math.tau / tex_size
        v = py * math.tau / tex_size
        crease1 = 1.0 - abs(math.sin(u * 3.0 + v * 1.5 + p1))
        crease2 = 1.0 - abs(math.sin(u * 5.0 - v * 3.0 + p2))
        crease3 = 1.0 - abs(math.sin(u * 8.0 + v * 6.0 + p3))
        micro = math.sin(u * 13.0 - v * 11.0 + p4)

        z += (crease1 ** 1.7) * 14.0 + (crease2 ** 1.8) * 8.5 + (crease3 ** 2.0) * 4.0 + micro * 2.2
        ridge_factor = min(1.0, ridge_accum * 0.65 + (crease1 ** 2) * 0.35)
        return z, ridge_factor

    # 3. Irregular stratified vertex grid (18x18) to eliminate uniform diamond artifacts
    cols, rows = 18, 18
    cell_w = tex_size / cols
    cell_h = tex_size / rows

    grid: list[list[tuple[float, float, float, float]]] = []
    for r in range(rows + 1):
        row_verts: list[tuple[float, float, float, float]] = []
        for c in range(cols + 1):
            bx = c * cell_w
            by = r * cell_h
            jx = 0.0 if (c == 0 or c == cols) else rng.uniform(-cell_w * 0.42, cell_w * 0.42)
            jy = 0.0 if (r == 0 or r == rows) else rng.uniform(-cell_h * 0.42, cell_h * 0.42)
            vx = max(0.0, min(float(tex_size), bx + jx))
            vy = max(0.0, min(float(tex_size), by + jy))
            vz, rf = sample_elevation(vx, vy)
            row_verts.append((vx, vy, vz, rf))
        grid.append(row_verts)

    # 4. Cohesive monochrome slate lighting + crevice ambient occlusion
    # Directional top-left key light + subtle cool sky bounce
    lx, ly, lz = -0.62, -0.48, 0.62
    base_rgb = (112, 118, 128)  # Single cohesive cool slate-gray

    def shade_triangle(
        p0: tuple[float, float, float, float],
        p1: tuple[float, float, float, float],
        p2: tuple[float, float, float, float],
    ) -> None:
        ux, uy, uz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
        vx, vy, vz = p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2]
        nx = uy * vz - uz * vy
        ny = uz * vx - ux * vz
        nz = ux * vy - uy * vx
        if nz < 0:
            nx, ny, nz = -nx, -ny, -nz
        length = math.hypot(nx, ny, nz) or 1.0
        nx, ny, nz = nx / length, ny / length, nz / length

        ndotl = nx * lx + ny * ly + nz * lz
        avg_ridge = (p0[3] + p1[3] + p2[3]) / 3.0
        avg_y = (p0[1] + p1[1] + p2[1]) / 3.0

        # Ambient occlusion darkens deep valleys/crevices between ridges (low avg_ridge)
        ao = 0.84 + 0.22 * avg_ridge
        # Elevation lift near top spires
        alt_lift = (1.0 - avg_y / tex_size) * 0.09
        # Subtle per-facet mineral variance so neighboring coplanar faces still read as distinct rock planes
        facet_jitter = rng.uniform(-0.035, 0.035)

        lum = (0.95 + ndotl * 0.38 + alt_lift + facet_jitter) * ao

        col = (
            max(42, min(198, int(base_rgb[0] * lum))),
            max(46, min(203, int(base_rgb[1] * lum))),
            max(52, min(214, int(base_rgb[2] * lum))),
        )
        pts2d = [
            (int(round(p0[0])), int(round(p0[1]))),
            (int(round(p1[0])), int(round(p1[1]))),
            (int(round(p2[0])), int(round(p2[1]))),
        ]
        pygame.draw.polygon(surf, (*col, 255), pts2d)

        # Softly blended crystalline edge bevel (bright on crests, recessed in troughs)
        bevel = int(10 * ndotl + 6 * (avg_ridge - 0.4))
        edge_col = (
            max(36, min(212, col[0] + bevel)),
            max(40, min(217, col[1] + bevel)),
            max(46, min(226, col[2] + bevel)),
        )
        pygame.draw.polygon(surf, (*edge_col, 255), pts2d, 1)

    # Randomized diagonal split per quad breaks grid regularity
    for r in range(rows):
        for c in range(cols):
            v00 = grid[r][c]
            v10 = grid[r][c + 1]
            v01 = grid[r + 1][c]
            v11 = grid[r + 1][c + 1]
            # Split along shorter diagonal or randomized choice for organic crystal cleavage
            d_main = math.hypot(v11[0] - v00[0], v11[1] - v00[1])
            d_alt = math.hypot(v01[0] - v10[0], v01[1] - v10[1])
            if d_main < d_alt * rng.uniform(0.92, 1.08):
                shade_triangle(v00, v10, v11)
                shade_triangle(v00, v11, v01)
            else:
                shade_triangle(v00, v10, v01)
                shade_triangle(v10, v11, v01)

    # 5. Carve transparent sky above the jagged ridge + crisp rim lighting along the crest
    for x in range(tex_size):
        ry = int(round(ridge_y_at(x)))
        for y in range(0, max(0, ry)):
            surf.set_at((x, y), (0, 0, 0, 0))

        # Subtle sunlit mineral edge along the top silhouette
        for dy, boost in ((0, 22), (1, 10)):
            yy = ry + dy
            if 0 <= yy < tex_size:
                pr, pg, pb, pa = surf.get_at((x, yy))
                if pa > 0:
                    surf.set_at(
                        (x, yy),
                        (min(222, pr + boost), min(226, pg + boost), min(236, pb + boost), 255),
                    )

    # 6. Directional stone striations & fine mineral grain (breaks up flat vector look)
    for _ in range(420):
        x = rng.randint(2, tex_size - 6)
        y = rng.randint(14, tex_size - 4)
        pr, pg, pb, pa = surf.get_at((x, y))
        if pa < 220:
            continue
        # Short 2-3 px diagonal cleavage scratch following rock grain
        d = rng.randint(-11, 10)
        length = rng.randint(2, 4)
        dy_dir = rng.choice((-1, 1))
        for step in range(length):
            sx = x + step
            sy = y + step * dy_dir
            if 0 <= sx < tex_size and 0 <= sy < tex_size:
                sr, sg, sb, sa = surf.get_at((sx, sy))
                if sa > 220:
                    surf.set_at(
                        (sx, sy),
                        (
                            max(38, min(215, sr + d)),
                            max(42, min(220, sg + d)),
                            max(48, min(230, sb + d)),
                            255,
                        ),
                    )

    for _ in range(1600):
        x = rng.randrange(tex_size)
        y = rng.randrange(tex_size)
        pr, pg, pb, pa = surf.get_at((x, y))
        if pa > 220:
            d = rng.randint(-7, 7)
            surf.set_at(
                (x, y),
                (
                    max(38, min(215, pr + d)),
                    max(42, min(220, pg + d)),
                    max(48, min(230, pb + d)),
                    255,
                ),
            )

    return surf


# Named procedural wall textures (easy to expand with new generators/variants)
WALL_TEXTURES: dict[str, pygame.Surface] = {
    "brick": create_running_bond_brick_texture(),
    "brick_alt": create_running_bond_brick_texture_alternative(),
    "organic": create_organic_texture(),
    "mossy_stone": create_mossy_fieldstone_texture(),
    "stone_blocks": create_stone_texture(),
    "shop_front": create_shop_front_texture(),
    "shop_wall": create_shop_wall_texture(),
    "town_door": create_mossy_fieldstone_door_texture(),
    "town_gate": create_town_gate_texture(),
    "hills": create_hills_texture(),
}

# Named procedural floor textures (single Surface or animated list[Surface])
FLOOR_TEXTURES: dict[str, pygame.Surface | list[pygame.Surface]] = {
    "grass": create_grass_texture(),
    "grass_flowers": create_grass_flowers_texture(),
    "water": [create_water_texture(f) for f in range(WATER_FRAME_COUNT)],
    "cobblestone": create_cobblestone_texture(),
}

# Backward-compatible numeric aliases so existing callers don't break immediately
LEGACY_WALL_TEXTURE_KEYS = {
    1: "brick",
    2: "organic",
    3: "mossy_stone",
    4: "shop_front",
    5: "brick_alt",
    6: "shop_wall",
    7: "town_door",
    8: "town_gate",
    9: "mountains",
}

LEGACY_FLOOR_TEXTURE_KEYS = {
    1: "grass",
    2: "water",
    3: "cobblestone",
}
