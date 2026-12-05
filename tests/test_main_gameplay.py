import math
import os
import random
import sys
from types import ModuleType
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
    orig_party = [dict(h) for h in game_mod.party_members]
    orig_gold = game_mod.gold
    orig_food = game_mod.food_portions
    orig_pos = (game_mod.posX, game_mod.posY, game_mod.dirX, game_mod.dirY, game_mod.planeX, game_mod.planeY)
    orig_in_combat = game_mod.in_combat
    orig_opp = game_mod.current_opponent
    orig_opponents = [dict(o) for o in game_mod.opponents]
    orig_chests = [dict(c, items=list(c.get("items", []))) for c in game_mod.chests]
    orig_loot = (
        game_mod.loot_visible,
        list(game_mod.loot_items),
        game_mod.loot_source_name,
        game_mod.loot_gold,
    )
    orig_book = game_mod.viewing_spell_book
    orig_target = game_mod.targeting_spell
    orig_caster = game_mod.spellcaster
    orig_msg = game_mod.combat_message
    orig_map = [list(row) for row in game_mod.WORLD_MAP]
    orig_doors = dict(game_mod.level_data.get("doors", {}))
    orig_turn_idx = getattr(game_mod.combat, "turn_index", 0)

    yield

    game_mod.party_members[:] = orig_party
    game_mod.gold = orig_gold
    game_mod.food_portions = orig_food
    game_mod.posX, game_mod.posY, game_mod.dirX, game_mod.dirY, game_mod.planeX, game_mod.planeY = orig_pos
    game_mod.in_combat = orig_in_combat
    game_mod.current_opponent = orig_opp
    game_mod.opponents[:] = orig_opponents
    game_mod.chests[:] = orig_chests
    game_mod.loot_visible, game_mod.loot_items, game_mod.loot_source_name, game_mod.loot_gold = orig_loot
    game_mod.viewing_spell_book = orig_book
    game_mod.targeting_spell = orig_target
    game_mod.spellcaster = orig_caster
    game_mod.combat_message = orig_msg
    game_mod.WORLD_MAP[:] = orig_map
    game_mod.level_data["doors"] = orig_doors
    if hasattr(game_mod.combat, "turn_index"):
        game_mod.combat.turn_index = orig_turn_idx


def _apply_rest(game_mod):
    """Mirror the resting food & restore rule from the main loop."""
    food_cost = len(game_mod.party_members)
    if game_mod.food_portions >= food_cost:
        game_mod.food_portions -= food_cost
        for hero in game_mod.party_members:
            hero["hp"] = hero["max_hp"]
            if "max_mp" in hero:
                hero["mp"] = hero["max_mp"]
            else:
                hero["mp"] = hero.get("mp", 50)
        game_mod.resting_confirmation = False
        game_mod.combat_message = (
            f"The party rests, consuming {food_cost} food portions. HP & Mana restored!"
        )
        return True
    game_mod.resting_confirmation = False
    game_mod.combat_message = (
        f"Not enough food to rest! Need {food_cost} portions (have {game_mod.food_portions})."
    )
    return False


def test_rest_consumes_food_and_restores_hp_mp(game_mod, reset_gameplay_state):
    party = game_mod.party_members
    assert len(party) > 0

    for hero in party:
        hero["hp"] = 1
        hero["mp"] = 0

    game_mod.food_portions = len(party) + 3
    rested = _apply_rest(game_mod)

    assert rested is True
    assert game_mod.food_portions == 3
    for hero in party:
        assert hero["hp"] == hero["max_hp"]
        if "max_mp" in hero:
            assert hero["mp"] == hero["max_mp"]


def test_rest_blocked_when_food_insufficient(game_mod, reset_gameplay_state):
    party = game_mod.party_members
    first_hero = party[0]
    first_hero["hp"] = 5
    start_hp = first_hero["hp"]
    game_mod.food_portions = max(0, len(party) - 1)

    rested = _apply_rest(game_mod)

    assert rested is False
    assert game_mod.food_portions == max(0, len(party) - 1)
    assert first_hero["hp"] == start_hp


def test_fainted_hero_cannot_cast_spell(game_mod, reset_gameplay_state):
    hero = dict(game_mod.party_members[0])
    hero["hp"] = 0
    hero["mp"] = 100
    hero["spells"] = ["Magic Arrow"]
    game_mod.viewing_spell_book = hero

    game_mod.select_spell_from_book(hero, 0)

    assert hero["mp"] == 100
    assert game_mod.viewing_spell_book is None
    assert "fainted" in game_mod.combat_message.lower()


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

    game_mod.in_combat = True
    game_mod.current_opponent = enemy
    game_mod.viewing_spell_book = caster
    monkeypatch.setattr(game_mod.combat, "award_party_exp", lambda exp: f" +{exp} EXP")
    monkeypatch.setattr(random, "random", lambda: 0.0)
    monkeypatch.setattr(random, "choice", lambda seq: seq[0])

    game_mod.select_spell_from_book(caster, 0)

    assert caster["mp"] == max(spell_cost + 10, 0) - spell_cost
    assert enemy["hp"] == 0
    assert enemy["alive"] is False
    assert game_mod.in_combat is False
    assert game_mod.current_opponent is None
    assert game_mod.loot_visible is True
    assert len(game_mod.loot_items) == 1
    assert game_mod.loot_items[0]["id"] == sample_item_id


def test_heal_spell_enters_targeting_mode(game_mod, reset_gameplay_state):
    heal_cost = game_mod.SPELLS["Heal"]["cost"]
    caster = dict(game_mod.party_members[0])
    caster["hp"] = max(1, caster["hp"])
    caster["mp"] = max(heal_cost + 5, caster.get("mp", 0))
    caster["spells"] = ["Heal"]
    game_mod.viewing_spell_book = caster

    game_mod.select_spell_from_book(caster, 0)

    assert game_mod.targeting_spell == "Heal"
    assert game_mod.spellcaster is caster
    assert game_mod.viewing_spell_book is None


def test_chest_within_reach_can_be_opened_and_awards_gold(game_mod, reset_gameplay_state):
    sample_item = game_mod.get_item(next(iter(game_mod.ITEMS.keys())))
    game_mod.posX, game_mod.posY = 2.0, 2.0
    chest = {
        "x": 3.0,
        "y": 2.0,
        "gold": 75,
        "items": [sample_item],
        "open": False,
    }
    game_mod.chests[:] = [chest]
    start_gold = game_mod.gold

    chest_hit = None
    for c in game_mod.chests:
        if not c["open"] and math.hypot(c["x"] - game_mod.posX, c["y"] - game_mod.posY) <= 1.5:
            chest_hit = c
            break

    assert chest_hit is not None
    chest_hit["open"] = True
    game_mod.gold += chest_hit["gold"]
    game_mod.loot_gold = chest_hit["gold"]
    game_mod.loot_items = list(chest_hit["items"])
    game_mod.loot_source_name = "Treasure Chest"
    game_mod.loot_visible = True

    assert chest["open"] is True
    assert game_mod.gold == start_gold + 75
    assert game_mod.loot_visible is True
    assert game_mod.loot_gold == 75


def test_door_cell_detected_ahead_of_player(game_mod, reset_gameplay_state):
    # Ensure a clear 4x4 grid with an interactive door (cell value 4) directly ahead
    game_mod.WORLD_MAP[:] = [
        [1, 1, 1, 1],
        [1, 0, 4, 1],
        [1, 0, 0, 1],
        [1, 1, 1, 1],
    ]
    game_mod.posX, game_mod.posY = 1.5, 1.5
    game_mod.dirX, game_mod.dirY = 1.0, 0.0
    game_mod.level_data["doors"] = {(2, 1): "blacksmith"}

    target_cell = None
    for dist in [0.5, 1.0, 1.5, 2.0]:
        cx = int(game_mod.posX + game_mod.dirX * dist)
        cy = int(game_mod.posY + game_mod.dirY * dist)
        if 0 <= cx < len(game_mod.WORLD_MAP[0]) and 0 <= cy < len(game_mod.WORLD_MAP):
            if game_mod.WORLD_MAP[cy][cx] in (4, 7, 8):
                target_cell = (cx, cy)
                break

    assert target_cell == (2, 1)
    assert game_mod.level_data["doors"].get(target_cell) == "blacksmith"
