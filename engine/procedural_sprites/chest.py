import pygame


# ==========================================
# CHEST SPRITES
# ==========================================
def create_chest_texture(open_lid=False):
    """Procedural treasure chest on a transparent background, closed or open."""
    tex = 256
    surf = pygame.Surface((tex, tex), pygame.SRCALPHA)
    wood, wood_dark, wood_light = (122, 78, 38), (86, 54, 26), (150, 100, 50)
    inner_wood = (66, 40, 18)
    iron = (105, 105, 115)
    body_top = 110

    # grounded shadow that reaches the very bottom edge of the sprite
    pygame.draw.ellipse(surf, (15, 13, 10, 110), (24, 236, 208, 20))

    # main body with vertical planks
    pygame.draw.rect(surf, wood_dark, (38, body_top, 180, 124), border_radius=6)
    pygame.draw.rect(surf, wood, (44, body_top, 168, 118), border_radius=6)
    for i in range(1, 4):
        pygame.draw.line(surf, wood_dark, (44 + i * 42, body_top + 4),
                         (44 + i * 42, body_top + 114), 2)

    if open_lid:
        # dark interior opening
        pygame.draw.rect(surf, (22, 14, 7), (44, body_top - 28, 168, 32), border_radius=4)
        # lid standing fully upright behind the chest, interior facing us
        pygame.draw.rect(surf, wood_dark, (42, 30, 172, 54), border_radius=6)
        pygame.draw.rect(surf, inner_wood, (48, 36, 160, 42), border_radius=6)
        pygame.draw.rect(surf, iron, (42, 70, 172, 10))
        # gold glints inside the opening
        pygame.draw.circle(surf, (250, 210, 90), (86, body_top - 14), 6)
        pygame.draw.circle(surf, (250, 210, 90), (128, body_top - 10), 4)
    else:
        # domed closed lid
        pygame.draw.rect(surf, wood_dark, (38, 62, 180, 56), border_radius=6)
        pygame.draw.rect(surf, wood, (44, 68, 168, 44), border_radius=6)
        pygame.draw.rect(surf, wood_light, (44, 68, 168, 18), border_radius=6)

    # iron band at body top
    pygame.draw.rect(surf, iron, (38, body_top - 6, 180, 10))
    if not open_lid:
        pygame.draw.rect(surf, iron, (38, 96, 180, 10))

    # hasp: across the seam when closed, hanging loose when open
    if open_lid:
        pygame.draw.rect(surf, iron, (116, 138, 26, 34), border_radius=4)
        pygame.draw.circle(surf, (210, 210, 90), (129, 164), 4)
    else:
        pygame.draw.rect(surf, iron, (112, 84, 34, 40), border_radius=4)
        pygame.draw.circle(surf, (210, 210, 90), (129, 106), 4)
    return surf


CHEST_TEXTURES = {
    False: create_chest_texture(False),
    True: create_chest_texture(True),
}

_CHEST_SPRITE_CACHE = {}


def get_cached_chest_sprite(w, h, open_lid=False):
    """Size-cached chest sprite with the same pattern as procedural_sprites."""
    key = (w, h, bool(open_lid))
    if key not in _CHEST_SPRITE_CACHE:
        base = CHEST_TEXTURES[bool(open_lid)]
        _CHEST_SPRITE_CACHE[key] = pygame.transform.scale(
            base, (max(1, w), max(1, h)))
    return _CHEST_SPRITE_CACHE[key]
