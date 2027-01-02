import math
import pygame

from assets.party_members import party_members, HERO_PORTRAIT_SIZE
from ui.common import VIRTUAL_HEIGHT, get_fonts, global_party_portrait_rects


# ==========================================
# PARTY UI RENDER (Seamless Bottom Bar)
# ==========================================
def draw_party_ui(surface, current_actor=None, targeting_active=False):
    global_party_portrait_rects.clear()
    font_med, font_large, _ = get_fonts()
    w = surface.get_width()
    ui_top = 546
    ui_height = VIRTUAL_HEIGHT - ui_top  # 194px seamlessly fills the bottom
    bar_rect = pygame.Rect(0, ui_top, w, ui_height)
    pygame.draw.rect(surface, (20, 20, 25), bar_rect)
    pygame.draw.line(surface, (50, 50, 60), (0, ui_top), (w, ui_top), 2)

    spacing = 160
    start_x = (w - (len(party_members) * spacing)) / 2

    total_content_height = HERO_PORTRAIT_SIZE + 6 + 16 + 6 + 5 + 4 + 5
    start_y = ui_top + (ui_height - total_content_height) // 2 + 6
    portrait_offset = (spacing - HERO_PORTRAIT_SIZE) // 2

    for i, hero in enumerate(party_members):
        slot_x = start_x + i * spacing
        cx = slot_x + portrait_offset

        # Create portrait rect in virtual coordinates
        portrait_rect = pygame.Rect(cx, start_y, HERO_PORTRAIT_SIZE, HERO_PORTRAIT_SIZE)
        global_party_portrait_rects.append(portrait_rect)

        surface.blit(hero["avatar"], (cx, start_y))

        # Healing flash effect
        if hero.get("heal_flash", 0) > 0:
            flash_surf = pygame.Surface((HERO_PORTRAIT_SIZE, HERO_PORTRAIT_SIZE), pygame.SRCALPHA)
            alpha = int(140 * (hero["heal_flash"] / 30))
            flash_surf.fill((60, 255, 120, alpha))
            surface.blit(flash_surf, (cx, start_y))
            pygame.draw.rect(surface, (100, 255, 150), (cx, start_y, HERO_PORTRAIT_SIZE, HERO_PORTRAIT_SIZE), 3)

        # Poison highlight
        if hero.get("poisoned"):
            badge_rect = pygame.Rect(cx + HERO_PORTRAIT_SIZE - 24, start_y + 2, 22, 22)
            pygame.draw.rect(surface, (130, 30, 35), badge_rect, border_radius=4)
            pygame.draw.rect(surface, (255, 110, 110), badge_rect, 2, border_radius=4)
            p_txt = font_med.render("P", True, (255, 235, 235))
            surface.blit(p_txt, p_txt.get_rect(center=badge_rect.center))

        # Targeting mode highlight (bright pulsing border & number badge)
        if targeting_active:
            pulse = int(abs(math.sin(pygame.time.get_ticks() * 0.01)) * 100) + 155
            pygame.draw.rect(surface, (pulse, 255, pulse),
                             (cx - 4, start_y - 4, HERO_PORTRAIT_SIZE + 8, HERO_PORTRAIT_SIZE + 8), 4)

            # Badge overlay
            badge_rect = pygame.Rect(cx + HERO_PORTRAIT_SIZE - 28, start_y + 4, 24, 24)
            pygame.draw.rect(surface, (20, 160, 60), badge_rect)
            pygame.draw.rect(surface, (255, 255, 255), badge_rect, 2)
            badge_txt = font_large.render(str(i + 1), True, (255, 255, 255))
            surface.blit(badge_txt, badge_txt.get_rect(center=badge_rect.center))
        elif current_actor == hero:
            pygame.draw.rect(
                surface, (255, 215, 0), (cx - 3, start_y - 3, HERO_PORTRAIT_SIZE + 6, HERO_PORTRAIT_SIZE + 6), 3
            )

        name_y = start_y + HERO_PORTRAIT_SIZE + 6
        name_txt = font_med.render(
            f"[{i + 1}] {hero['name']}",
            True,
            (230, 230, 230) if hero["hp"] > 0 else (120, 120, 120),
        )
        name_rect = name_txt.get_rect(midtop=(slot_x + spacing / 2, name_y))
        surface.blit(name_txt, name_rect)

        hp_bar_width = HERO_PORTRAIT_SIZE - 10
        hp_bar_height = 5
        hp_bar_x = cx + 5
        hp_bar_y = name_y + 16 + 6

        bg_bar_rect = pygame.Rect(hp_bar_x, hp_bar_y, hp_bar_width, hp_bar_height)
        pygame.draw.rect(surface, (60, 30, 30), bg_bar_rect)

        hp_ratio = max(0.0, min(1.0, hero["hp"] / max(1, hero["max_hp"])))
        fill_width = int(hp_bar_width * hp_ratio)
        if fill_width > 0:
            fill_bar_rect = pygame.Rect(hp_bar_x, hp_bar_y, fill_width, hp_bar_height)
            bar_color = (50, 205, 50) if hero["hp"] > 0 else (150, 150, 150)
            pygame.draw.rect(surface, bar_color, fill_bar_rect)
        pygame.draw.rect(surface, (100, 100, 100), bg_bar_rect, 1)

        # MP Bar
        if hero.get("max_mp", 0) > 0:
            mp_bar_y = hp_bar_y + hp_bar_height + 4
            bg_mp_rect = pygame.Rect(hp_bar_x, mp_bar_y, hp_bar_width, hp_bar_height)
            pygame.draw.rect(surface, (30, 30, 60), bg_mp_rect)
            mp_ratio = max(0.0, min(1.0, hero["mp"] / max(1, hero["max_mp"])))
            mp_fill_width = int(hp_bar_width * mp_ratio)
            if mp_fill_width > 0:
                mp_fill_rect = pygame.Rect(hp_bar_x, mp_bar_y, mp_fill_width, hp_bar_height)
                pygame.draw.rect(surface, (70, 150, 255), mp_fill_rect)
            pygame.draw.rect(surface, (80, 80, 120), bg_mp_rect, 1)
