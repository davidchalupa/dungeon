from dataclasses import dataclass, field
import math
import random
import sys
import pygame
import time

import numpy as np
from engine.floor_and_sky import FloorCaster, make_sky, draw_sun

from assets.level_loader import (
    compile_level,
    load_levels_from_dir,
    resolve_wall_texture_key,
)
from assets.items import ITEMS, initialize_item_assets, get_item
from assets.enemies import ENEMY_STATS
from assets.party_members import party_members, initialize_hero_avatars
from assets.spells import SPELLS
import engine.combat as combat
import engine.renderer as renderer
from engine.procedural_sprites.goblin_ghost import get_cached_procedural_goblin_ghost
from engine.procedural_sprites.spider import get_cached_procedural_cave_spider, SPIDER_ANIM_PHASES
from engine.procedural_sprites.slime import get_cached_procedural_slime, SLIME_ANIM_PHASES
from engine.procedural_sprites.chest import get_cached_chest_sprite
from engine.procedural_sprites.goblin import get_cached_goblin_sprite, GOBLIN_ANIM_FRAMES
from ui.hud import (
    draw_party_ui,
    draw_character_subscreen,
    draw_spell_book,
    consume_last_potion_message,
)
from ui.common import (
    VIRTUAL_HEIGHT,
    VIRTUAL_WIDTH,
    initialize_fonts,
    check_party_portrait_click,
)
from ui.map import draw_map
from ui.shop import draw_shop_dialog, handle_shop_key
from ui.loot import draw_loot_dialog, handle_loot_key
from ui.training_hall import draw_training_hall_dialog, handle_training_hall_key
from engine.movement import handle_player_movement
from engine.raycasting import cast_rays
import engine.movement as movement


# ==========================================
# SCOPED STATE OBJECTS
# ==========================================
@dataclass
class DisplayState:
    window: pygame.Surface
    screen: pygame.Surface
    game_surface: pygame.Surface
    is_fullscreen: bool = False


@dataclass
class WorldState:
    level_id: int = 1
    level_data: dict | None = None
    world_map: list | None = None
    solid_grid: list[list[bool]] | None = None
    wall_tex_grid: list[list[str | None]] | None = None
    floor_tex_grid: list[list[str | None]] | None = None
    actions_by_cell: dict[tuple[int, int], dict] = field(default_factory=dict)
    step_actions_by_cell: dict[tuple[int, int], dict] = field(default_factory=dict)
    door_cells: set[tuple[int, int]] = field(default_factory=set)
    active_texture_id: int | str | None = None
    pos_x: float = 1.5
    pos_y: float = 1.5
    dir_x: float = -1.0
    dir_y: float = 0.0
    plane_x: float = 0.0
    plane_y: float = 0.4
    opponents: list = field(default_factory=list)
    chests: list = field(default_factory=list)
    entrances: list = field(default_factory=list)
    floor_kind_lut: np.ndarray | None = None
    floor_luts: list = field(default_factory=list)
    last_step_cell: tuple[int, int] | None = None


@dataclass
class CombatState:
    in_combat: bool = False
    current_opponent: dict | None = None
    attack_flash_timer: int = 0
    spell_effect_timer: int = 0


@dataclass
class PartyProgressState:
    gold: int = 200
    food_portions: int = 20
    selected_hero_index: int = 0
    combat_message: str = "Exploring the dungeon... Press [R] to Rest."


@dataclass
class UIState:
    viewing_character: int | None = None
    viewing_spell_book: dict | None = None
    targeting_spell: str | None = None
    spellcaster: dict | None = None
    resting_confirmation: bool = False
    pending_quit = False
    map_visible: bool = False
    shop_visible: bool = False
    training_hall_visible: bool = False
    loot_visible: bool = False
    loot_items: list = field(default_factory=list)
    loot_source_name: str = ""
    loot_gold: int = 0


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

_initial_window = pygame.display.set_mode((INIT_WIDTH, INIT_HEIGHT), pygame.RESIZABLE)
pygame.display.set_caption("Dungeon Engine")

display = DisplayState(
    window=_initial_window,
    screen=pygame.Surface((RENDER_WIDTH, RENDER_HEIGHT)),
    game_surface=pygame.Surface((VIRTUAL_WIDTH, VIRTUAL_HEIGHT)),
    is_fullscreen=False,
)

clock = pygame.time.Clock()

font_med, font_large, font_title = initialize_fonts()
initialize_hero_avatars()
initialize_item_assets()

floor_caster = FloorCaster(RENDER_WIDTH, RENDER_HEIGHT)
sky_surface = make_sky(RENDER_WIDTH, RENDER_HEIGHT // 2 + 1)

RAW_LEVELS: dict[int, dict] = load_levels_from_dir()

CEILING_COLOR = (40, 40, 50)
FLOOR_COLOR = (60, 50, 40)

world = WorldState()
combat_state = CombatState()
party_state = PartyProgressState()
ui_state = UIState()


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


def _apply_orientation(dir_x: float, dir_y: float):
    """Sets normalized facing vector and perpendicular camera plane."""
    length = math.hypot(dir_x, dir_y)
    if length <= 1e-6:
        dir_x, dir_y = -1.0, 0.0
    else:
        dir_x, dir_y = dir_x / length, dir_y / length

    plane_scale = 0.4
    world.dir_x = dir_x
    world.dir_y = dir_y
    world.plane_x = dir_y * plane_scale
    world.plane_y = -dir_x * plane_scale


def load_level(level_id, spawn: dict | None = None):
    raw_level = RAW_LEVELS[level_id]
    compiled = compile_level(raw_level)
    world_map = compiled["world_map"]

    combat.WORLD_MAP = world_map
    combat.SOLID_GRID = compiled["solid_grid"]
    combat.FLOOR_TEX_GRID = compiled["floor_tex_grid"]

    world.level_id = level_id
    world.level_data = raw_level
    world.world_map = world_map
    world.solid_grid = compiled["solid_grid"]
    world.wall_tex_grid = compiled["wall_tex_grid"]
    world.floor_tex_grid = compiled.get("floor_tex_grid")
    world.entrances = compiled.get("entrances", [])
    world.actions_by_cell = compiled["actions_by_cell"]
    world.step_actions_by_cell = compiled["step_actions_by_cell"]
    world.door_cells = compiled.get("door_cells", set())
    world.active_texture_id = resolve_wall_texture_key(
        raw_level.get("default_wall", raw_level.get("texture_id", compiled["default_wall"])),
        fallback=compiled["default_wall"],
    )

    init_pos = compiled["init_pos"]
    if spawn:
        world.pos_x = float(spawn.get("x", init_pos["x"]))
        world.pos_y = float(spawn.get("y", init_pos["y"]))
        if "dir_x" in spawn or "dir_y" in spawn:
            _apply_orientation(
                float(spawn.get("dir_x", -1.0)),
                float(spawn.get("dir_y", 0.0)),
            )
        else:
            _apply_orientation(-1.0, 0.0)
    else:
        world.pos_x = float(init_pos["x"])
        world.pos_y = float(init_pos["y"])
        _apply_orientation(-1.0, 0.0)

    world.opponents = _expand_opponents(compiled["opponents"])
    world.chests = _expand_chests(compiled["chests"])
    movement.SOLID_GRID = world.solid_grid
    movement.CHEST_COLLIDERS = [(c["x"], c["y"]) for c in world.chests]

    combat_state.in_combat = False
    combat_state.current_opponent = None
    party_state.combat_message = "Exploring the dungeon... Press [R] to Rest."

    world.floor_kind_lut = compiled["floor_kind_lut"]
    world.floor_luts = compiled["floor_luts"]
    world.last_step_cell = (int(world.pos_x), int(world.pos_y))


load_level(world.level_id)


def _execute_cell_action(action: dict) -> bool:
    """Executes a door or cell action dict; returns True if an action ran."""
    if not action:
        return False

    action_type = action.get("type")
    if action_type == "open_ui":
        ui_target = action.get("ui")
        if ui_target == "blacksmith":
            ui_state.shop_visible = True
            party_state.combat_message = "Entered the Blacksmith Shop."
            return True
        if ui_target == "training_hall":
            ui_state.training_hall_visible = True
            party_state.combat_message = "Entered the Training Hall."
            return True
        if ui_target:
            party_state.combat_message = f"This door leads to {ui_target} (coming soon!)."
            return True
    elif action_type == "warp":
        raw_target = action.get("target_level_id")
        try:
            target_id = int(raw_target) if raw_target is not None else None
        except (TypeError, ValueError):
            target_id = None

        if target_id in RAW_LEVELS:
            spawn = action.get("spawn")
            load_level(target_id, spawn=spawn)
            level_name = (world.level_data or {}).get("name", f"Level {target_id}")
            party_state.combat_message = f"Entered {level_name}."
            return True
        party_state.combat_message = "This passage leads nowhere."
        return True

    return False


def _trigger_enemy_drop(opponent):
    """Rolls for loot when an opponent is slain and opens the loot popup if an item drops."""
    drop_chance = opponent.get("drop_chance", 0.0)
    drop_pool = opponent.get("drop_pool", [])
    if drop_pool and random.random() < drop_chance:
        dropped_id = random.choice(drop_pool)
        ui_state.loot_items = [get_item(dropped_id)]
        ui_state.loot_gold = 0
        ui_state.loot_source_name = opponent.get("name", "Enemy")
        ui_state.loot_visible = True
        return f" Dropped {ui_state.loot_items[0]['name']}!"
    return ""


def handle_enemy_defeated(hero, opponent, action_summary):
    """Marks opponent defeated, awards EXP, rolls drop, and ends combat."""
    opponent["alive"] = False
    exp_reward = opponent.get("exp_reward", 250)
    msg_suffix = combat.award_party_exp(exp_reward)
    drop_suffix = _trigger_enemy_drop(opponent)
    party_state.combat_message = f"Victory! {action_summary}{msg_suffix}{drop_suffix}"
    combat_state.in_combat = False
    combat_state.current_opponent = None


def apply_heal_to_hero(caster, target_hero):
    """Applies active Heal spell from caster to target_hero and clears targeting state."""
    spell = SPELLS[ui_state.targeting_spell]
    caster["mp"] -= spell["cost"]
    target_hero["hp"] = min(target_hero["max_hp"], target_hero["hp"] + spell["healing"])
    target_hero["heal_flash"] = 30
    party_state.combat_message = (
        f"{caster['name']} casts Heal on {target_hero['name']} for {spell['healing']} HP!"
    )
    if combat_state.in_combat:
        combat.turn_index += 1
    ui_state.targeting_spell = None
    ui_state.spellcaster = None


def select_spell_from_book(hero, spell_idx):
    if hero.get("hp", 0) <= 0:
        party_state.combat_message = f"{hero['name']} is fainted and cannot cast spells!"
        ui_state.viewing_spell_book = None
        return

    spells = hero.get("spells", [])
    if len(spells) > spell_idx:
        s_name = spells[spell_idx]
        spell = SPELLS[s_name]

        if hero["mp"] >= spell["cost"]:
            if s_name == "Magic Arrow":
                opp = combat_state.current_opponent
                if combat_state.in_combat and opp and opp["alive"]:
                    hero["mp"] -= spell["cost"]
                    dmg = spell["damage"]
                    opp["hp"] = max(0, opp["hp"] - dmg)
                    combat_state.spell_effect_timer = 25

                    if opp["hp"] <= 0:
                        handle_enemy_defeated(
                            hero,
                            opp,
                            f"{hero['name']} casts {s_name} and defeats the {opp['name']}!",
                        )
                    else:
                        party_state.combat_message = (
                            f"{hero['name']} casts {s_name} for {dmg} magical damage! Next turn..."
                        )
                        combat.turn_index += 1
                    ui_state.viewing_spell_book = None
                else:
                    party_state.combat_message = "Magic Arrow can only be cast in combat!"
                    ui_state.viewing_spell_book = None
            elif s_name == "Heal":
                ui_state.viewing_spell_book = None
                ui_state.targeting_spell = "Heal"
                ui_state.spellcaster = hero
                party_state.combat_message = "CHOOSE PARTY MEMBER TO HEAL: Press [1-4]"
        else:
            party_state.combat_message = f"Not enough mana to cast {s_name}!"
            ui_state.viewing_spell_book = None


def can_rest_here():
    """Returns (allowed, reason_message) for starting a camp rest."""
    if combat_state.in_combat:
        return False, "Cannot rest while in combat!"

    for opp in world.opponents:
        if opp.get("alive", True):
            if math.hypot(opp["x"] - world.pos_x, opp["y"] - world.pos_y) <= 8.0:
                return False, "Cannot rest! Hostile creatures are nearby!"

    food_cost = len(party_members)
    if party_state.food_portions < food_cost:
        return (
            False,
            f"Not enough food to rest! Need {food_cost} portions (have {party_state.food_portions}).",
        )

    return True, ""


def perform_rest():
    """Consumes party food and restores HP/MP for all party members."""
    food_cost = len(party_members)
    if party_state.food_portions >= food_cost:
        party_state.food_portions -= food_cost
        for hero in party_members:
            hero["hp"] = hero["max_hp"]
            if "max_mp" in hero:
                hero["mp"] = hero["max_mp"]
            else:
                hero["mp"] = hero.get("mp", 50)
        ui_state.resting_confirmation = False
        party_state.combat_message = (
            f"The party rests, consuming {food_cost} food portions. HP & Mana restored!"
        )
        return True

    ui_state.resting_confirmation = False
    party_state.combat_message = (
        f"Not enough food to rest! Need {food_cost} portions (have {party_state.food_portions})."
    )
    return False


def open_nearby_chest():
    """Opens an unopened chest within 1.5 units and triggers loot UI."""
    for chest in world.chests:
        if not chest["open"] and math.hypot(chest["x"] - world.pos_x, chest["y"] - world.pos_y) <= 1.5:
            chest["open"] = True
            party_state.gold += chest["gold"]
            ui_state.loot_gold = chest["gold"]
            ui_state.loot_items = list(chest["items"])
            ui_state.loot_source_name = "Treasure Chest"
            ui_state.loot_visible = True
            party_state.combat_message = f"You open the chest and find {chest['gold']} gold!"
            return True
    return False


def interact_with_door_ahead():
    """Checks up to 2.0 units ahead for an interactive door/cell and triggers its action."""
    world_map = world.world_map
    target_cell = None
    for dist in [0.5, 1.0, 1.5, 2.0]:
        cx = int(world.pos_x + world.dir_x * dist)
        cy = int(world.pos_y + world.dir_y * dist)
        if 0 <= cx < len(world_map[0]) and 0 <= cy < len(world_map):
            if (cx, cy) in world.actions_by_cell or (cx, cy) in world.door_cells:
                target_cell = (cx, cy)
                break

    if not target_cell:
        party_state.combat_message = "Nothing to interact with nearby."
        return

    action = world.actions_by_cell.get(target_cell)
    if action:
        _execute_cell_action(action)
    else:
        party_state.combat_message = "This door is locked or leads nowhere."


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


ENABLE_PERF_LOGGING = True
_TOWN_KEYS = {"mossy_stone", "town_door", "town_gate"}


@dataclass
class PerfWindowState:
    last_log: float = 0.0
    frames: int = 0
    total_ms: float = 0.0
    cast_ms: float = 0.0
    wall_ms: float = 0.0
    sprite_ms: float = 0.0
    ui_ms: float = 0.0
    layers: int = 0
    town_layers: int = 0
    max_h: int = 0
    max_layers_col: int = 0

    def reset(self) -> None:
        self.frames = 0
        self.total_ms = 0.0
        self.cast_ms = 0.0
        self.wall_ms = 0.0
        self.sprite_ms = 0.0
        self.ui_ms = 0.0
        self.layers = 0
        self.town_layers = 0
        self.max_h = 0
        self.max_layers_col = 0

    def record_and_maybe_log(
        self,
        *,
        total_ms: float,
        cast_ms: float,
        wall_ms: float,
        sprite_ms: float,
        ui_ms: float,
        frame_layers: int,
        frame_town_layers: int,
        frame_max_h: int,
        frame_max_layers_col: int,
        log_interval_s: float = 0.5,
        spike_threshold_ms: float = 33.3,
    ) -> None:
        self.frames += 1
        self.total_ms += total_ms
        self.cast_ms += cast_ms
        self.wall_ms += wall_ms
        self.sprite_ms += sprite_ms
        self.ui_ms += ui_ms
        self.layers += frame_layers
        self.town_layers += frame_town_layers
        self.max_h = max(self.max_h, frame_max_h)
        self.max_layers_col = max(self.max_layers_col, frame_max_layers_col)

        now = time.monotonic()
        spike = total_ms > spike_threshold_ms
        if spike or (now - self.last_log) >= log_interval_s:
            n = max(1, self.frames)
            tag = "SPIKE" if spike else "AVG"
            print(
                f"[render_game {tag}] total={self.total_ms / n:.1f}ms "
                f"(cast={self.cast_ms / n:.1f}, wall={self.wall_ms / n:.1f}, "
                f"spr={self.sprite_ms / n:.1f}, ui={self.ui_ms / n:.1f}) "
                f"layers={self.layers / n:.1f} town={self.town_layers / n:.1f} "
                f"max_col={self.max_layers_col} max_h={self.max_h}"
            )
            self.last_log = now
            self.reset()


perf_state = PerfWindowState()


def render_game():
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

    horizon = RENDER_HEIGHT // 2

    if level_data.get("sky"):
        screen.blit(sky_surface, (0, 0))
        draw_sun(screen, dir_x, dir_y, plane_x, plane_y)
    else:
        screen.fill(CEILING_COLOR, (0, 0, RENDER_WIDTH, horizon + 1))

    if world.floor_luts:
        lut = world.floor_luts[(pygame.time.get_ticks() // 250) % len(world.floor_luts)]
        floor_caster.draw(pos_x, pos_y, dir_x, dir_y, plane_x, plane_y, world.floor_kind_lut, lut)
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
    )
    t_cast1 = time.perf_counter() if perf_enabled else 0.0

    frame_layers = 0
    frame_town_layers = 0
    frame_max_h = 0
    frame_max_layers_col = 0

    town_strips = (
        tuple(
            s[0].get_parent()
            for key in _TOWN_KEYS
            if (s := renderer.TEXTURE_STRIPS.get(key)) and s[0].get_parent() is not None
        )
        if perf_enabled
        else ()
    )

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

        for layer in reversed(layers):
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

            drawStart = (RENDER_HEIGHT - lineHeight) // 2
            drawEnd = drawStart + lineHeight - 1

            texX = int(wallX * tex_res)
            if side == 0 and rayDirX < 0:
                texX = tex_res - texX - 1
            if side == 1 and rayDirY > 0:
                texX = tex_res - texX - 1

            map_x, map_y = _resolve_ray_cell(layer, pos_x, pos_y)
            wall_strips = renderer.get_wall_strips(
                world.wall_tex_grid, map_x, map_y, world.active_texture_id
            )
            if perf_enabled:
                if wall_strips and wall_strips[0].get_parent() in town_strips:
                    frame_town_layers += 1
                elif (
                    world.wall_tex_grid
                    and 0 <= map_y < len(world.wall_tex_grid)
                    and 0 <= map_x < len(world.wall_tex_grid[map_y])
                    and world.wall_tex_grid[map_y][map_x] in _TOWN_KEYS
                ):
                    frame_town_layers += 1

            try:
                wall_strip = wall_strips[texX % len(wall_strips)]
                scaled_strip = pygame.transform.scale(wall_strip, (1, lineHeight))

                if side == 1:
                    darken = pygame.Surface((1, lineHeight))
                    darken.fill((30, 30, 30))
                    scaled_strip.blit(darken, (0, 0), special_flags=pygame.BLEND_SUB)

                screen.blit(scaled_strip, (x, drawStart))
            except ValueError:
                fallback_color = (130, 130, 140) if side == 0 else (100, 100, 110)
                pygame.draw.line(screen, fallback_color, (x, drawStart), (x, drawEnd))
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
        spell_overlay = pygame.Surface((RENDER_WIDTH, RENDER_HEIGHT), pygame.SRCALPHA)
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

    # Assemble on virtual master surface
    game_surface.blit(screen, (0, 0))

    if ui_state.resting_confirmation:
        rest_box = pygame.Rect(VIRTUAL_WIDTH // 2 - 210, VIRTUAL_HEIGHT // 2 - 60, 420, 120)
        pygame.draw.rect(game_surface, (15, 20, 35), rest_box)
        pygame.draw.rect(game_surface, (100, 180, 255), rest_box, 3)

        title_lbl = font_title.render("REST AT CAMP?", True, (150, 220, 255))
        sub_lbl1 = font_med.render(
            f"Restore HP/Mana? (Cost: {len(party_members)} Food | Have: {party_state.food_portions})",
            True,
            (220, 220, 220),
        )
        sub_lbl2 = font_med.render("[Y] Yes, Rest  |  [N / ESC] Cancel", True, (255, 200, 100))

        game_surface.blit(title_lbl, title_lbl.get_rect(center=(rest_box.centerx, rest_box.y + 25)))
        game_surface.blit(sub_lbl1, sub_lbl1.get_rect(center=(rest_box.centerx, rest_box.y + 55)))
        game_surface.blit(sub_lbl2, sub_lbl2.get_rect(center=(rest_box.centerx, rest_box.y + 90)))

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

    fullscreen_text = "[F11] Exit Fullscreen" if display.is_fullscreen else "[F11] Fullscreen"
    txt = font_med.render(
        f"{level_data['name']} | Gold: {party_state.gold} | Food: {party_state.food_portions} "
        f"| [F1-F6] Switch Level | {fullscreen_text}",
        True,
        (240, 240, 240),
    )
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
        )
    elif ui_state.viewing_spell_book is not None:
        draw_spell_book(game_surface, ui_state.viewing_spell_book)
    elif ui_state.viewing_character is not None:
        draw_character_subscreen(game_surface, party_members[ui_state.viewing_character])
    elif ui_state.shop_visible:
        hero = party_members[party_state.selected_hero_index]
        party_state.gold, shop_msg = draw_shop_dialog(game_surface, hero, party_state.gold)
        party_state.combat_message = _apply_dialog_message(party_state.combat_message, shop_msg)
    elif ui_state.loot_visible:
        party_state.selected_hero_index, loot_msg = draw_loot_dialog(
            game_surface,
            party_members,
            party_state.selected_hero_index,
            ui_state.loot_items,
            ui_state.loot_source_name,
            ui_state.loot_gold,
        )
        party_state.combat_message = _apply_dialog_message(party_state.combat_message, loot_msg)
    elif ui_state.training_hall_visible:
        party_state.gold, party_state.selected_hero_index, hall_msg = draw_training_hall_dialog(
            game_surface, party_members, party_state.selected_hero_index, party_state.gold
        )
        party_state.combat_message = _apply_dialog_message(party_state.combat_message, hall_msg)

    if ui_state.pending_quit:
        quit_box = pygame.Rect(VIRTUAL_WIDTH // 2 - 210, VIRTUAL_HEIGHT // 2 - 60, 420, 120)
        pygame.draw.rect(game_surface, (15, 20, 35), quit_box)
        pygame.draw.rect(game_surface, (220, 80, 80), quit_box, 3)

        title_lbl = font_title.render("QUIT GAME?", True, (255, 150, 150))
        sub_lbl1 = font_med.render(
            "Are you sure you want to exit the game?",
            True,
            (240, 230, 230),
        )
        sub_lbl2 = font_med.render("[Y] Yes, Quit  |  [N / ESC] Cancel", True, (180, 150, 150))

        game_surface.blit(title_lbl, title_lbl.get_rect(center=(quit_box.centerx, quit_box.y + 25)))
        game_surface.blit(sub_lbl1, sub_lbl1.get_rect(center=(quit_box.centerx, quit_box.y + 55)))
        game_surface.blit(sub_lbl2, sub_lbl2.get_rect(center=(quit_box.centerx, quit_box.y + 90)))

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
    if event.button != 1:
        return

    virtual_pos = window_to_virtual_pos(event.pos, display.window)
    clicked_idx = (
        check_party_portrait_click(virtual_pos, display.game_surface)
        if virtual_pos is not None
        else None
    )
    if virtual_pos is None or clicked_idx is None:
        return

    target_hero = party_members[clicked_idx]

    if ui_state.targeting_spell is not None:
        apply_heal_to_hero(ui_state.spellcaster, target_hero)
    elif ui_state.training_hall_visible:
        party_state.selected_hero_index = clicked_idx
        party_state.combat_message = f"Selected {target_hero['name']} for training."
    elif ui_state.shop_visible:
        party_state.selected_hero_index = clicked_idx
        party_state.combat_message = f"Shopping with {target_hero['name']}."
    elif ui_state.viewing_character is not None:
        ui_state.viewing_character = clicked_idx
        party_state.selected_hero_index = clicked_idx
    elif (
        not combat_state.in_combat
        and ui_state.viewing_spell_book is None
        and not ui_state.map_visible
        and not ui_state.resting_confirmation
        and not ui_state.shop_visible
    ):
        if target_hero["hp"] > 0:
            if party_state.selected_hero_index == clicked_idx:
                ui_state.viewing_character = clicked_idx
            else:
                party_state.selected_hero_index = clicked_idx
        else:
            party_state.combat_message = f"{target_hero['name']} is fainted and cannot be selected!"


def handle_keydown(event, current_actor):
    current_opponent = combat_state.current_opponent

    if event.key == pygame.K_F11:
        display.is_fullscreen = not display.is_fullscreen
        if display.is_fullscreen:
            display.window = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        else:
            display.window = pygame.display.set_mode((INIT_WIDTH, INIT_HEIGHT), pygame.RESIZABLE)
        return True

    if ui_state.pending_quit:
        if event.key == pygame.K_y:
            import sys
            pygame.quit()
            sys.exit(0)
        elif event.key in (pygame.K_n, pygame.K_ESCAPE):
            ui_state.pending_quit = False
            party_state.combat_message = "Quit cancelled."
        return True  # Don't process other keys while waiting for confirmation

    if ui_state.resting_confirmation:
        if event.key == pygame.K_y:
            perform_rest()
        elif event.key in (pygame.K_n, pygame.K_ESCAPE):
            ui_state.resting_confirmation = False
            party_state.combat_message = "Resting cancelled."
        return True

    if ui_state.targeting_spell is not None:
        if event.key == pygame.K_ESCAPE:
            ui_state.targeting_spell = None
            ui_state.spellcaster = None
            party_state.combat_message = "Spell targeting cancelled."
        elif event.key in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4):
            target_idx = event.key - pygame.K_1
            if target_idx < len(party_members):
                apply_heal_to_hero(ui_state.spellcaster, party_members[target_idx])
        return True

    if ui_state.map_visible:
        if event.key in (pygame.K_m, pygame.K_ESCAPE):
            ui_state.map_visible = False
        return True

    if ui_state.viewing_spell_book is not None:
        if event.key == pygame.K_ESCAPE:
            ui_state.viewing_spell_book = None
        elif event.key == pygame.K_1:
            select_spell_from_book(ui_state.viewing_spell_book, 0)
        elif event.key == pygame.K_2:
            select_spell_from_book(ui_state.viewing_spell_book, 1)
        return True

    if ui_state.viewing_character is not None:
        if event.key == pygame.K_ESCAPE:
            ui_state.viewing_character = None
        else:
            key_map = {pygame.K_1: 0, pygame.K_2: 1, pygame.K_3: 2, pygame.K_4: 3}
            if event.key in key_map:
                ui_state.viewing_character = key_map[event.key]
        if ui_state.viewing_character is not None:
            party_state.selected_hero_index = ui_state.viewing_character
        return True

    if ui_state.shop_visible:
        key_map = {pygame.K_1: 0, pygame.K_2: 1, pygame.K_3: 2, pygame.K_4: 3}
        if event.key in key_map:
            target_idx = key_map[event.key]
            if target_idx < len(party_members):
                party_state.selected_hero_index = target_idx
                party_state.combat_message = f"Shopping with {party_members[target_idx]['name']}."
        else:
            should_close, party_state.gold, shop_msg = handle_shop_key(event, party_state.gold)
            if should_close:
                ui_state.shop_visible = False
            party_state.combat_message = _apply_dialog_message(party_state.combat_message, shop_msg)
        return True

    if ui_state.training_hall_visible:
        should_close, party_state.gold, party_state.selected_hero_index, hall_msg = (
            handle_training_hall_key(
                event, party_members, party_state.selected_hero_index, party_state.gold
            )
        )
        if should_close:
            ui_state.training_hall_visible = False
        party_state.combat_message = _apply_dialog_message(party_state.combat_message, hall_msg)
        return True

    if ui_state.loot_visible:
        should_close, party_state.selected_hero_index, loot_msg = handle_loot_key(
            event, party_members, party_state.selected_hero_index, ui_state.loot_items
        )
        if should_close:
            ui_state.loot_visible = False
            ui_state.loot_items = []
            ui_state.loot_gold = 0
        party_state.combat_message = _apply_dialog_message(party_state.combat_message, loot_msg)
        return True

    if not combat_state.in_combat and ui_state.targeting_spell is None:
        key_mapping = {pygame.K_1: 0, pygame.K_2: 1, pygame.K_3: 2, pygame.K_4: 3}
        if event.key in key_mapping:
            target_idx = key_mapping[event.key]
            target_hero = party_members[target_idx]
            if target_hero["hp"] > 0:
                if party_state.selected_hero_index == target_idx:
                    ui_state.viewing_character = target_idx
                else:
                    party_state.selected_hero_index = target_idx
            else:
                party_state.combat_message = f"{target_hero['name']} is fainted and cannot be selected!"
        elif event.key == pygame.K_c:
            hero = party_members[party_state.selected_hero_index]
            if hero.get("spells"):
                ui_state.viewing_spell_book = hero
            else:
                party_state.combat_message = f"{hero['name']} has no spells!"
        elif event.key == pygame.K_r:
            allowed, reason = can_rest_here()
            if allowed:
                ui_state.resting_confirmation = True
            else:
                party_state.combat_message = reason
        elif event.key == pygame.K_m:
            ui_state.map_visible = True
        elif event.key == pygame.K_SPACE:
            if not open_nearby_chest():
                interact_with_door_ahead()

    if combat_state.in_combat and current_opponent and current_opponent["alive"]:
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
                        party_state.combat_message = (
                            f"{hero['name']} attacks for {dmg} damage! Next turn..."
                        )
                        combat.turn_index += 1
                elif event.key == pygame.K_c:
                    if hero.get("spells"):
                        ui_state.viewing_spell_book = hero
                    else:
                        party_state.combat_message = f"{hero['name']} has no spell book!"
                elif event.key == pygame.K_w:
                    party_state.combat_message = f"{hero['name']} waits defensively. Next turn..."
                    combat.turn_index += 1
    else:
        if not combat_state.in_combat:
            level_keys = {
                pygame.K_F1: 1,
                pygame.K_F2: 2,
                pygame.K_F3: 3,
                pygame.K_F4: 4,
                pygame.K_F5: 5,
                pygame.K_F6: 6,
                pygame.K_F7: 7,
            }
            if event.key in level_keys:
                load_level(level_keys[event.key])
            elif event.key == pygame.K_ESCAPE:
                ui_state.pending_quit = True
                party_state.combat_message = "Press [Y] to Quit or [N] to Cancel."
                return True  # Don't quit yet, let the confirmation handle it

    return True


def step_enemy_turn():
    """Advances combat turn queue and executes enemy actions when it is the opponent's turn."""
    current_opponent = combat_state.current_opponent
    if not (combat_state.in_combat and current_opponent and current_opponent["alive"]):
        return

    if combat.turn_index < len(combat.turn_queue):
        actor = combat.turn_queue[combat.turn_index]
        if "hp" in actor and actor["hp"] <= 0:
            combat.turn_index += 1
        elif actor == current_opponent:
            living_heroes = [h for h in party_members if h["hp"] > 0]
            if living_heroes:
                if combat.has_line_of_sight(
                    world.pos_x, world.pos_y, current_opponent["x"], current_opponent["y"]
                ):
                    target = random.choice(living_heroes)
                    dmg = combat.calculate_damage(current_opponent, target)
                    target["hp"] = max(0, target["hp"] - dmg)
                    combat_state.attack_flash_timer = 20
                    party_state.combat_message = (
                        f"{current_opponent['name']} attacks {target['name']} for {dmg} damage!"
                    )

                    if all(h["hp"] <= 0 for h in party_members):
                        party_state.combat_message = "Your party has fallen... Press ESC to quit."
                        current_opponent["alive"] = False
                        combat_state.in_combat = False
                else:
                    party_state.combat_message = (
                        f"{current_opponent['name']} cannot reach you through the wall!"
                    )
            combat.turn_index += 1
    else:
        combat.start_combat_round(current_opponent)


def can_explore():
    return (
        ui_state.viewing_character is None
        and ui_state.viewing_spell_book is None
        and ui_state.targeting_spell is None
        and not ui_state.resting_confirmation
        and not combat_state.in_combat
        and not ui_state.map_visible
        and not ui_state.shop_visible
        and not ui_state.training_hall_visible
        and not ui_state.loot_visible
        and not ui_state.pending_quit
    )


def _check_step_cell_action():
    """Triggers step_action once when entering a new cell that defines one."""
    cell = (int(world.pos_x), int(world.pos_y))
    if cell == world.last_step_cell:
        return
    world.last_step_cell = cell
    step_action = world.step_actions_by_cell.get(cell)
    if step_action:
        _execute_cell_action(step_action)


# ==========================================
# MAIN GAME LOOP
# ==========================================
def main():
    running = True
    while running:
        sel_idx = party_state.selected_hero_index
        if party_members[sel_idx]["hp"] <= 0:
            living_indices = [i for i, h in enumerate(party_members) if h["hp"] > 0]
            if living_indices:
                party_state.selected_hero_index = living_indices[0]

        for hero in party_members:
            if hero.get("heal_flash", 0) > 0:
                hero["heal_flash"] -= 1

        if (
            combat_state.in_combat
            and combat.turn_queue
            and combat.turn_index < len(combat.turn_queue)
        ):
            current_actor = combat.turn_queue[combat.turn_index]
        else:
            current_actor = party_members[party_state.selected_hero_index]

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
            world.pos_x, world.pos_y, world.dir_x, world.dir_y, world.plane_x, world.plane_y = (
                handle_player_movement(
                    world.pos_x,
                    world.pos_y,
                    world.dir_x,
                    world.dir_y,
                    world.plane_x,
                    world.plane_y,
                )
            )
            _check_step_cell_action()

        if can_explore():
            (
                enc_in_combat,
                enc_opp,
                world.dir_x,
                world.dir_y,
                world.plane_x,
                world.plane_y,
                enc_msg,
            ) = combat.check_enemy_encounters(
                world.pos_x,
                world.pos_y,
                world.dir_x,
                world.dir_y,
                world.plane_x,
                world.plane_y,
                world.opponents,
                combat_state.in_combat,
            )
            if enc_in_combat and enc_opp:
                combat_state.in_combat = True
                combat_state.current_opponent = enc_opp
                party_state.combat_message = enc_msg
                combat.start_combat_round(combat_state.current_opponent)

        rendered_surface = render_game()

        potion_msg = consume_last_potion_message()
        if potion_msg:
            party_state.combat_message = potion_msg
            if combat_state.in_combat and ui_state.viewing_character is not None:
                combat.turn_index += 1

        present_scaled_surface(display.window, rendered_surface)
        pygame.display.flip()
        clock.tick(60)

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
