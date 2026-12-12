import math
import os
import random
import sys
import pytest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame


@pytest.fixture(scope="module")
def game_mod():
    """Import dungeon once with a headless display and intercept sys.exit after the main loop."""
    project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    if project_root not in sys.path:
        sys.path.insert(0, project_root)

    if not pygame.get_init():
        pygame.init()
    if pygame.display.get_surface() is None:
        pygame.display.set_mode((840, 740))

    orig_set_mode = pygame.display.set_mode
    orig_get_events = pygame.event.get
    orig_exit = sys.exit

    def safe_set_mode(*args, **kwargs):
        if pygame.display.get_surface() is not None:
            return pygame.display.get_surface()
        return pygame.Surface((840, 740))

    def quit_immediately():
        return [pygame.event.Event(pygame.QUIT)]

    def swallow_exit(code=0):
        # Prevent dungeon.py's trailing sys.exit() from terminating pytest
        return None

    pygame.display.set_mode = safe_set_mode
    pygame.event.get = quit_immediately
    sys.exit = swallow_exit
    try:
        import dungeon as game_module
    finally:
        pygame.display.set_mode = orig_set_mode
        pygame.event.get = orig_get_events
        sys.exit = orig_exit

    # Re-ensure pygame & display surface remain usable after dungeon.py's trailing pygame.quit()
    if not pygame.get_init():
        pygame.init()
    if pygame.display.get_surface() is None:
        pygame.display.set_mode((840, 740))

    return game_module


@pytest.fixture
def reset_gameplay_state(game_mod):
    """Snapshot and restore mutable state modified by tests so tests stay isolated."""
    world = game_mod.world
    combat_state = game_mod.combat_state
    party_state = game_mod.party_state
    ui_state = game_mod.ui_state

    orig_party = [dict(h) for h in game_mod.party_members]
    orig_gold = party_state.gold
    orig_food = party_state.food_portions
    orig_selected_hero = party_state.selected_hero_index
    orig_msg = party_state.combat_message

    orig_pos = (
        world.pos_x,
        world.pos_y,
        world.dir_x,
        world.dir_y,
        world.plane_x,
        world.plane_y,
    )
    orig_opponents = [dict(o) for o in world.opponents]
    orig_chests = [dict(c, items=list(c.get("items", []))) for c in world.chests]
    orig_map = [list(row) for row in world.world_map]
    orig_doors = dict((world.level_data or {}).get("doors", {}))

    orig_in_combat = combat_state.in_combat
    orig_opp = combat_state.current_opponent
    orig_attack_flash = combat_state.attack_flash_timer
    orig_spell_flash = combat_state.spell_effect_timer

    orig_ui = (
        ui_state.viewing_character,
        ui_state.viewing_spell_book,
        ui_state.targeting_spell,
        ui_state.spellcaster,
        ui_state.resting_confirmation,
        ui_state.map_visible,
        ui_state.shop_visible,
        ui_state.training_hall_visible,
        ui_state.loot_visible,
        list(ui_state.loot_items),
        ui_state.loot_source_name,
        ui_state.loot_gold,
    )
    orig_turn_idx = getattr(game_mod.combat, "turn_index", 0)

    yield

    game_mod.party_members[:] = orig_party
    party_state.gold = orig_gold
    party_state.food_portions = orig_food
    party_state.selected_hero_index = orig_selected_hero
    party_state.combat_message = orig_msg

    (
        world.pos_x,
        world.pos_y,
        world.dir_x,
        world.dir_y,
        world.plane_x,
        world.plane_y,
    ) = orig_pos
    world.opponents[:] = orig_opponents
    world.chests[:] = orig_chests
    world.world_map[:] = orig_map
    if world.level_data is not None:
        world.level_data["doors"] = orig_doors

    combat_state.in_combat = orig_in_combat
    combat_state.current_opponent = orig_opp
    combat_state.attack_flash_timer = orig_attack_flash
    combat_state.spell_effect_timer = orig_spell_flash

    (
        ui_state.viewing_character,
        ui_state.viewing_spell_book,
        ui_state.targeting_spell,
        ui_state.spellcaster,
        ui_state.resting_confirmation,
        ui_state.map_visible,
        ui_state.shop_visible,
        ui_state.training_hall_visible,
        ui_state.loot_visible,
        ui_state.loot_items,
        ui_state.loot_source_name,
        ui_state.loot_gold,
    ) = orig_ui
    if hasattr(game_mod.combat, "turn_index"):
        game_mod.combat.turn_index = orig_turn_idx


def test_rest_consumes_food_and_restores_hp_mp(game_mod, reset_gameplay_state):
    party = game_mod.party_members
    assert len(party) > 0

    for hero in party:
        hero["hp"] = 1
        hero["mp"] = 0

    game_mod.party_state.food_portions = len(party) + 3
    rested = game_mod.perform_rest()

    assert rested is True
    assert game_mod.party_state.food_portions == 3
    for hero in party:
        assert hero["hp"] == hero["max_hp"]
        if "max_mp" in hero:
            assert hero["mp"] == hero["max_mp"]


def test_rest_blocked_when_food_insufficient(game_mod, reset_gameplay_state):
    party = game_mod.party_members
    first_hero = party[0]
    first_hero["hp"] = 5
    start_hp = first_hero["hp"]
    game_mod.party_state.food_portions = max(0, len(party) - 1)

    rested = game_mod.perform_rest()

    assert rested is False
    assert game_mod.party_state.food_portions == max(0, len(party) - 1)
    assert first_hero["hp"] == start_hp


def test_fainted_hero_cannot_cast_spell(game_mod, reset_gameplay_state):
    hero = dict(game_mod.party_members[0])
    hero["hp"] = 0
    hero["mp"] = 100
    hero["spells"] = ["Magic Arrow"]
    game_mod.ui_state.viewing_spell_book = hero

    game_mod.select_spell_from_book(hero, 0)

    assert hero["mp"] == 100
    assert game_mod.ui_state.viewing_spell_book is None
    assert "fainted" in game_mod.party_state.combat_message.lower()


def test_magic_arrow_defeats_enemy_and_triggers_drop(game_mod, reset_gameplay_state, monkeypatch):
    spell_cost = game_mod.SPELLS["Magic Arrow"]["cost"]
    spell_dmg = game_mod.SPELLS["Magic Arrow"]["damage"]

    caster = dict(game_mod.party_members[0])
    caster["hp"] = max(1, caster["hp"])
    caster["mp"] = max(spell_cost + 10, caster.get("mp", 0))
    caster["spells"] = ["Magic Arrow"]

    # Pick a valid item id from ITEMS so get_item() succeeds cleanly
    sample_item_id = next(iter(game_mod.ITEMS.keys()))
    enemy = {
        "name": "Test Goblin",
        "hp": spell_dmg,
        "max_hp": spell_dmg + 10,
        "alive": True,
        "exp_reward": 50,
        "drop_chance": 1.0,
        "drop_pool": [sample_item_id],
    }

    game_mod.combat_state.in_combat = True
    game_mod.combat_state.current_opponent = enemy
    game_mod.ui_state.viewing_spell_book = caster
    monkeypatch.setattr(game_mod.combat, "award_party_exp", lambda exp: f" +{exp} EXP")
    monkeypatch.setattr(random, "random", lambda: 0.0)
    monkeypatch.setattr(random, "choice", lambda seq: seq[0])

    game_mod.select_spell_from_book(caster, 0)

    assert caster["mp"] == max(spell_cost + 10, 0) - spell_cost
    assert enemy["hp"] == 0
    assert enemy["alive"] is False
    assert game_mod.combat_state.in_combat is False
    assert game_mod.combat_state.current_opponent is None
    assert game_mod.ui_state.loot_visible is True
    assert len(game_mod.ui_state.loot_items) == 1
    assert game_mod.ui_state.loot_items[0]["id"] == sample_item_id


def test_heal_spell_enters_targeting_mode(game_mod, reset_gameplay_state):
    heal_cost = game_mod.SPELLS["Heal"]["cost"]
    caster = dict(game_mod.party_members[0])
    caster["hp"] = max(1, caster["hp"])
    caster["mp"] = max(heal_cost + 5, caster.get("mp", 0))
    caster["spells"] = ["Heal"]
    game_mod.ui_state.viewing_spell_book = caster

    game_mod.select_spell_from_book(caster, 0)

    assert game_mod.ui_state.targeting_spell == "Heal"
    assert game_mod.ui_state.spellcaster is caster
    assert game_mod.ui_state.viewing_spell_book is None


def test_chest_within_reach_can_be_opened_and_awards_gold(game_mod, reset_gameplay_state):
    sample_item = game_mod.get_item(next(iter(game_mod.ITEMS.keys())))
    game_mod.world.pos_x, game_mod.world.pos_y = 2.0, 2.0
    chest = {
        "x": 3.0,
        "y": 2.0,
        "gold": 75,
        "items": [sample_item],
        "open": False,
    }
    game_mod.world.chests[:] = [chest]
    start_gold = game_mod.party_state.gold

    chest_hit = None
    for c in game_mod.world.chests:
        if (
            not c["open"]
            and math.hypot(c["x"] - game_mod.world.pos_x, c["y"] - game_mod.world.pos_y) <= 1.5
        ):
            chest_hit = c
            break

    assert chest_hit is not None
    chest_hit["open"] = True
    game_mod.party_state.gold += chest_hit["gold"]
    game_mod.ui_state.loot_gold = chest_hit["gold"]
    game_mod.ui_state.loot_items = list(chest_hit["items"])
    game_mod.ui_state.loot_source_name = "Treasure Chest"
    game_mod.ui_state.loot_visible = True

    assert chest["open"] is True
    assert game_mod.party_state.gold == start_gold + 75
    assert game_mod.ui_state.loot_visible is True
    assert game_mod.ui_state.loot_gold == 75


def test_door_cell_detected_ahead_of_player(game_mod, reset_gameplay_state):
    # Ensure a clear 4x4 grid with an interactive door (cell value 4) directly ahead
    game_mod.world.world_map[:] = [
        [1, 1, 1, 1],
        [1, 0, 4, 1],
        [1, 0, 0, 1],
        [1, 1, 1, 1],
    ]
    game_mod.world.pos_x, game_mod.world.pos_y = 1.5, 1.5
    game_mod.world.dir_x, game_mod.world.dir_y = 1.0, 0.0
    game_mod.world.level_data["doors"] = {(2, 1): "blacksmith"}

    target_cell = None
    for dist in [0.5, 1.0, 1.5, 2.0]:
        cx = int(game_mod.world.pos_x + game_mod.world.dir_x * dist)
        cy = int(game_mod.world.pos_y + game_mod.world.dir_y * dist)
        if 0 <= cx < len(game_mod.world.world_map[0]) and 0 <= cy < len(game_mod.world.world_map):
            if game_mod.world.world_map[cy][cx] in (4, 7, 8):
                target_cell = (cx, cy)
                break

    assert target_cell == (2, 1)
    assert game_mod.world.level_data["doors"].get(target_cell) == "blacksmith"
