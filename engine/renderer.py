"""Pre-cached vertical wall strips keyed by named procedural wall textures."""

from engine.textures.wall_textures import WALL_TEXTURES

import math
import pygame
import time

from engine.floor_and_sky import draw_sun

from assets.party_members import party_members
import engine.combat as combat
from engine.performance_state import ENABLE_PERF_LOGGING, TOWN_KEYS
from engine.procedural_sprites.goblin_ghost import get_cached_procedural_goblin_ghost
from engine.procedural_sprites.spider import get_cached_procedural_cave_spider, SPIDER_ANIM_PHASES
from engine.procedural_sprites.slime import get_cached_procedural_slime, SLIME_ANIM_PHASES
from engine.procedural_sprites.chest import get_cached_chest_sprite
from engine.procedural_sprites.goblin import get_cached_goblin_sprite, GOBLIN_ANIM_FRAMES
from ui.hud.character_subscreen import draw_character_subscreen
from ui.hud.spell_book import draw_spell_book
from ui.hud.party_ui import draw_party_ui
from ui.common import (
    VIRTUAL_HEIGHT,
    VIRTUAL_WIDTH
)
from ui.map import draw_map
from ui.shop import draw_shop_dialog
from ui.loot import draw_loot_dialog
from ui.training_hall import draw_training_hall_dialog
from engine.raycasting import cast_rays
from engine.lighting import apply_scene_tint


# Pre-cache 1px-wide vertical strips for every registered wall texture
TEXTURE_STRIPS: dict[str, list] = {
    tex_key: [tex.subsurface((x, 0, 1, tex.get_height())) for x in range(tex.get_width())]
    for tex_key, tex in WALL_TEXTURES.items()
}

DARK_TEXTURE_STRIPS: dict[str, list] = {}
for _tex_key, _tex in WALL_TEXTURES.items():
    _dark = _tex.copy()
    _shade = pygame.Surface(_dark.get_size())
    _shade.fill((30, 30, 30))
    _dark.blit(_shade, (0, 0), special_flags=pygame.BLEND_SUB)
    DARK_TEXTURE_STRIPS[_tex_key] = [
        _dark.subsurface((x, 0, 1, _dark.get_height()))
        for x in range(_dark.get_width())
    ]

APPLIES_WORLD_LIGHTING = True


def get_wall_strips(
    wall_tex_grid: list[list[str | None]] | None,
    map_x: int,
    map_y: int,
    fallback_key: str = "mossy_stone",
    *,
    dark: bool = False,
):
    """Returns vertical texture strips for the hit wall cell (x, y)."""
    strip_table = DARK_TEXTURE_STRIPS if dark else TEXTURE_STRIPS
    tex_key = fallback_key
    if wall_tex_grid and 0 <= map_y < len(wall_tex_grid) and 0 <= map_x < len(wall_tex_grid[map_y]):
        candidate = wall_tex_grid[map_y][map_x]
        if candidate in strip_table:
            tex_key = candidate
    return strip_table.get(tex_key) or next(iter(strip_table.values()))


# ==========================================
# GAME RENDERING
# ==========================================

RENDER_WIDTH, RENDER_HEIGHT = 840, 546

CEILING_COLOR = (40, 40, 50)
FLOOR_COLOR = (60, 50, 40)

OPAQUE_WALL_KEYS = frozenset({"mossy_stone", "town_door", "town_gate"})

TOWN_PARENT_SURFACES: frozenset[pygame.Surface] = frozenset(
    parent
    for key in TOWN_KEYS
    if (strips := TEXTURE_STRIPS.get(key))
    and strips
    and (parent := strips[0].get_parent()) is not None
)

_DARKEN_CACHE: dict[int, pygame.Surface] = {}
_STATUS_WRAP_CACHE: dict[tuple[str, int], list[str]] = {}
_STATUS_WRAP_CACHE_MAX = 256
_SPELL_OVERLAY_CACHE: pygame.Surface | None = None


def _get_darken_surface(height: int) -> pygame.Surface:
    surf = _DARKEN_CACHE.get(height)
    if surf is None:
        surf = pygame.Surface((1, height))
        surf.fill((30, 30, 30))
        if len(_DARKEN_CACHE) >= 2048:
            _DARKEN_CACHE.clear()
        _DARKEN_CACHE[height] = surf
    return surf


def _wrap_status_text(font, text: str, max_width: int) -> list[str]:
    cache_key = (text, max_width)
    cached = _STATUS_WRAP_CACHE.get(cache_key)
    if cached is not None:
        return cached

    lines: list[str] = []
    current_line = ""
    for word in text.split():
        test_line = f"{current_line} {word}" if current_line else word
        if font.size(test_line)[0] <= max_width:
            current_line = test_line
        else:
            if current_line:
                lines.append(current_line)
            current_line = word
    if current_line:
        lines.append(current_line)

    if len(_STATUS_WRAP_CACHE) >= _STATUS_WRAP_CACHE_MAX:
        _STATUS_WRAP_CACHE.clear()
    _STATUS_WRAP_CACHE[cache_key] = lines
    return lines


def _get_spell_overlay() -> pygame.Surface:
    global _SPELL_OVERLAY_CACHE
    if _SPELL_OVERLAY_CACHE is None or _SPELL_OVERLAY_CACHE.get_size() != (RENDER_WIDTH, RENDER_HEIGHT):
        _SPELL_OVERLAY_CACHE = pygame.Surface((RENDER_WIDTH, RENDER_HEIGHT), pygame.SRCALPHA)
    return _SPELL_OVERLAY_CACHE


def _resolve_ray_cell(data, pos_x: float, pos_y: float) -> tuple[int, int]:
    """Returns integer (map_x, map_y) for a ray hit, falling back to hit-point projection."""
    if "mapX" in data and "mapY" in data:
        return int(data["mapX"]), int(data["mapY"])

    perp_dist = max(0.0, float(data.get("perpWallDist", 0.0)))
    ray_dx = float(data.get("rayDirX", 0.0))
    ray_dy = float(data.get("rayDirY", 0.0))
    side = int(data.get("side", 0))

    hit_x = pos_x + ray_dx * perp_dist
    hit_y = pos_y + ray_dy * perp_dist
    if side == 0:
        hit_x += 1e-4 if ray_dx >= 0 else -1e-4
    else:
        hit_y += 1e-4 if ray_dy >= 0 else -1e-4

    return int(hit_x), int(hit_y)


def apply_dialog_message(current_msg, dialog_msg):
    return dialog_msg if dialog_msg else current_msg


def render_game(display,
                world,
                combat_state,
                ui_state,
                party_state,
                perf_state,
                clock_state,
                exploration_state,
                floor_caster,
                sky_surface,
                font_med, font_large, font_title):
    """Render 3D floor/walls, sprites, and all UI overlays onto display.game_surface."""
    perf_enabled = ENABLE_PERF_LOGGING
    t0 = time.perf_counter() if perf_enabled else 0.0

    screen = display.screen
    game_surface = display.game_surface
    level_data = world.level_data
    world_map = world.world_map
    pos_x, pos_y = world.pos_x, world.pos_y
    dir_x, dir_y = world.dir_x, world.dir_y
    plane_x, plane_y = world.plane_x, world.plane_y
    current_opponent = combat_state.current_opponent

    is_outdoor = bool(level_data.get("sky"))
    lighting = getattr(world, "lighting", None)
    scene_light = lighting["scene_light"] if lighting else 1.0

    horizon = RENDER_HEIGHT // 2

    if is_outdoor:
        screen.blit(sky_surface, (0, 0))
        if lighting is None:
            draw_sun(screen, dir_x, dir_y, plane_x, plane_y)
        elif lighting.get("sun_visible", False):
            draw_sun(
                screen,
                dir_x,
                dir_y,
                plane_x,
                plane_y,
                azimuth=lighting["sun_azimuth"],
                height=lighting["sun_height"],
                alpha=lighting["sun_alpha"],
            )
    else:
        screen.fill(CEILING_COLOR, (0, 0, RENDER_WIDTH, horizon + 1))

    if world.floor_luts:
        lut = world.floor_luts[(pygame.time.get_ticks() // 250) % len(world.floor_luts)]
        floor_caster.draw(
            pos_x, pos_y, dir_x, dir_y, plane_x, plane_y,
            world.floor_kind_lut,
            lut,
            light_scale=scene_light,
        )
        scaled = pygame.transform.scale(
            floor_caster.band,
            (RENDER_WIDTH, RENDER_HEIGHT - horizon - 1),
        )
        screen.blit(scaled, (0, horizon + 1))
    else:
        screen.fill(FLOOR_COLOR, (0, horizon + 1, RENDER_WIDTH, RENDER_HEIGHT - horizon - 1))

    tex_res = 256
    t_cast0 = time.perf_counter() if perf_enabled else 0.0
    ray_cache = cast_rays(
        pos_x, pos_y, dir_x, dir_y, plane_x, plane_y,
        world_map, RENDER_WIDTH, world.wall_tex_grid,
        solid_grid=world.solid_grid,
        stop_on_opaque_keys=OPAQUE_WALL_KEYS,
    )
    t_cast1 = time.perf_counter() if perf_enabled else 0.0

    frame_layers = 0
    frame_town_layers = 0
    frame_max_h = 0
    frame_max_layers_col = 0

    t_wall0 = time.perf_counter() if perf_enabled else 0.0
    for x in range(RENDER_WIDTH):
        data = ray_cache[x]
        if data["hit"] != 1:
            continue

        rayDirX = data["rayDirX"]
        rayDirY = data["rayDirY"]

        # Far-to-near: opaque nearer walls overdraw what's behind them, while the
        # transparent sky band above a nearer ridge lets taller walls behind it
        # show through.
        layers = data.get("hits") or [data]
        if perf_enabled and len(layers) > frame_max_layers_col:
            frame_max_layers_col = len(layers)

        covered_top = RENDER_HEIGHT
        covered_bottom = 0
        full_column_covered = False

        for layer in layers:
            if full_column_covered:
                break

            perpWallDist = layer["perpWallDist"]
            side = layer["side"]
            wallX = layer["wallX"]

            lineHeight = (
                max(1, int(RENDER_HEIGHT / perpWallDist))
                if perpWallDist > 0
                else RENDER_HEIGHT
            )
            if perf_enabled:
                frame_layers += 1
                if lineHeight > frame_max_h:
                    frame_max_h = lineHeight

            raw_start = (RENDER_HEIGHT - lineHeight) // 2
            raw_end = raw_start + lineHeight
            drawStart = max(0, raw_start)
            drawEnd = min(RENDER_HEIGHT, raw_end)
            vis_h = drawEnd - drawStart
            if vis_h <= 0:
                continue

            # Skip layers completely behind an already-drawn opaque vertical span.
            if covered_bottom > covered_top and drawStart >= covered_top and drawEnd <= covered_bottom:
                continue

            texX = int(wallX * tex_res)
            if side == 0 and rayDirX < 0:
                texX = tex_res - texX - 1
            if side == 1 and rayDirY > 0:
                texX = tex_res - texX - 1

            map_x, map_y = _resolve_ray_cell(layer, pos_x, pos_y)
            wall_strips = get_wall_strips(
                world.wall_tex_grid,
                map_x,
                map_y,
                world.active_texture_id,
                dark=(side == 1),
            )
            if perf_enabled:
                parent = wall_strips[0].get_parent() if wall_strips else None
                if parent in TOWN_PARENT_SURFACES:
                    frame_town_layers += 1
                elif (
                        world.wall_tex_grid
                        and 0 <= map_y < len(world.wall_tex_grid)
                        and 0 <= map_x < len(world.wall_tex_grid[map_y])
                        and world.wall_tex_grid[map_y][map_x] in TOWN_KEYS
                ):
                    frame_town_layers += 1

            try:
                wall_strip = wall_strips[texX % len(wall_strips)]
                strip_h = wall_strip.get_height()
                if vis_h == lineHeight:
                    src_strip = wall_strip
                else:
                    src_y0 = max(0, min(strip_h - 1, int((drawStart - raw_start) * strip_h / lineHeight)))
                    src_y1 = max(src_y0 + 1, min(strip_h, int((drawEnd - raw_start) * strip_h / lineHeight)))
                    src_strip = wall_strip.subsurface((0, src_y0, 1, src_y1 - src_y0))

                scaled_strip = pygame.transform.scale(src_strip, (1, vis_h))
                screen.blit(scaled_strip, (x, drawStart))
            except ValueError:
                fallback_color = (130, 130, 140) if side == 0 else (100, 100, 110)
                pygame.draw.line(screen, fallback_color, (x, drawStart), (x, drawEnd - 1))

            if covered_bottom <= covered_top:
                covered_top = drawStart
                covered_bottom = drawEnd
            else:
                covered_top = min(covered_top, drawStart)
                covered_bottom = max(covered_bottom, drawEnd)

            if covered_top <= 0 and covered_bottom >= RENDER_HEIGHT:
                full_column_covered = True

    t_wall1 = time.perf_counter() if perf_enabled else 0.0

    t_spr0 = time.perf_counter() if perf_enabled else 0.0
    renderables = (
        [("opp", o) for o in world.opponents if o["alive"]]
        + [("chest", c) for c in world.chests]
    )
    renderables.sort(key=lambda e: math.hypot(e[1]["x"] - pos_x, e[1]["y"] - pos_y), reverse=True)

    for ent_kind, ent in renderables:
        spriteX = ent["x"] - pos_x
        spriteY = ent["y"] - pos_y

        invDet = 1.0 / (plane_x * dir_y - dir_x * plane_y)
        transformX = invDet * (dir_y * spriteX - dir_x * spriteY)
        transformY = invDet * (-plane_y * spriteX + plane_x * spriteY)

        if transformY > 0.2:
            screenX = int((RENDER_WIDTH / 2) * (1.0 + transformX / transformY))

            sprite_kind = ent.get("sprite") if ent_kind == "opp" else None
            is_chest = ent_kind == "chest"
            is_spider = sprite_kind == "spider"
            is_slime = sprite_kind == "slime"
            is_goblin = sprite_kind == "goblin"

            if is_chest:
                sprite_scale = 0.5
            elif is_spider:
                sprite_scale = 0.55
            elif is_slime:
                sprite_scale = 0.65
            elif is_goblin:
                sprite_scale = 1.05
            else:
                sprite_scale = 1.35

            spriteHeight = max(10, abs(int(RENDER_HEIGHT / transformY * sprite_scale)))
            spriteWidth = max(10, abs(int(RENDER_HEIGHT / transformY * sprite_scale)))

            if is_chest:
                base_shift = int(spriteHeight * 0.58)
                distance_boost = int(max(0, 80 - spriteHeight) * 0.25) if spriteHeight < 80 else 0
                vertical_shift = base_shift + distance_boost
            elif is_spider:
                base_shift = int(spriteHeight * 0.42)
                distance_boost = int(max(0, 80 - spriteHeight) * 0.35) if spriteHeight < 80 else 0
                vertical_shift = base_shift + distance_boost
            elif is_slime:
                base_shift = int(spriteHeight * 0.38)
                distance_boost = int(max(0, 80 - spriteHeight) * 0.30) if spriteHeight < 80 else 0
                vertical_shift = base_shift + distance_boost
            elif is_goblin:
                base_shift = int(spriteHeight * 0.14)
                distance_boost = int(max(0, 80 - spriteHeight) * 0.15) if spriteHeight < 80 else 0
                vertical_shift = base_shift + distance_boost
            else:
                vertical_shift = 0

            # Unclamped full sprite bounds (used for exact UV/subsurface alignment when clipped)
            full_left = screenX - spriteWidth // 2
            full_top = (RENDER_HEIGHT - spriteHeight) // 2 + vertical_shift

            drawStartY = max(0, full_top)
            drawEndY = min(RENDER_HEIGHT, full_top + spriteHeight)
            drawStartX = max(0, full_left)
            drawEndX = min(RENDER_WIDTH, full_left + spriteWidth)

            if drawEndX <= drawStartX or drawEndY <= drawStartY:
                continue

            surf_w = drawEndX - drawStartX
            surf_h = drawEndY - drawStartY
            crop_x = drawStartX - full_left
            crop_y = drawStartY - full_top

            is_current = ent_kind == "opp" and combat_state.in_combat and current_opponent == ent
            flashing = is_current and (
                combat_state.attack_flash_timer > 0 or combat_state.spell_effect_timer > 0
            )

            if is_chest:
                sprite_surf = get_cached_chest_sprite(spriteWidth, spriteHeight, ent["open"])
            elif is_spider:
                anim_phase = (pygame.time.get_ticks() // 40) % SPIDER_ANIM_PHASES
                spider_color = (180, 50, 40) if flashing else (45, 42, 40)
                sprite_surf = get_cached_procedural_cave_spider(
                    spriteWidth, spriteHeight, spider_color, anim_phase
                )
            elif is_slime:
                anim_phase = (pygame.time.get_ticks() // 120) % SLIME_ANIM_PHASES
                slime_color = (230, 80, 180) if flashing else (50, 210, 100)
                sprite_surf = get_cached_procedural_slime(
                    spriteWidth, spriteHeight, slime_color, anim_phase
                )
            elif is_goblin:
                goblin_state = ent.get("ai_state") or (
                    "attack" if is_current and combat_state.attack_flash_timer > 0 else "walk"
                )
                step_ms = 140 if goblin_state in ("walk", "windup", "attack") else 240
                anim_frame = (pygame.time.get_ticks() // step_ms + int(ent.get("x", 0) * 10)) % GOBLIN_ANIM_FRAMES
                skin_rgb = (215, 75, 65) if flashing else ent.get("skin_rgb", (86, 146, 62))
                tunic_rgb = (160, 55, 50) if flashing else ent.get("tunic_rgb", (118, 66, 44))
                facing = -1 if transformX < -0.15 else 1
                sprite_surf = get_cached_goblin_sprite(
                    width=spriteWidth,
                    height=spriteHeight,
                    anim_frame=anim_frame,
                    state=goblin_state,
                    skin_rgb=skin_rgb,
                    tunic_rgb=tunic_rgb,
                    seed=ent.get("seed", 101),
                    facing=facing,
                )
            else:
                body_color = (200, 60, 60) if flashing else (70, 190, 160)
                breath = int(math.sin(pygame.time.get_ticks() * 0.008 + ent["x"]) * 6)
                sprite_surf = get_cached_procedural_goblin_ghost(
                    spriteWidth, spriteHeight, body_color, breath
                )

            span_start = None
            for x in range(drawStartX, drawEndX):
                col_visible = (0 <= x < RENDER_WIDTH) and (
                    transformY <= ray_cache[x]["perpWallDist"] + 1e-4
                )
                if col_visible and span_start is None:
                    span_start = x
                elif not col_visible and span_start is not None:
                    src_x = crop_x + (span_start - drawStartX)
                    span_w = x - span_start
                    screen.blit(
                        sprite_surf.subsurface((src_x, crop_y, span_w, surf_h)),
                        (span_start, drawStartY),
                    )
                    span_start = None

            if span_start is not None:
                src_x = crop_x + (span_start - drawStartX)
                span_w = drawEndX - span_start
                screen.blit(
                    sprite_surf.subsurface((src_x, crop_y, span_w, surf_h)),
                    (span_start, drawStartY),
                )
    t_spr1 = time.perf_counter() if perf_enabled else 0.0

    t_ui0 = time.perf_counter() if perf_enabled else 0.0
    if combat_state.attack_flash_timer > 0:
        combat_state.attack_flash_timer -= 1

    if combat_state.spell_effect_timer > 0:
        spell_overlay = _get_spell_overlay()
        spell_overlay.fill((80, 160, 255, 50 + combat_state.spell_effect_timer * 4))
        screen.blit(spell_overlay, (0, 0))
        pygame.draw.circle(
            screen,
            (150, 220, 255),
            (RENDER_WIDTH // 2, RENDER_HEIGHT // 2),
            combat_state.spell_effect_timer * 14,
            3,
        )
        combat_state.spell_effect_timer -= 1

    # Scene tint
    if lighting is not None:
    # if is_outdoor and lighting is not None:
        scratch = getattr(display, "_tint_scratch", None)
        display._tint_scratch = apply_scene_tint(screen, lighting["tint"], scratch)

        # Assemble on virtual master surface
    game_surface.blit(screen, (0, 0))

    if ui_state.resting_confirmation:
        # Semi-transparent dark overlay (like shop confirmation)
        dim = pygame.Surface((VIRTUAL_WIDTH, VIRTUAL_HEIGHT), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 140))
        game_surface.blit(dim, (0, 0))

        box_w, box_h = 420, 160
        rest_box = pygame.Rect(
            (VIRTUAL_WIDTH - box_w) // 2,
            (VIRTUAL_HEIGHT - box_h) // 2 - 35,
            box_w,
            box_h
        )

        # Colored border matching danger theme (red-orange like sell confirmation)
        pygame.draw.rect(game_surface, (18, 20, 34), rest_box)
        pygame.draw.rect(game_surface, (220, 80, 75), rest_box, 3)

        # Title text - larger and centered at top
        title_text = "REST AT CAMP?"
        title_color = (150, 220, 255)
        title_surf = font_title.render(title_text, True, title_color)
        game_surface.blit(
            title_surf,
            title_surf.get_rect(center=(rest_box.centerx, rest_box.y + 30))
        )

        # Description text - left-aligned with icon placeholder space
        desc_text = f"Restore HP/Mana? (Cost: {len(party_members)} Food | Have: {party_state.food_portions})"
        desc_color = (240, 235, 230)
        desc_surf = font_med.render(desc_text, True, desc_color)
        game_surface.blit(
            desc_surf,
            desc_surf.get_rect(midleft=(rest_box.x + 40, rest_box.y + 70))
        )

        # Two distinct buttons at bottom - EXACT shop positioning
        btn_w, btn_h = 145, 36

        ui_state._rest_yes_rect = pygame.Rect(
            rest_box.centerx - btn_w - 15,
            rest_box.bottom - 52,
            btn_w,
            btn_h
        )

        ui_state._rest_no_rect = pygame.Rect(
            rest_box.centerx + 15,
            rest_box.bottom - 52,
            btn_w,
            btn_h
        )

        # Button backgrounds (no hover detection yet)
        pygame.draw.rect(game_surface, (30, 90, 48), ui_state._rest_yes_rect)
        pygame.draw.rect(game_surface, (200, 180, 100), ui_state._rest_yes_rect, 2)

        yes_text = "[Y] Yes, Rest"
        yes_lbl = font_med.render(yes_text, True, (240, 255, 240))
        game_surface.blit(yes_lbl, yes_lbl.get_rect(center=ui_state._rest_yes_rect.center))

        pygame.draw.rect(game_surface, (95, 35, 35), ui_state._rest_no_rect)
        pygame.draw.rect(game_surface, (220, 110, 110), ui_state._rest_no_rect, 2)

        no_text = "[N / ESC] Cancel"
        no_lbl = font_med.render(no_text, True, (255, 235, 235))
        game_surface.blit(no_lbl, no_lbl.get_rect(center=ui_state._rest_no_rect.center))

    elif ui_state.targeting_spell is not None:
        banner_rect = pygame.Rect(40, 150, VIRTUAL_WIDTH - 80, 70)
        pygame.draw.rect(game_surface, (10, 40, 20), banner_rect)
        pygame.draw.rect(game_surface, (50, 255, 120), banner_rect, 3)

        banner_title = font_title.render("CHOOSE PARTY MEMBER TO HEAL", True, (100, 255, 150))
        banner_sub = font_med.render(
            "Press party keys [1], [2], [3], or [4]  |  [ESC] to Cancel",
            True,
            (220, 240, 220),
        )

        game_surface.blit(
            banner_title, banner_title.get_rect(center=(banner_rect.centerx, banner_rect.y + 22))
        )
        game_surface.blit(
            banner_sub, banner_sub.get_rect(center=(banner_rect.centerx, banner_rect.y + 48))
        )

    elif combat_state.in_combat and current_opponent and current_opponent["alive"]:
        combat_box = pygame.Rect(20, 40, VIRTUAL_WIDTH - 40, 80)
        pygame.draw.rect(game_surface, (15, 15, 20), combat_box)
        pygame.draw.rect(game_surface, (200, 50, 50), combat_box, 2)

        enemy_lbl = font_large.render(
            f"FIGHTING: {current_opponent['name']} (HP: {current_opponent['hp']}/{current_opponent['max_hp']})",
            True,
            (255, 100, 100),
        )
        turn_owner = (
            combat.turn_queue[combat.turn_index]["name"]
            if (
                combat.turn_queue
                and combat.turn_index < len(combat.turn_queue)
                and combat.turn_queue[combat.turn_index] != current_opponent
            )
            else "Enemy"
        )
        msg_lbl = font_med.render(
            f"[{turn_owner}'s Turn] {party_state.combat_message}", True, (240, 240, 240)
        )
        action_lbl = font_med.render(
            "Commands: [A] Attack  |  [C] Spell Book  |  [W] Wait", True, (200, 200, 100)
        )

        game_surface.blit(enemy_lbl, (combat_box.x + 15, combat_box.y + 10))
        game_surface.blit(msg_lbl, (combat_box.x + 15, combat_box.y + 35))
        game_surface.blit(action_lbl, (combat_box.x + 15, combat_box.y + 55))

    else:
        max_width = VIRTUAL_WIDTH - 40 - 24
        text_to_render = (
            f"Status: {party_state.combat_message} | [1-4] Select (Press again for Sheet) "
            "| [C] Spells | [R] Rest"
        )
        lines = _wrap_status_text(font_med, text_to_render, max_width)

        line_height = font_med.get_linesize() if hasattr(font_med, "get_linesize") else 18
        padding_y = 10
        box_height = max(36, len(lines) * line_height + (padding_y * 2))

        status_box = pygame.Rect(20, 40, VIRTUAL_WIDTH - 40, box_height)
        pygame.draw.rect(game_surface, (15, 15, 20), status_box)
        pygame.draw.rect(game_surface, (80, 80, 100), status_box, 1)

        start_y = status_box.y + padding_y
        for i, line in enumerate(lines):
            y_pos = start_y + (i * line_height)
            surface_text = font_med.render(line, True, (220, 220, 220))
            game_surface.blit(surface_text, (status_box.x + 12, y_pos))

    fullscreen_text = "[F11] Exit Fullscreen" if display.is_fullscreen else "[F11] Fullscreen"
    clock_text = clock_state.format_12h() if clock_state is not None else ""
    header_parts = [
        level_data["name"],
        f"Gold: {party_state.gold}",
        f"Food: {party_state.food_portions}",
    ]
    if clock_text:
        header_parts.append(f"Time: {clock_text}")
    header_parts.extend(["[F1-F6] Switch Level", fullscreen_text])

    txt = font_med.render(" | ".join(header_parts), True, (240, 240, 240))
    game_surface.blit(txt, (10, 10))

    if combat_state.in_combat and combat.turn_queue and combat.turn_index < len(combat.turn_queue):
        current_actor = combat.turn_queue[combat.turn_index]
    else:
        current_actor = party_members[party_state.selected_hero_index]
    draw_party_ui(
        game_surface,
        current_actor=current_actor,
        targeting_active=(ui_state.targeting_spell is not None),
    )

    if ui_state.map_visible:
        draw_map(
            game_surface,
            world_map,
            (pos_x, pos_y),
            (dir_x, dir_y),
            world.opponents,
            level_name=level_data["name"],
            floor_texture_id=level_data.get("floor_texture_id"),
            texture_id=level_data.get("texture_id"),
            floor_tex_grid=world.floor_tex_grid,
            solid_grid=world.solid_grid,
            door_cells=world.door_cells,
            visited_cells=exploration_state.get_visited(level_data['id']),
        )
    elif ui_state.viewing_spell_book is not None:
        draw_spell_book(game_surface, ui_state.viewing_spell_book)
    elif ui_state.viewing_character is not None:
        draw_character_subscreen(game_surface, party_members[ui_state.viewing_character])
    elif ui_state.shop_visible:
        hero = party_members[party_state.selected_hero_index]
        party_state.gold, shop_msg = draw_shop_dialog(game_surface, hero, party_state.gold)
        party_state.combat_message = apply_dialog_message(party_state.combat_message, shop_msg)
    elif ui_state.loot_visible:
        party_state.selected_hero_index, loot_msg = draw_loot_dialog(
            game_surface,
            party_members,
            party_state.selected_hero_index,
            ui_state.loot_items,
            ui_state.loot_source_name,
            ui_state.loot_gold,
        )
        party_state.combat_message = apply_dialog_message(party_state.combat_message, loot_msg)
    elif ui_state.training_hall_visible:
        party_state.gold, party_state.selected_hero_index, hall_msg = draw_training_hall_dialog(
            game_surface, party_members, party_state.selected_hero_index, party_state.gold
        )
        party_state.combat_message = apply_dialog_message(party_state.combat_message, hall_msg)

    if ui_state.pending_quit:
        dim = pygame.Surface((VIRTUAL_WIDTH, VIRTUAL_HEIGHT), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 140))
        game_surface.blit(dim, (0, 0))

        box_w, box_h = 540, 180
        quit_box = pygame.Rect(
            (VIRTUAL_WIDTH - box_w) // 2,
            (VIRTUAL_HEIGHT - box_h) // 2 - 35,
            box_w,
            box_h,
        )

        pygame.draw.rect(game_surface, (18, 20, 34), quit_box)
        pygame.draw.rect(game_surface, (220, 80, 75), quit_box, 3)

        title_surf = font_title.render("QUIT GAME?", True, (255, 150, 140))
        game_surface.blit(
            title_surf,
            title_surf.get_rect(center=(quit_box.centerx, quit_box.y + 30)),
        )

        desc_surf = font_med.render(
            "Save progress to saves/slot_1.json before exiting?",
            True,
            (240, 235, 230),
        )
        game_surface.blit(
            desc_surf,
            desc_surf.get_rect(center=(quit_box.centerx, quit_box.y + 72)),
        )

        quit_error = getattr(ui_state, "quit_error", None)
        if quit_error:
            err_lines = _wrap_status_text(font_med, quit_error, box_w - 40)
            err_surf = font_med.render(err_lines[0], True, (255, 120, 120))
            game_surface.blit(
                err_surf,
                err_surf.get_rect(center=(quit_box.centerx, quit_box.y + 102)),
            )

        btn_w, btn_h = 156, 38
        gap = 14
        total_w = btn_w * 3 + gap * 2
        start_x = quit_box.centerx - total_w // 2
        btn_y = quit_box.bottom - 54

        ui_state._quit_save_rect = pygame.Rect(start_x, btn_y, btn_w, btn_h)
        ui_state._quit_no_save_rect = pygame.Rect(start_x + btn_w + gap, btn_y, btn_w, btn_h)
        ui_state._quit_cancel_rect = pygame.Rect(start_x + (btn_w + gap) * 2, btn_y, btn_w, btn_h)

        # [S] Save & Quit
        pygame.draw.rect(game_surface, (30, 90, 48), ui_state._quit_save_rect)
        pygame.draw.rect(game_surface, (200, 180, 100), ui_state._quit_save_rect, 2)
        save_lbl = font_med.render("[S] Save & Quit", True, (240, 255, 240))
        game_surface.blit(save_lbl, save_lbl.get_rect(center=ui_state._quit_save_rect.center))

        # [Q] Quit without saving
        pygame.draw.rect(game_surface, (95, 35, 35), ui_state._quit_no_save_rect)
        pygame.draw.rect(game_surface, (220, 110, 110), ui_state._quit_no_save_rect, 2)
        no_save_lbl = font_med.render("[Q] Quit", True, (255, 235, 235))
        game_surface.blit(no_save_lbl, no_save_lbl.get_rect(center=ui_state._quit_no_save_rect.center))

        # [ESC] Cancel
        pygame.draw.rect(game_surface, (45, 52, 72), ui_state._quit_cancel_rect)
        pygame.draw.rect(game_surface, (140, 165, 210), ui_state._quit_cancel_rect, 2)
        cancel_lbl = font_med.render("[ESC] Cancel", True, (225, 235, 250))
        game_surface.blit(cancel_lbl, cancel_lbl.get_rect(center=ui_state._quit_cancel_rect.center))

    if getattr(ui_state, "startup_save_prompt", False):
        dim = pygame.Surface((VIRTUAL_WIDTH, VIRTUAL_HEIGHT), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 185))
        game_surface.blit(dim, (0, 0))

        box_w, box_h = 500, 185
        box = pygame.Rect(
            (VIRTUAL_WIDTH - box_w) // 2,
            (VIRTUAL_HEIGHT - box_h) // 2 - 20,
            box_w,
            box_h,
        )
        pygame.draw.rect(game_surface, (18, 20, 34), box)
        pygame.draw.rect(game_surface, (200, 180, 100), box, 3)

        title_surf = font_title.render("SAVED GAME FOUND", True, (245, 225, 150))
        game_surface.blit(title_surf, title_surf.get_rect(center=(box.centerx, box.y + 32)))

        desc_surf = font_med.render(
            "Load saves/slot_1.json or start a new dungeon run?",
            True,
            (235, 235, 240),
        )
        game_surface.blit(desc_surf, desc_surf.get_rect(center=(box.centerx, box.y + 74)))

        err = getattr(ui_state, "startup_error", None)
        if err:
            err_lines = _wrap_status_text(font_med, err, box_w - 40)
            err_surf = font_med.render(err_lines[0], True, (255, 120, 120))
            game_surface.blit(err_surf, err_surf.get_rect(center=(box.centerx, box.y + 104)))

        btn_w, btn_h = 195, 40
        gap = 20
        start_x = box.centerx - (btn_w * 2 + gap) // 2
        btn_y = box.bottom - 56

        ui_state._startup_load_rect = pygame.Rect(start_x, btn_y, btn_w, btn_h)
        ui_state._startup_new_rect = pygame.Rect(start_x + btn_w + gap, btn_y, btn_w, btn_h)

        pygame.draw.rect(game_surface, (30, 90, 48), ui_state._startup_load_rect)
        pygame.draw.rect(game_surface, (200, 180, 100), ui_state._startup_load_rect, 2)
        load_lbl = font_med.render("[L] Load Saved Game", True, (240, 255, 240))
        game_surface.blit(load_lbl, load_lbl.get_rect(center=ui_state._startup_load_rect.center))

        pygame.draw.rect(game_surface, (45, 52, 72), ui_state._startup_new_rect)
        pygame.draw.rect(game_surface, (140, 165, 210), ui_state._startup_new_rect, 2)
        new_lbl = font_med.render("[N] New Game", True, (225, 235, 250))
        game_surface.blit(new_lbl, new_lbl.get_rect(center=ui_state._startup_new_rect.center))

    if perf_enabled:
        t1 = time.perf_counter()
        perf_state.record_and_maybe_log(
            total_ms=(t1 - t0) * 1000.0,
            cast_ms=(t_cast1 - t_cast0) * 1000.0,
            wall_ms=(t_wall1 - t_wall0) * 1000.0,
            sprite_ms=(t_spr1 - t_spr0) * 1000.0,
            ui_ms=(t1 - t_ui0) * 1000.0,
            frame_layers=frame_layers,
            frame_town_layers=frame_town_layers,
            frame_max_h=frame_max_h,
            frame_max_layers_col=frame_max_layers_col,
        )

    return game_surface
