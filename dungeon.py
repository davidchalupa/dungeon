import math
import random
import sys
import pygame

import numpy as np
from engine.floor_and_sky import FloorCaster, surface_to_array, make_sky, build_floor_luts, draw_sun

from engine.textures import FLOOR_TEXTURES

from assets.items import ITEMS, initialize_item_assets, get_item
from assets.levels import LEVELS
from assets.enemies import ENEMY_STATS
from assets.party_members import party_members, initialize_hero_avatars
from assets.spells import SPELLS
import engine.combat as combat
import engine.renderer as renderer
from engine.procedural_sprites import (
    get_cached_procedural_goblin_ghost,
    get_cached_procedural_cave_spider, SPIDER_ANIM_PHASES,
    get_cached_procedural_slime, SLIME_ANIM_PHASES,
    get_cached_chest_sprite,
)
from ui.hud import draw_party_ui, draw_character_subscreen, draw_spell_book, consume_last_potion_message
from ui.common import VIRTUAL_HEIGHT, VIRTUAL_WIDTH, initialize_fonts, check_party_portrait_click
from ui.map import draw_map
from ui.shop import draw_shop_dialog, handle_shop_key
from ui.loot import draw_loot_dialog, handle_loot_key
from ui.training_hall import draw_training_hall_dialog, handle_training_hall_key
from assets import cell_types
from engine.movement import handle_player_movement
from engine.raycasting import cast_rays
import engine.movement as movement


# ==========================================
# DISPLAY, ASSETS & INITIAL GAME STATE
# ==========================================
pygame.init()

RENDER_WIDTH, RENDER_HEIGHT = 840, 546

info = pygame.display.Info()
DESKTOP_WIDTH = info.current_w
DESKTOP_HEIGHT = info.current_h

INIT_HEIGHT = min(740, int(DESKTOP_HEIGHT * 0.8))
INIT_WIDTH = int(INIT_HEIGHT * (VIRTUAL_WIDTH / VIRTUAL_HEIGHT))

is_fullscreen = False

window = pygame.display.set_mode((INIT_WIDTH, INIT_HEIGHT), pygame.RESIZABLE)
pygame.display.set_caption("Dungeon Engine")

screen = pygame.Surface((RENDER_WIDTH, RENDER_HEIGHT))
game_surface = pygame.Surface((VIRTUAL_WIDTH, VIRTUAL_HEIGHT))

clock = pygame.time.Clock()

font_med, font_large, font_title = initialize_fonts()
initialize_hero_avatars()
initialize_item_assets()

floor_caster = FloorCaster(RENDER_WIDTH, RENDER_HEIGHT)
sky_surface = make_sky(RENDER_WIDTH, RENDER_HEIGHT // 2 + 1)


def _to_frames(entry):
    return entry if isinstance(entry, list) else [entry]


FLOOR_ARRAYS = {
    tid: [surface_to_array(f) for f in _to_frames(entry)]
    for tid, entry in FLOOR_TEXTURES.items()
}

CEILING_COLOR = (40, 40, 50)
FLOOR_COLOR = (60, 50, 40)

current_level_id = 1
level_data = None
WORLD_MAP = None
active_texture_id = None

floor_map_array = None
floor_tex_arrays = {}
floor_kind_lut = None
floor_luts = []

opponents = []
chests = []

posX, posY = 1.5, 1.5
dirX, dirY = -1.0, 0.0
planeX, planeY = 0.0, 0.4

selected_hero_index = 0
viewing_character = None
viewing_spell_book = None
targeting_spell = None
resting_confirmation = False
map_visible = False
spellcaster = None
in_combat = False
current_opponent = None
combat_message = "Exploring the dungeon... Press [R] to Rest."
attack_flash_timer = 0
spell_effect_timer = 0
food_portions = 20
gold = 200
shop_visible = False
loot_visible = False
loot_items = []
loot_source_name = ""
training_hall_visible = False
loot_gold = 0


# ==========================================
# LEVEL & GAMEPLAY HELPERS
# ==========================================
def _expand_opponents(opponent_list):
    """Merges shorthand opponent data with global stats."""
    expanded = []
    for opp in opponent_list:
        full_opp = dict(ENEMY_STATS[opp["type"]])
        full_opp.update({k: v for k, v in opp.items() if k != "type"})
        if "alive" not in full_opp:
            full_opp["alive"] = True
        expanded.append(full_opp)
    return expanded


def _expand_chests(chest_list):
    """Fills chest shorthand with randomized gold and items at level load."""
    expanded = []
    for chest in chest_list:
        pool = chest.get("item_pool") or list(ITEMS.keys())
        count = min(chest.get("item_count", 3), len(pool))
        expanded.append({
            "x": chest["x"],
            "y": chest["y"],
            "gold": random.randint(*chest.get("gold_range", (0, 0))),
            "items": [get_item(item_id) for item_id in random.sample(pool, count)],
            "open": False,
        })
    return expanded


def load_level(level_id):
    global current_level_id, level_data, WORLD_MAP
    global active_texture_id, posX, posY
    global dirX, dirY, planeX, planeY, opponents, in_combat, current_opponent, combat_message, chests
    global floor_map_array, floor_tex_arrays
    global floor_kind_lut, floor_luts

    current_level_id = level_id
    level_data = LEVELS[level_id]
    WORLD_MAP = level_data["map"]
    combat.WORLD_MAP = WORLD_MAP
    active_texture_id = level_data["texture_id"]

    posX, posY = level_data["init_pos"]["x"], level_data["init_pos"]["y"]
    dirX, dirY = -1.0, 0.0
    planeX, planeY = 0.0, 0.4

    opponents = _expand_opponents(level_data["opponents"])
    chests = _expand_chests(level_data.get("chests", []))
    movement.CHEST_COLLIDERS = [(c["x"], c["y"]) for c in chests]
    in_combat = False
    current_opponent = None
    combat_message = "Exploring the dungeon... Press [R] to Rest."

    floor_map_array = np.array(WORLD_MAP)
    floor_tex_arrays = {}
    fid = level_data.get("floor_texture_id")
    if fid:
        floor_tex_arrays[0] = FLOOR_ARRAYS[fid]
    if any(2 in row for row in WORLD_MAP):
        floor_tex_arrays[2] = FLOOR_ARRAYS[2]

    if floor_tex_arrays:
        floor_kind_lut, floor_luts = build_floor_luts(np.array(WORLD_MAP), floor_tex_arrays)
    else:
        floor_kind_lut, floor_luts = None, []


load_level(current_level_id)


def _trigger_enemy_drop(opponent):
    """Rolls for loot when an opponent is slain and opens the loot popup if an item drops."""
    global loot_visible, loot_items, loot_source_name, loot_gold
    drop_chance = opponent.get("drop_chance", 0.0)
    drop_pool = opponent.get("drop_pool", [])
    if drop_pool and random.random() < drop_chance:
        dropped_id = random.choice(drop_pool)
        loot_items = [get_item(dropped_id)]
        loot_gold = 0
        loot_source_name = opponent.get("name", "Enemy")
        loot_visible = True
        return f" Dropped {loot_items[0]['name']}!"
    return ""


def handle_enemy_defeated(hero, opponent, action_summary):
    """Marks opponent defeated, awards EXP, rolls drop, and ends combat."""
    global in_combat, current_opponent, combat_message
    opponent["alive"] = False
    exp_reward = opponent.get("exp_reward", 250)
    msg_suffix = combat.award_party_exp(exp_reward)
    drop_suffix = _trigger_enemy_drop(opponent)
    combat_message = f"Victory! {action_summary}{msg_suffix}{drop_suffix}"
    in_combat = False
    current_opponent = None


def apply_heal_to_hero(caster, target_hero):
    """Applies active Heal spell from caster to target_hero and clears targeting state."""
    global targeting_spell, spellcaster, combat_message
    spell = SPELLS[targeting_spell]
    caster["mp"] -= spell["cost"]
    target_hero["hp"] = min(target_hero["max_hp"], target_hero["hp"] + spell["healing"])
    target_hero["heal_flash"] = 30
    combat_message = f"{caster['name']} casts Heal on {target_hero['name']} for {spell['healing']} HP!"
    if in_combat:
        combat.turn_index += 1
    targeting_spell = None
    spellcaster = None


def select_spell_from_book(hero, spell_idx):
    global viewing_spell_book, targeting_spell, spellcaster, in_combat, current_opponent, combat_message, spell_effect_timer

    if hero.get("hp", 0) <= 0:
        combat_message = f"{hero['name']} is fainted and cannot cast spells!"
        viewing_spell_book = None
        return

    spells = hero.get("spells", [])
    if len(spells) > spell_idx:
        s_name = spells[spell_idx]
        spell = SPELLS[s_name]

        if hero["mp"] >= spell["cost"]:
            if s_name == "Magic Arrow":
                if in_combat and current_opponent and current_opponent["alive"]:
                    hero["mp"] -= spell["cost"]
                    dmg = spell["damage"]
                    current_opponent["hp"] = max(0, current_opponent["hp"] - dmg)
                    spell_effect_timer = 25

                    if current_opponent["hp"] <= 0:
                        handle_enemy_defeated(
                            hero,
                            current_opponent,
                            f"{hero['name']} casts {s_name} and defeats the {current_opponent['name']}!",
                        )
                    else:
                        combat_message = f"{hero['name']} casts {s_name} for {dmg} magical damage! Next turn..."
                        combat.turn_index += 1
                    viewing_spell_book = None
                else:
                    combat_message = "Magic Arrow can only be cast in combat!"
                    viewing_spell_book = None
            elif s_name == "Heal":
                viewing_spell_book = None
                targeting_spell = "Heal"
                spellcaster = hero
                combat_message = "CHOOSE PARTY MEMBER TO HEAL: Press [1-4]"
        else:
            combat_message = f"Not enough mana to cast {s_name}!"
            viewing_spell_book = None


def can_rest_here():
    """Returns (allowed, reason_message) for starting a camp rest."""
    if in_combat:
        return False, "Cannot rest while in combat!"

    for opp in opponents:
        if opp.get("alive", True):
            if math.hypot(opp["x"] - posX, opp["y"] - posY) <= 8.0:
                return False, "Cannot rest! Hostile creatures are nearby!"

    food_cost = len(party_members)
    if food_portions < food_cost:
        return False, f"Not enough food to rest! Need {food_cost} portions (have {food_portions})."

    return True, ""


def perform_rest():
    """Consumes party food and restores HP/MP for all party members."""
    global food_portions, resting_confirmation, combat_message
    food_cost = len(party_members)
    if food_portions >= food_cost:
        food_portions -= food_cost
        for hero in party_members:
            hero["hp"] = hero["max_hp"]
            if "max_mp" in hero:
                hero["mp"] = hero["max_mp"]
            else:
                hero["mp"] = hero.get("mp", 50)
        resting_confirmation = False
        combat_message = f"The party rests, consuming {food_cost} food portions. HP & Mana restored!"
        return True

    resting_confirmation = False
    combat_message = f"Not enough food to rest! Need {food_cost} portions (have {food_portions})."
    return False


def open_nearby_chest():
    """Opens an unopened chest within 1.5 units and triggers loot UI."""
    global gold, loot_gold, loot_items, loot_source_name, loot_visible, combat_message
    for chest in chests:
        if not chest["open"] and math.hypot(chest["x"] - posX, chest["y"] - posY) <= 1.5:
            chest["open"] = True
            gold += chest["gold"]
            loot_gold = chest["gold"]
            loot_items = list(chest["items"])
            loot_source_name = "Treasure Chest"
            loot_visible = True
            combat_message = f"You open the chest and find {chest['gold']} gold!"
            return True
    return False


def interact_with_door_ahead():
    """Checks up to 2.0 units ahead for an interactive door cell and triggers its action."""
    global shop_visible, training_hall_visible, combat_message
    target_cell = None
    for dist in [0.5, 1.0, 1.5, 2.0]:
        cx = int(posX + dirX * dist)
        cy = int(posY + dirY * dist)
        if 0 <= cx < len(WORLD_MAP[0]) and 0 <= cy < len(WORLD_MAP):
            if WORLD_MAP[cy][cx] in (4, 7, 8):
                target_cell = (cx, cy)
                break

    if not target_cell:
        combat_message = "Nothing to interact with nearby."
        return

    doors_config = level_data.get("doors", {})
    action = doors_config.get(target_cell)
    if action == "blacksmith":
        shop_visible = True
        combat_message = "Entered the Blacksmith Shop."
    elif action == "training_hall":
        training_hall_visible = True
        combat_message = "Entered the Training Hall."
    elif action:
        combat_message = f"This door leads to {action} (coming soon!)."
    else:
        combat_message = "This door is locked or leads nowhere."


# ==========================================
# VIEWPORT & RENDERING PIPELINE
# ==========================================
def get_viewport_rect(win_w, win_h):
    """Computes the centered aspect-preserving destination rect on target_window."""
    virtual_aspect = VIRTUAL_WIDTH / VIRTUAL_HEIGHT
    window_aspect = win_w / win_h if win_h > 0 else virtual_aspect

    if window_aspect > virtual_aspect:
        scaled_h = win_h
        scaled_w = int(scaled_h * virtual_aspect)
        scale_x = (win_w - scaled_w) // 2
        scale_y = 0
    else:
        scaled_w = win_w
        scaled_h = int(scaled_w / virtual_aspect)
        scale_x = 0
        scale_y = (win_h - scaled_h) // 2

    return pygame.Rect(scale_x, scale_y, scaled_w, scaled_h)


def window_to_virtual_pos(win_pos, target_window):
    """Maps window mouse coordinates into game_surface virtual coordinates, or None if outside."""
    win_w, win_h = target_window.get_size()
    viewport = get_viewport_rect(win_w, win_h)
    wx, wy = win_pos

    if viewport.width <= 0 or viewport.height <= 0:
        return None
    if not viewport.collidepoint(wx, wy):
        return None

    vx = int((wx - viewport.x) * (VIRTUAL_WIDTH / viewport.width))
    vy = int((wy - viewport.y) * (VIRTUAL_HEIGHT / viewport.height))
    return (vx, vy)


def _apply_dialog_message(current_msg, dialog_msg):
    return dialog_msg if dialog_msg else current_msg


def render_game(screen, game_surface, combat_message, gold, selected_hero_index):
    global spell_effect_timer, attack_flash_timer
    """Render 3D floor/walls, sprites, and all UI overlays."""
    horizon = RENDER_HEIGHT // 2

    if level_data.get("sky"):
        screen.blit(sky_surface, (0, 0))
        draw_sun(screen, dirX, dirY, planeX, planeY)
    else:
        screen.fill(CEILING_COLOR, (0, 0, RENDER_WIDTH, horizon + 1))

    if floor_luts:
        lut = floor_luts[(pygame.time.get_ticks() // 250) % len(floor_luts)]
        floor_caster.draw(posX, posY, dirX, dirY, planeX, planeY, floor_kind_lut, lut)
        scaled = pygame.transform.scale(
            floor_caster.band,
            (RENDER_WIDTH, RENDER_HEIGHT - horizon - 1),
        )
        screen.blit(scaled, (0, horizon + 1))
    else:
        screen.fill(FLOOR_COLOR, (0, horizon + 1, RENDER_WIDTH, RENDER_HEIGHT - horizon - 1))

    tex_res = 256
    ray_cache = cast_rays(posX, posY, dirX, dirY, planeX, planeY, WORLD_MAP, RENDER_WIDTH)

    default_strips = renderer.TEXTURE_STRIPS[active_texture_id]
    shop_door_strips = renderer.TEXTURE_STRIPS.get(4, default_strips)
    shop_wall_strips = renderer.TEXTURE_STRIPS.get(6, default_strips)
    town_door_strips = renderer.TEXTURE_STRIPS.get(7, default_strips)
    town_gate_strips = renderer.TEXTURE_STRIPS.get(8, default_strips)

    for x in range(RENDER_WIDTH):
        data = ray_cache[x]
        if data["hit"] != 1:
            continue

        perpWallDist = data["perpWallDist"]
        side = data["side"]
        wallX = data["wallX"]
        rayDirX = data["rayDirX"]
        rayDirY = data["rayDirY"]

        lineHeight = (
            max(1, int(RENDER_HEIGHT / perpWallDist))
            if perpWallDist > 0
            else RENDER_HEIGHT
        )
        drawStart = (RENDER_HEIGHT - lineHeight) // 2
        drawEnd = drawStart + lineHeight - 1

        texX = int(wallX * tex_res)
        if side == 0 and rayDirX < 0:
            texX = tex_res - texX - 1
        if side == 1 and rayDirY > 0:
            texX = tex_res - texX - 1

        try:
            cell_t = data["cell_type"]
            if cell_t == 4:
                wall_strips = shop_door_strips
            elif cell_t == 6:
                wall_strips = shop_wall_strips
            elif cell_t == 7:
                wall_strips = town_door_strips
            elif cell_t == 8:
                wall_strips = town_gate_strips
            else:
                wall_strips = default_strips

            wall_strip = wall_strips[texX]
            scaled_strip = pygame.transform.scale(wall_strip, (1, lineHeight))

            if side == 1:
                darken = pygame.Surface((1, lineHeight))
                darken.fill((30, 30, 30))
                scaled_strip.blit(darken, (0, 0), special_flags=pygame.BLEND_SUB)

            screen.blit(scaled_strip, (x, drawStart))
        except ValueError:
            fallback_color = (130, 130, 140) if side == 0 else (100, 100, 110)
            pygame.draw.line(screen, fallback_color, (x, drawStart), (x, drawEnd))

    renderables = [("opp", o) for o in opponents if o["alive"]] + [("chest", c) for c in chests]
    renderables.sort(key=lambda e: math.hypot(e[1]["x"] - posX, e[1]["y"] - posY), reverse=True)

    for ent_kind, ent in renderables:
        spriteX = ent["x"] - posX
        spriteY = ent["y"] - posY

        invDet = 1.0 / (planeX * dirY - dirX * planeY)
        transformX = invDet * (dirY * spriteX - dirX * spriteY)
        transformY = invDet * (-planeY * spriteX + planeX * spriteY)

        if transformY > 0.2:
            screenX = int((RENDER_WIDTH / 2) * (1.0 + transformX / transformY))

            is_chest = ent_kind == "chest"
            is_spider = ent_kind == "opp" and ent.get("sprite") == "spider"
            is_slime = ent_kind == "opp" and ent.get("sprite") == "slime"

            if is_chest:
                sprite_scale = 0.5
            elif is_spider:
                sprite_scale = 0.55
            elif is_slime:
                sprite_scale = 0.65
            else:
                sprite_scale = 1.35

            spriteHeight = abs(int(RENDER_HEIGHT / transformY * sprite_scale))
            spriteWidth = abs(int(RENDER_HEIGHT / transformY * sprite_scale))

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
            else:
                vertical_shift = 0

            drawStartY = max(0, (RENDER_HEIGHT - spriteHeight) // 2 + vertical_shift)
            drawEndY = min(RENDER_HEIGHT, (RENDER_HEIGHT + spriteHeight) // 2 + vertical_shift)
            drawStartX = max(0, screenX - spriteWidth // 2)
            drawEndX = min(RENDER_WIDTH, screenX + spriteWidth // 2)

            if drawEndX <= drawStartX or drawEndY <= drawStartY:
                continue

            surf_w = drawEndX - drawStartX
            surf_h = drawEndY - drawStartY

            is_current = ent_kind == "opp" and in_combat and current_opponent == ent
            flashing = is_current and (attack_flash_timer > 0 or spell_effect_timer > 0)

            if is_chest:
                ghost_surf = get_cached_chest_sprite(surf_w, surf_h, ent["open"])
            elif is_spider:
                anim_phase = (pygame.time.get_ticks() // 40) % SPIDER_ANIM_PHASES
                spider_color = (180, 50, 40) if flashing else (45, 42, 40)
                ghost_surf = get_cached_procedural_cave_spider(
                    surf_w, surf_h, spider_color, anim_phase
                )
            elif is_slime:
                anim_phase = (pygame.time.get_ticks() // 120) % SLIME_ANIM_PHASES
                slime_color = (230, 80, 180) if flashing else (50, 210, 100)
                ghost_surf = get_cached_procedural_slime(
                    surf_w, surf_h, slime_color, anim_phase
                )
            else:
                body_color = (200, 60, 60) if flashing else (70, 190, 160)
                breath = int(math.sin(pygame.time.get_ticks() * 0.008 + ent["x"]) * 6)
                ghost_surf = get_cached_procedural_goblin_ghost(
                    surf_w, surf_h, body_color, breath
                )

            span_start = None
            for x in range(drawStartX, drawEndX):
                col_visible = (0 <= x < RENDER_WIDTH) and (transformY <= ray_cache[x]["perpWallDist"] + 1e-4)
                if col_visible and span_start is None:
                    span_start = x
                elif not col_visible and span_start is not None:
                    src_x = span_start - drawStartX
                    span_w = x - span_start
                    screen.blit(ghost_surf.subsurface((src_x, 0, span_w, surf_h)), (span_start, drawStartY))
                    span_start = None

            if span_start is not None:
                src_x = span_start - drawStartX
                span_w = drawEndX - span_start
                screen.blit(ghost_surf.subsurface((src_x, 0, span_w, surf_h)), (span_start, drawStartY))

    if attack_flash_timer > 0:
        attack_flash_timer -= 1

    if spell_effect_timer > 0:
        spell_overlay = pygame.Surface((RENDER_WIDTH, RENDER_HEIGHT), pygame.SRCALPHA)
        spell_overlay.fill((80, 160, 255, 50 + spell_effect_timer * 4))
        screen.blit(spell_overlay, (0, 0))
        pygame.draw.circle(
            screen, (150, 220, 255),
            (RENDER_WIDTH // 2, RENDER_HEIGHT // 2),
            spell_effect_timer * 14, 3
        )
        spell_effect_timer -= 1

    # Assemble on virtual master surface
    game_surface.blit(screen, (0, 0))

    if resting_confirmation:
        rest_box = pygame.Rect(VIRTUAL_WIDTH // 2 - 210, VIRTUAL_HEIGHT // 2 - 60, 420, 120)
        pygame.draw.rect(game_surface, (15, 20, 35), rest_box)
        pygame.draw.rect(game_surface, (100, 180, 255), rest_box, 3)

        title_lbl = font_title.render("REST AT CAMP?", True, (150, 220, 255))
        sub_lbl1 = font_med.render(
            f"Restore HP/Mana? (Cost: {len(party_members)} Food | Have: {food_portions})",
            True,
            (220, 220, 220),
        )
        sub_lbl2 = font_med.render("[Y] Yes, Rest  |  [N / ESC] Cancel", True, (255, 200, 100))

        game_surface.blit(title_lbl, title_lbl.get_rect(center=(rest_box.centerx, rest_box.y + 25)))
        game_surface.blit(sub_lbl1, sub_lbl1.get_rect(center=(rest_box.centerx, rest_box.y + 55)))
        game_surface.blit(sub_lbl2, sub_lbl2.get_rect(center=(rest_box.centerx, rest_box.y + 90)))

    elif targeting_spell is not None:
        banner_rect = pygame.Rect(40, 150, VIRTUAL_WIDTH - 80, 70)
        pygame.draw.rect(game_surface, (10, 40, 20), banner_rect)
        pygame.draw.rect(game_surface, (50, 255, 120), banner_rect, 3)

        banner_title = font_title.render("CHOOSE PARTY MEMBER TO HEAL", True, (100, 255, 150))
        banner_sub = font_med.render(
            "Press party keys [1], [2], [3], or [4]  |  [ESC] to Cancel",
            True,
            (220, 240, 220),
        )

        game_surface.blit(banner_title, banner_title.get_rect(center=(banner_rect.centerx, banner_rect.y + 22)))
        game_surface.blit(banner_sub, banner_sub.get_rect(center=(banner_rect.centerx, banner_rect.y + 48)))

    elif in_combat and current_opponent and current_opponent["alive"]:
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
            f"[{turn_owner}'s Turn] {combat_message}", True, (240, 240, 240)
        )
        action_lbl = font_med.render(
            "Commands: [A] Attack  |  [C] Spell Book  |  [W] Wait", True, (200, 200, 100)
        )

        game_surface.blit(enemy_lbl, (combat_box.x + 15, combat_box.y + 10))
        game_surface.blit(msg_lbl, (combat_box.x + 15, combat_box.y + 35))
        game_surface.blit(action_lbl, (combat_box.x + 15, combat_box.y + 55))
    else:
        max_width = VIRTUAL_WIDTH - 40 - 24
        text_to_render = f"Status: {combat_message} | [1-4] Select (Press again for Sheet) | [C] Spells | [R] Rest"
        lines = []
        words = text_to_render.split()

        current_line = ""
        for word in words:
            test_line = current_line + (" " if current_line else "") + word
            test_surface = font_med.render(test_line, True, (220, 220, 220))
            if test_surface.get_width() <= max_width:
                current_line = test_line
            else:
                lines.append(current_line)
                current_line = word

        if current_line:
            lines.append(current_line)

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

    fullscreen_text = "[F11] Exit Fullscreen" if is_fullscreen else "[F11] Fullscreen"
    txt = font_med.render(
        f"{level_data['name']} | Gold: {gold} | Food: {food_portions} | [F1-F6] Switch Level | {fullscreen_text}",
        True,
        (240, 240, 240),
    )
    game_surface.blit(txt, (10, 10))

    if in_combat and combat.turn_queue and combat.turn_index < len(combat.turn_queue):
        current_actor = combat.turn_queue[combat.turn_index]
    else:
        current_actor = party_members[selected_hero_index]
    draw_party_ui(game_surface, current_actor=current_actor, targeting_active=(targeting_spell is not None))

    if map_visible:
        draw_map(
            game_surface,
            WORLD_MAP,
            (posX, posY),
            (dirX, dirY),
            opponents,
            level_name=level_data["name"],
            floor_texture_id=level_data.get("floor_texture_id"),
            texture_id=level_data.get("texture_id"),
        )
    elif viewing_spell_book is not None:
        draw_spell_book(game_surface, viewing_spell_book)
    elif viewing_character is not None:
        draw_character_subscreen(game_surface, party_members[viewing_character])
    elif shop_visible:
        hero = party_members[selected_hero_index]
        gold, shop_msg = draw_shop_dialog(game_surface, hero, gold)
        combat_message = _apply_dialog_message(combat_message, shop_msg)
    elif loot_visible:
        selected_hero_index, loot_msg = draw_loot_dialog(
            game_surface,
            party_members,
            selected_hero_index,
            loot_items,
            loot_source_name,
            loot_gold,
        )
        combat_message = _apply_dialog_message(combat_message, loot_msg)
    elif training_hall_visible:
        gold, selected_hero_index, hall_msg = draw_training_hall_dialog(
            game_surface, party_members, selected_hero_index, gold
        )
        combat_message = _apply_dialog_message(combat_message, hall_msg)

    return game_surface, combat_message, gold


def present_scaled_surface(target_window, source_surface):
    """Scales source_surface while preserving aspect ratio and centers it on target_window."""
    target_window.fill((0, 0, 0))
    win_w, win_h = target_window.get_size()
    viewport = get_viewport_rect(win_w, win_h)
    scaled_output = pygame.transform.smoothscale(source_surface, (viewport.width, viewport.height))
    target_window.blit(scaled_output, viewport.topleft)


# ==========================================
# INPUT & TURN PROGRESSION
# ==========================================
def handle_mouse_click(event):
    global selected_hero_index, viewing_character, combat_message

    if event.button != 1:
        return

    virtual_pos = window_to_virtual_pos(event.pos, window)
    if virtual_pos is None:
        return

    clicked_idx = check_party_portrait_click(virtual_pos, game_surface)
    if clicked_idx is None:
        return

    target_hero = party_members[clicked_idx]

    if targeting_spell is not None:
        apply_heal_to_hero(spellcaster, target_hero)
    elif training_hall_visible:
        selected_hero_index = clicked_idx
        combat_message = f"Selected {target_hero['name']} for training."
    elif shop_visible:
        selected_hero_index = clicked_idx
        combat_message = f"Shopping with {target_hero['name']}."
    elif viewing_character is not None:
        viewing_character = clicked_idx
        selected_hero_index = clicked_idx
    elif (
        not in_combat
        and viewing_spell_book is None
        and not map_visible
        and not resting_confirmation
        and not shop_visible
    ):
        if target_hero["hp"] > 0:
            if selected_hero_index == clicked_idx:
                viewing_character = clicked_idx
            else:
                selected_hero_index = clicked_idx
        else:
            combat_message = f"{target_hero['name']} is fainted and cannot be selected!"


def handle_keydown(event, current_actor):
    global is_fullscreen, window, resting_confirmation, combat_message
    global targeting_spell, spellcaster, map_visible, viewing_spell_book
    global viewing_character, selected_hero_index, shop_visible, gold
    global training_hall_visible, loot_visible, loot_items, loot_gold

    if event.key == pygame.K_F11:
        is_fullscreen = not is_fullscreen
        if is_fullscreen:
            window = pygame.display.set_mode((DESKTOP_WIDTH, DESKTOP_HEIGHT), pygame.FULLSCREEN)
        else:
            window = pygame.display.set_mode((INIT_WIDTH, INIT_HEIGHT), pygame.RESIZABLE)
        return True

    if resting_confirmation:
        if event.key == pygame.K_y:
            perform_rest()
        elif event.key in (pygame.K_n, pygame.K_ESCAPE):
            resting_confirmation = False
            combat_message = "Resting cancelled."
        return True

    if targeting_spell is not None:
        if event.key == pygame.K_ESCAPE:
            targeting_spell = None
            spellcaster = None
            combat_message = "Spell targeting cancelled."
        elif event.key in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4):
            target_idx = event.key - pygame.K_1
            if target_idx < len(party_members):
                apply_heal_to_hero(spellcaster, party_members[target_idx])
        return True

    if map_visible:
        if event.key in (pygame.K_m, pygame.K_ESCAPE):
            map_visible = False
        return True

    if viewing_spell_book is not None:
        if event.key == pygame.K_ESCAPE:
            viewing_spell_book = None
        elif event.key == pygame.K_1:
            select_spell_from_book(viewing_spell_book, 0)
        elif event.key == pygame.K_2:
            select_spell_from_book(viewing_spell_book, 1)
        return True

    if viewing_character is not None:
        if event.key == pygame.K_ESCAPE:
            viewing_character = None
        else:
            key_map = {pygame.K_1: 0, pygame.K_2: 1, pygame.K_3: 2, pygame.K_4: 3}
            if event.key in key_map:
                viewing_character = key_map[event.key]
        if viewing_character is not None:
            selected_hero_index = viewing_character
        return True

    if shop_visible:
        key_map = {pygame.K_1: 0, pygame.K_2: 1, pygame.K_3: 2, pygame.K_4: 3}
        if event.key in key_map:
            target_idx = key_map[event.key]
            if target_idx < len(party_members):
                selected_hero_index = target_idx
                combat_message = f"Shopping with {party_members[target_idx]['name']}."
        else:
            should_close, gold, shop_msg = handle_shop_key(event, gold)
            if should_close:
                shop_visible = False
            combat_message = _apply_dialog_message(combat_message, shop_msg)
        return True

    if training_hall_visible:
        should_close, gold, selected_hero_index, hall_msg = handle_training_hall_key(
            event, party_members, selected_hero_index, gold
        )
        if should_close:
            training_hall_visible = False
        combat_message = _apply_dialog_message(combat_message, hall_msg)
        return True

    if loot_visible:
        should_close, selected_hero_index, loot_msg = handle_loot_key(
            event, party_members, selected_hero_index, loot_items
        )
        if should_close:
            loot_visible = False
            loot_items = []
            loot_gold = 0
        combat_message = _apply_dialog_message(combat_message, loot_msg)
        return True

    if not in_combat and targeting_spell is None:
        key_mapping = {pygame.K_1: 0, pygame.K_2: 1, pygame.K_3: 2, pygame.K_4: 3}
        if event.key in key_mapping:
            target_idx = key_mapping[event.key]
            target_hero = party_members[target_idx]
            if target_hero["hp"] > 0:
                if selected_hero_index == target_idx:
                    viewing_character = target_idx
                else:
                    selected_hero_index = target_idx
            else:
                combat_message = f"{target_hero['name']} is fainted and cannot be selected!"
        elif event.key == pygame.K_c:
            hero = party_members[selected_hero_index]
            if hero.get("spells"):
                viewing_spell_book = hero
            else:
                combat_message = f"{hero['name']} has no spells!"
        elif event.key == pygame.K_r:
            allowed, reason = can_rest_here()
            if allowed:
                resting_confirmation = True
            else:
                combat_message = reason
        elif event.key == pygame.K_m:
            map_visible = True
        elif event.key == pygame.K_SPACE:
            if not open_nearby_chest():
                interact_with_door_ahead()

    if in_combat and current_opponent and current_opponent["alive"]:
        if current_actor and current_actor != current_opponent:
            hero = current_actor
            if hero["hp"] > 0:
                if event.key == pygame.K_a:
                    dmg = combat.calculate_hero_attack_damage(hero, current_opponent)
                    current_opponent["hp"] = max(0, current_opponent["hp"] - dmg)

                    if current_opponent["hp"] <= 0:
                        handle_enemy_defeated(
                            hero,
                            current_opponent,
                            f"{hero['name']} defeats the {current_opponent['name']}!",
                        )
                    else:
                        combat_message = f"{hero['name']} attacks for {dmg} damage! Next turn..."
                        combat.turn_index += 1
                elif event.key == pygame.K_c:
                    if hero.get("spells"):
                        viewing_spell_book = hero
                    else:
                        combat_message = f"{hero['name']} has no spell book!"
                elif event.key == pygame.K_w:
                    combat_message = f"{hero['name']} waits defensively. Next turn..."
                    combat.turn_index += 1
    else:
        if not in_combat:
            level_keys = {
                pygame.K_F1: 1,
                pygame.K_F2: 2,
                pygame.K_F3: 3,
                pygame.K_F4: 4,
                pygame.K_F5: 5,
                pygame.K_F6: 6,
            }
            if event.key in level_keys:
                load_level(level_keys[event.key])
            elif event.key == pygame.K_ESCAPE:
                return False

    return True


def step_enemy_turn():
    """Advances combat turn queue and executes enemy actions when it is the opponent's turn."""
    global in_combat, combat_message, attack_flash_timer

    if not (in_combat and current_opponent and current_opponent["alive"]):
        return

    if combat.turn_index < len(combat.turn_queue):
        actor = combat.turn_queue[combat.turn_index]
        if "hp" in actor and actor["hp"] <= 0:
            combat.turn_index += 1
        elif actor == current_opponent:
            living_heroes = [h for h in party_members if h["hp"] > 0]
            if living_heroes:
                if combat.has_line_of_sight(posX, posY, current_opponent["x"], current_opponent["y"]):
                    target = random.choice(living_heroes)
                    dmg = combat.calculate_damage(current_opponent, target)
                    target["hp"] = max(0, target["hp"] - dmg)
                    attack_flash_timer = 20
                    combat_message = f"{current_opponent['name']} attacks {target['name']} for {dmg} damage!"

                    if all(h["hp"] <= 0 for h in party_members):
                        combat_message = "Your party has fallen... Press ESC to quit."
                        current_opponent["alive"] = False
                        in_combat = False
                else:
                    combat_message = f"{current_opponent['name']} cannot reach you through the wall!"
            combat.turn_index += 1
    else:
        combat.start_combat_round(current_opponent)


def can_explore():
    return (
        viewing_character is None
        and viewing_spell_book is None
        and targeting_spell is None
        and not resting_confirmation
        and not in_combat
        and not map_visible
        and not shop_visible
        and not training_hall_visible
        and not loot_visible
    )


# ==========================================
# MAIN GAME LOOP
# ==========================================
def main():
    global selected_hero_index, posX, posY, dirX, dirY, planeX, planeY
    global in_combat, current_opponent, combat_message, game_surface, gold

    running = True
    while running:
        if party_members[selected_hero_index]["hp"] <= 0:
            living_indices = [i for i, h in enumerate(party_members) if h["hp"] > 0]
            if living_indices:
                selected_hero_index = living_indices[0]

        for hero in party_members:
            if hero.get("heal_flash", 0) > 0:
                hero["heal_flash"] -= 1

        if in_combat and combat.turn_queue and combat.turn_index < len(combat.turn_queue):
            current_actor = combat.turn_queue[combat.turn_index]
        else:
            current_actor = party_members[selected_hero_index]

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.MOUSEBUTTONDOWN:
                handle_mouse_click(event)
            elif event.type == pygame.KEYDOWN:
                if not handle_keydown(event, current_actor):
                    running = False

        step_enemy_turn()

        if can_explore():
            posX, posY, dirX, dirY, planeX, planeY = handle_player_movement(
                posX, posY, dirX, dirY, planeX, planeY
            )

        if can_explore():
            enc_in_combat, enc_opp, dirX, dirY, planeX, planeY, enc_msg = combat.check_enemy_encounters(
                posX, posY, dirX, dirY, planeX, planeY, opponents, in_combat
            )
            if enc_in_combat and enc_opp:
                in_combat = True
                current_opponent = enc_opp
                combat_message = enc_msg
                combat.start_combat_round(current_opponent)

        game_surface, combat_message, gold = render_game(
            screen, game_surface, combat_message, gold, selected_hero_index
        )

        potion_msg = consume_last_potion_message()
        if potion_msg:
            combat_message = potion_msg
            if in_combat and viewing_character is not None:
                combat.turn_index += 1

        present_scaled_surface(window, game_surface)
        pygame.display.flip()
        clock.tick(60)

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
