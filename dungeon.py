from dataclasses import dataclass, field
import math
import random
import sys
import pygame
import time
import gc

import numpy as np
from engine.floor_and_sky import FloorCaster, make_sky
from engine.lighting import compute_lighting, apply_scene_tint

from assets.level_loader import load_level, RAW_LEVELS
from assets.items import initialize_item_assets, get_item
from assets.party_members import party_members, initialize_hero_avatars
from assets.spells import SPELLS
import engine.combat as combat
import engine.renderer as renderer
from engine.performance_state import PerfWindowState
from ui.hud.tools import consume_last_potion_message

from ui.common import (
    VIRTUAL_HEIGHT,
    VIRTUAL_WIDTH,
    initialize_fonts,
    check_party_portrait_click,
)
from ui.shop import handle_shop_key, export_shop_stocks, load_shop_stocks
from ui.loot import handle_loot_key
from ui.training_hall import handle_training_hall_key
from engine.movement import handle_player_movement
from engine.renderer import RENDER_HEIGHT, RENDER_WIDTH, apply_dialog_message
from ui.common import get_virtual_mouse_pos_from_raw
from engine.exploration_state import ExplorationState
from engine.level_state import LevelStateTracker
from engine.save_game import DEFAULT_SLOT, has_save, load_game, save_game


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
    _quit_yes_rect: pygame.Rect = field(default_factory=lambda: pygame.Rect(0, 0, 145, 36))
    _quit_no_rect: pygame.Rect = field(default_factory=lambda: pygame.Rect(0, 0, 145, 36))
    _rest_yes_rect: pygame.Rect = field(default_factory=lambda: pygame.Rect(0, 0, 145, 36))
    _rest_no_rect: pygame.Rect = field(default_factory=lambda: pygame.Rect(0, 0, 145, 36))


@dataclass
class ClockState:
    minutes_since_midnight: int = 6 * 60  # 08:00 AM
    accumulator_s: float = 0.0

    def advance(self, dt_s: float) -> int:
        """Advances 1 in-game minute per 1.0 real second. Returns hours crossed."""
        if dt_s <= 0:
            return 0
        self.accumulator_s += dt_s
        ticks = int(self.accumulator_s)
        if ticks <= 0:
            return 0
        self.accumulator_s -= ticks

        prev_hour = self.minutes_since_midnight // 60
        total_minutes = self.minutes_since_midnight + ticks
        hours_crossed = total_minutes // 60 - prev_hour
        self.minutes_since_midnight = total_minutes % (24 * 60)
        return max(0, hours_crossed)

    def format_12h(self) -> str:
        hour_24, minute = divmod(self.minutes_since_midnight, 60)
        period = "AM" if hour_24 < 12 else "PM"
        hour_12 = hour_24 % 12
        if hour_12 == 0:
            hour_12 = 12
        return f"{hour_12}:{minute:02d} {period}"


# ==========================================
# DISPLAY, ASSETS & INITIAL GAME STATE
# ==========================================
pygame.init()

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

world = WorldState()
combat_state = CombatState()
party_state = PartyProgressState()
ui_state = UIState()
perf_state = PerfWindowState()
clock_state = ClockState()
exploration_state = ExplorationState()

level_state = LevelStateTracker()
load_level(world, combat_state, party_state, world.level_id, level_state=level_state)
exploration_state.mark_position(world.level_id, world.pos_x, world.pos_y, world.world_map)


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
            load_level(
                world,
                combat_state,
                party_state,
                target_id,
                spawn=spawn,
                level_state=level_state,
            )
            exploration_state.mark_position(
                world.level_id,
                world.pos_x,
                world.pos_y,
                world.world_map,
                world.dir_x,
                world.dir_y,
            )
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
    opponent["hp"] = 0
    level_state.record_opponent(world.level_id, opponent)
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
    """Consumes party food and restores HP/MP for non-poisoned party members."""
    food_cost = len(party_members)
    if party_state.food_portions >= food_cost:
        party_state.food_portions -= food_cost
        skipped_poison = []
        for hero in party_members:
            if "max_mp" in hero:
                hero["mp"] = hero["max_mp"]
            else:
                hero["mp"] = hero.get("mp", 50)

            if hero.get("poisoned"):
                skipped_poison.append(hero["name"])
            else:
                hero["hp"] = hero["max_hp"]

        ui_state.resting_confirmation = False
        msg = f"The party rests, consuming {food_cost} food portions."
        if skipped_poison:
            msg += f" Poison prevents HP recovery for {', '.join(skipped_poison)}."
        else:
            msg += " HP & Mana restored!"
        party_state.combat_message = msg
        return True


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
            level_state.record_chest(world.level_id, chest)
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


def apply_hourly_poison_damage(hours: int):
    poisoned_names = []
    fainted_names = []

    for hero in party_members:
        if hero.get("poisoned") and hero["hp"] > 0:
            hero["hp"] = max(0, hero["hp"] - hours)
            poisoned_names.append(hero["name"])
            if hero["hp"] == 0:
                fainted_names.append(hero["name"])

    if poisoned_names:
        msg = f"Poison deals {hours} damage to {', '.join(poisoned_names)}."
        if fainted_names:
            msg += f" {', '.join(fainted_names)} fainted!"
        party_state.combat_message = msg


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


def present_scaled_surface(target_window, source_surface):
    """Scales source_surface while preserving aspect ratio and centers it on target_window."""
    target_window.fill((0, 0, 0))
    win_w, win_h = target_window.get_size()
    viewport = get_viewport_rect(win_w, win_h)
    scaled_output = pygame.transform.smoothscale(source_surface, (viewport.width, viewport.height))
    target_window.blit(scaled_output, viewport.topleft)


def _save_and_quit() -> bool:
    """Saves slot 1 and returns True to exit, or records an error and stays open."""
    try:
        path = save_game(
            world=world,
            party_members=party_members,
            party_state=party_state,
            clock_state=clock_state,
            exploration_state=exploration_state,
            level_state=level_state,
            shops_data=export_shop_stocks(),
            slot=DEFAULT_SLOT,
        )
        ui_state.quit_error = None
        party_state.combat_message = f"Saved to {path.name}."
        return True
    except Exception as exc:
        ui_state.quit_error = f"Save failed: {exc}"
        party_state.combat_message = ui_state.quit_error
        return False


def _load_level_for_save(level_id, spawn=None, level_state=None):
    load_level(
        world,
        combat_state,
        party_state,
        level_id,
        spawn=spawn,
        level_state=level_state,
    )


def _load_saved_game_on_startup():
    try:
        load_game(
            world=world,
            party_members=party_members,
            party_state=party_state,
            clock_state=clock_state,
            exploration_state=exploration_state,
            level_state=level_state,
            load_shops_fn=load_shop_stocks,
            load_level_fn=_load_level_for_save,
            initialize_avatars_fn=initialize_hero_avatars,
            slot=DEFAULT_SLOT,
        )
        exploration_state.mark_position(
            world.level_id,
            world.pos_x,
            world.pos_y,
            world.world_map,
            world.dir_x,
            world.dir_y,
        )
        ui_state.startup_save_prompt = False
        ui_state.startup_error = None
    except Exception as exc:
        ui_state.startup_error = f"Load failed: {exc}"


def _start_new_game_on_startup():
    ui_state.startup_save_prompt = False
    ui_state.startup_error = None


# ==========================================
# INPUT & TURN PROGRESSION
# ==========================================
def handle_mouse_click(event):
    if getattr(ui_state, "startup_save_prompt", False):
        mouse_pos = get_virtual_mouse_pos_from_raw(event.pos, display.window.get_size())
        load_rect = getattr(ui_state, "_startup_load_rect", None)
        new_rect = getattr(ui_state, "_startup_new_rect", None)

        if load_rect and load_rect.collidepoint(mouse_pos):
            _load_saved_game_on_startup()
        elif new_rect and new_rect.collidepoint(mouse_pos):
            _start_new_game_on_startup()
        return

    if ui_state.pending_quit:
        mouse_pos = get_virtual_mouse_pos_from_raw(event.pos, display.window.get_size())

        save_rect = getattr(ui_state, "_quit_save_rect", None)
        no_save_rect = getattr(ui_state, "_quit_no_save_rect", None)
        cancel_rect = getattr(ui_state, "_quit_cancel_rect", None)

        if save_rect and save_rect.collidepoint(mouse_pos):
            if _save_and_quit():
                pygame.event.post(pygame.event.Event(pygame.QUIT))
        elif no_save_rect and no_save_rect.collidepoint(mouse_pos):
            ui_state.pending_quit = False
            ui_state.quit_error = None
            pygame.event.post(pygame.event.Event(pygame.QUIT))
        elif cancel_rect and cancel_rect.collidepoint(mouse_pos):
            ui_state.pending_quit = False
            ui_state.quit_error = None
            party_state.combat_message = "Quit cancelled."
        return

    if ui_state.resting_confirmation:
        mouse_pos = get_virtual_mouse_pos_from_raw(event.pos, display.window.get_size())

        if ui_state._rest_yes_rect.collidepoint(mouse_pos):
            perform_rest()

        elif ui_state._rest_no_rect.collidepoint(mouse_pos):
            ui_state.resting_confirmation = False
            party_state.combat_message = "Resting cancelled."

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

    if getattr(ui_state, "startup_save_prompt", False):
        if event.key == pygame.K_l:
            _load_saved_game_on_startup()
        elif event.key == pygame.K_n:
            _start_new_game_on_startup()
        return True

    if ui_state.pending_quit:
        if event.key == pygame.K_s:
            return not _save_and_quit()
        if event.key == pygame.K_q:
            ui_state.quit_error = None
            return False
        if event.key == pygame.K_ESCAPE:
            ui_state.pending_quit = False
            ui_state.quit_error = None
            party_state.combat_message = "Quit cancelled."
        return True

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
            party_state.combat_message = apply_dialog_message(party_state.combat_message, shop_msg)
        return True

    if ui_state.training_hall_visible:
        should_close, party_state.gold, party_state.selected_hero_index, hall_msg = (
            handle_training_hall_key(
                event, party_members, party_state.selected_hero_index, party_state.gold
            )
        )
        if should_close:
            ui_state.training_hall_visible = False
        party_state.combat_message = apply_dialog_message(party_state.combat_message, hall_msg)
        return True

    if ui_state.loot_visible:
        should_close, party_state.selected_hero_index, loot_msg = handle_loot_key(
            event, party_members, party_state.selected_hero_index, ui_state.loot_items
        )
        if should_close:
            ui_state.loot_visible = False
            ui_state.loot_items = []
            ui_state.loot_gold = 0
        party_state.combat_message = apply_dialog_message(party_state.combat_message, loot_msg)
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
                load_level(world, combat_state, party_state, level_keys[event.key], level_state=level_state)
            elif event.key == pygame.K_ESCAPE:
                ui_state.pending_quit = True
                ui_state.quit_error = None
                party_state.combat_message = "[S] Save & Quit  |  [Q] Quit  |  [ESC] Cancel"
                return True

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
                if combat.has_line_of_sight(world.pos_x, world.pos_y, current_opponent["x"], current_opponent["y"]):
                    target = random.choice(living_heroes)

                    dmg = combat.calculate_damage(current_opponent, target)
                    target["hp"] = max(0, target["hp"] - dmg)
                    combat_state.attack_flash_timer = 20
                    party_state.combat_message = f"{current_opponent['name']} attacks {target['name']} for {dmg} damage!"

                    poison_msg = combat.apply_poison_effect(current_opponent, target)
                    if poison_msg:
                        party_state.combat_message += f" {target['name']} is poisoned!"

                    if all(h["hp"] <= 0 for h in party_members):
                        party_state.combat_message = "Your party has fallen... Press ESC to quit."
                        current_opponent["alive"] = False
                        combat_state.in_combat = False
                else:
                    party_state.combat_message = f"{current_opponent['name']} cannot reach you through the wall!"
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
        and not getattr(ui_state, "startup_save_prompt", False)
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


def _is_outdoor_level(world_state: WorldState) -> bool:
    data = world_state.level_data or {}
    # Default True until you tag indoor/dungeon levels with "outdoor": False
    return bool(data.get("outdoor", data.get("is_outdoor", True)))


# ==========================================
# MAIN GAME LOOP
# ==========================================
def main():
    global sky_surface

    ui_state.startup_save_prompt = has_save(DEFAULT_SLOT)
    ui_state.startup_error = None

    running = True
    log_interval_s = 0.5
    spike_threshold_ms = 33.3
    last_log = time.monotonic()
    frames = 0
    sum_render_ms = 0.0
    sum_present_ms = 0.0
    sum_flip_ms = 0.0

    last_sky_key: tuple[int, tuple[int, int, int], tuple[int, int, int]] | None = None
    tint_scratch: pygame.Surface | None = None

    last_frame_time = time.monotonic()
    while running:
        now_frame = time.monotonic()
        dt_s = now_frame - last_frame_time
        last_frame_time = now_frame
        hours_crossed = clock_state.advance(dt_s)
        if hours_crossed > 0:
            apply_hourly_poison_damage(hours_crossed)

        sel_idx = party_state.selected_hero_index
        if party_members[sel_idx]["hp"] <= 0:
            living_indices = [i for i, h in enumerate(party_members) if h["hp"] > 0]
            if living_indices:
                party_state.selected_hero_index = living_indices[0]

        for hero in party_members:
            if hero.get("heal_flash", 0) > 0:
                hero["heal_flash"] -= 1

        if combat_state.in_combat and combat.turn_queue and combat.turn_index < len(combat.turn_queue):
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
                    world.pos_x, world.pos_y, world.dir_x, world.dir_y, world.plane_x, world.plane_y,
                )
            )
            _check_step_cell_action()

        exploration_state.mark_position(
            world.level_id, world.pos_x, world.pos_y, world.world_map, world.dir_x, world.dir_y,
        )

        if can_explore():
            enc_in_combat, enc_opp, world.dir_x, world.dir_y, world.plane_x, world.plane_y, enc_msg = combat.check_enemy_encounters(
                world.pos_x, world.pos_y, world.dir_x, world.dir_y, world.plane_x, world.plane_y, world.opponents,
                combat_state.in_combat,
            )
            if enc_in_combat and enc_opp:
                combat_state.in_combat = True
                combat_state.current_opponent = enc_opp
                party_state.combat_message = enc_msg
                combat.start_combat_round(combat_state.current_opponent)

        is_outdoor = _is_outdoor_level(world)
        current_lighting = compute_lighting(clock_state.minutes_since_midnight)
        if is_outdoor:
            minute_bucket = clock_state.minutes_since_midnight // 5
            sky_key = (minute_bucket, current_lighting["sky_top"], current_lighting["sky_bot"])
            if sky_key != last_sky_key:
                sky_surface = make_sky(
                    RENDER_WIDTH,
                    RENDER_HEIGHT // 2 + 1,
                    top=current_lighting["sky_top"],
                    bottom=current_lighting["sky_bot"],
                )
                last_sky_key = sky_key
        world.lighting = current_lighting if is_outdoor else None

        gc_pause_ms = 0.0
        gc_was_enabled = gc.isenabled()
        if gc_was_enabled:
            gc.disable()

        t_render0 = time.perf_counter()
        rendered_surface = renderer.render_game(
            display, world,
            combat_state, ui_state, party_state, perf_state, clock_state, exploration_state,
            floor_caster, sky_surface,
            font_med, font_large, font_title
        )
        render_ms = (time.perf_counter() - t_render0) * 1000.0

        # Fallback tint on 3D view only if renderer.py hasn't consumed world.lighting yet
        if is_outdoor and not getattr(renderer, "APPLIES_WORLD_LIGHTING", False):
            if display.screen is not rendered_surface:
                tint_scratch = apply_scene_tint(
                    display.screen, current_lighting["tint"], tint_scratch
                )

        potion_msg = consume_last_potion_message()
        if potion_msg:
            party_state.combat_message = potion_msg
            if combat_state.in_combat and ui_state.viewing_character is not None:
                combat.turn_index += 1

        t_present0 = time.perf_counter()
        present_scaled_surface(display.window, rendered_surface)
        present_ms = (time.perf_counter() - t_present0) * 1000.0

        t_flip0 = time.perf_counter()
        pygame.display.flip()
        flip_ms = (time.perf_counter() - t_flip0) * 1000.0

        if gc_was_enabled:
            gc.enable()
            if gc.isenabled() and any(gc.get_count()[i] >= gc.get_threshold()[i] for i in range(3)):
                t_gc0 = time.perf_counter()
                gc.collect(0)
                gc_pause_ms = (time.perf_counter() - t_gc0) * 1000.0

        frames += 1
        sum_render_ms += render_ms
        sum_present_ms += present_ms
        sum_flip_ms += flip_ms

        frame_total_ms = render_ms + present_ms + flip_ms + gc_pause_ms
        now = time.monotonic()
        if frame_total_ms > spike_threshold_ms:
            layers_val = getattr(perf_state, "last_layers", getattr(perf_state, "layers", "?"))
            max_h_val = getattr(perf_state, "last_max_h", getattr(perf_state, "max_h", "?"))
            print(
                f"[frame SPIKE] total={frame_total_ms:.1f}ms "
                f"(render={render_ms:.1f}, present={present_ms:.1f}, flip={flip_ms:.1f}, gc={gc_pause_ms:.1f}) "
                f"pos=({world.pos_x:.2f},{world.pos_y:.2f}) layers={layers_val} max_h={max_h_val}"
            )
        if (now - last_log) >= log_interval_s:
            n = max(1, frames)
            print(
                f"[frame AVG] render={sum_render_ms / n:.1f}ms "
                f"present={sum_present_ms / n:.1f}ms flip={sum_flip_ms / n:.1f}ms"
            )
            last_log = now
            frames = 0
            sum_render_ms = 0.0
            sum_present_ms = 0.0
            sum_flip_ms = 0.0
        clock.tick(60)

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
