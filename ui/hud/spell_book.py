import pygame

from assets.spells import SPELLS
from ui.common import get_fonts


# ==========================================
# SPELL BOOK SUBSCREEN RENDER
# ==========================================
SPELL_ICON_PATHS = {
    "Magic Arrow": "images/magic-arrow.png",
    "Heal": "images/heal.png",
}
_SPELL_ICON_CACHE = {}


def _get_spell_icon(spell_name, size):
    cache_key = (spell_name, size)
    if cache_key in _SPELL_ICON_CACHE:
        return _SPELL_ICON_CACHE[cache_key]

    path = SPELL_ICON_PATHS.get(spell_name)
    if not path:
        _SPELL_ICON_CACHE[cache_key] = None
        return None

    try:
        raw = pygame.image.load(path)
        if pygame.display.get_surface() is not None:
            raw = raw.convert_alpha()
        scaled = pygame.transform.scale(raw, (size, size))
        _SPELL_ICON_CACHE[cache_key] = scaled
        return scaled
    except (pygame.error, OSError):
        _SPELL_ICON_CACHE[cache_key] = None
        return None


def _draw_fallback_spell_icon(surface, s_name, icon_rect):
    pygame.draw.rect(surface, (40, 70, 130), icon_rect)
    if s_name == "Magic Arrow":
        pygame.draw.line(
            surface,
            (200, 240, 255),
            (icon_rect.left + 10, icon_rect.centery),
            (icon_rect.right - 10, icon_rect.centery),
            3,
        )
        pygame.draw.line(
            surface,
            (200, 240, 255),
            (icon_rect.right - 16, icon_rect.centery - 8),
            (icon_rect.right - 10, icon_rect.centery),
            3,
        )
        pygame.draw.line(
            surface,
            (200, 240, 255),
            (icon_rect.right - 16, icon_rect.centery + 8),
            (icon_rect.right - 10, icon_rect.centery),
            3,
        )
    elif s_name == "Heal":
        center_x, center_y = icon_rect.centerx, icon_rect.centery
        pygame.draw.line(
            surface, (255, 180, 180), (center_x - 15, center_y + 1), (center_x + 17, center_y + 1), 2
        )
        pygame.draw.line(
            surface, (255, 180, 180), (center_x + 1, center_y - 15), (center_x + 1, center_y + 17), 3
        )
        pygame.draw.line(
            surface, (255, 80, 80), (center_x, center_y - 16), (center_x, center_y + 16), 3
        )
        pygame.draw.line(
            surface, (255, 80, 80), (center_x - 16, center_y), (center_x + 16, center_y), 3
        )


def draw_spell_book(surface, hero):
    font_med, font_large, _ = get_fonts()
    w = surface.get_width()
    bg_rect = pygame.Rect(0, 0, w, 580)
    pygame.draw.rect(surface, (20, 20, 35), bg_rect)
    pygame.draw.rect(surface, (100, 140, 220), bg_rect, 3)

    title_txt = font_large.render(
        f"Spell Book: {hero['name']} ({hero['class']}) — Mana: {hero['mp']} / {hero['max_mp']}",
        True,
        (160, 210, 255),
    )
    surface.blit(title_txt, (bg_rect.x + 20, bg_rect.y + 15))
    pygame.draw.line(
        surface,
        (60, 80, 120),
        (bg_rect.x + 20, bg_rect.y + 45),
        (bg_rect.right - 20, bg_rect.y + 45),
        1,
    )

    spells = hero.get("spells", [])
    if not spells:
        no_spell_txt = font_large.render("No spells learned.", True, (170, 170, 170))
        surface.blit(no_spell_txt, (bg_rect.x + 25, bg_rect.y + 75))
    else:
        for i, s_name in enumerate(spells):
            spell = SPELLS[s_name]
            sy = bg_rect.y + 75 + i * 85

            spell_box = pygame.Rect(bg_rect.x + 25, sy, bg_rect.width - 50, 70)
            pygame.draw.rect(surface, (30, 30, 48), spell_box)
            pygame.draw.rect(surface, (80, 120, 180), spell_box, 2)

            icon_rect = pygame.Rect(spell_box.x + 12, spell_box.y + 12, 46, 46)
            icon = _get_spell_icon(s_name, icon_rect.width)
            if icon is not None:
                surface.blit(icon, icon_rect)
            else:
                _draw_fallback_spell_icon(surface, s_name, icon_rect)

            name_txt = font_large.render(f"[{i + 1}] {spell['name']}", True, (255, 255, 255))
            cost_txt = font_med.render(f"Cost: {spell['cost']} MP", True, (120, 180, 255))

            if "damage" in spell:
                stat_str = f"Damage: {spell['damage']}"
            elif "healing" in spell:
                stat_str = f"Heal: {spell['healing']}"
            else:
                stat_str = ""

            dmg_txt = font_med.render(stat_str, True, (255, 120, 120))
            desc_txt = font_med.render(spell["desc"], True, (180, 180, 190))

            surface.blit(name_txt, (spell_box.x + 75, spell_box.y + 12))
            surface.blit(cost_txt, (spell_box.x + 280, spell_box.y + 14))
            surface.blit(dmg_txt, (spell_box.x + 400, spell_box.y + 14))
            surface.blit(desc_txt, (spell_box.x + 75, spell_box.y + 38))

    footer_txt = font_med.render(
        "Press [1-2] to Select Spell  |  [ESC] Return", True, (170, 170, 170)
    )
    surface.blit(footer_txt, footer_txt.get_rect(center=(bg_rect.centerx, 520)))
