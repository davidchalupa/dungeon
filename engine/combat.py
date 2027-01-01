import math
import random

import assets.cell_types
from assets.party_members import party_members
from assets import cell_types
from assets.party_members import get_strength_attack_bonus, party_members


# Module-level map references (synced by load_level)
WORLD_MAP = []
SOLID_GRID: list[list[bool]] | None = None
FLOOR_TEX_GRID: list[list[str | None]] | None = None
turn_queue = []
turn_index = 0


def _get_actor_speed(actor: dict) -> int:
    if "stats" in actor and isinstance(actor["stats"], dict):
        return actor["stats"].get("speed", 15)
    return actor.get("speed", 15)


def start_combat_round(current_opponent):
    global turn_queue, turn_index
    living_heroes = [h for h in party_members if h["hp"] > 0]
    if current_opponent and current_opponent["alive"]:
        actors = living_heroes + [current_opponent]
        # Sort descending by speed; random float breaks exact speed ties
        turn_queue = sorted(
            actors,
            key=lambda actor: (_get_actor_speed(actor), random.random()),
            reverse=True,
        )
        turn_index = 0


def calculate_hero_attack_damage(hero, opponent):
    """Calculates physical damage dealt by a hero, including Strength bonus and enemy defense."""
    weapon = hero.get("weapon")
    if weapon is not None:
        raw_dmg = random.randint(weapon["min_atk"], weapon["max_atk"])
    else:
        raw_dmg = 0

    strength = hero.get("stats", {}).get("strength", 15)
    raw_dmg += get_strength_attack_bonus(strength)

    def_min = opponent.get("min_def", 0)
    def_max = opponent.get("max_def", 0)
    def_reduction = random.randint(def_min, def_max) if def_max >= def_min else 0

    return max(0, raw_dmg - def_reduction)


def calculate_damage(opponent, target):
    """Calculates opponent damage reduced by a random number within the target's armor defense range."""
    raw_dmg = random.randint(opponent["min_atk"], opponent["max_atk"])
    armor = target.get("armor")

    if armor and "min_def" in armor and "max_def" in armor:
        def_reduction = random.randint(armor["min_def"], armor["max_def"])
        final_dmg = max(0, raw_dmg - def_reduction)
        return final_dmg

    return raw_dmg


def apply_poison_effect(opponent, target_hero):
    """Applies poison effect if enemy defines a chance."""
    poison = opponent.get("poison")
    if not poison or "chance" not in poison:
        return ""

    roll = random.random()
    if roll < poison["chance"] and not target_hero.get("poisoned"):
        target_hero["poisoned"] = True
        msg_suffix = f" {target_hero['name']} is poisoned!"
        return msg_suffix
    return ""


def is_water(x, y, map_data=None, floor_tex_grid=None):
    active_floors = floor_tex_grid if floor_tex_grid is not None else FLOOR_TEX_GRID
    if active_floors is not None:
        h = len(active_floors)
        if h == 0 or x < 0 or y < 0 or y >= h or x >= len(active_floors[y]):
            return False
        return active_floors[y][x] == "water"

    active_map = map_data if map_data is not None else WORLD_MAP
    if not active_map:
        return False
    map_height = len(active_map)
    map_width = len(active_map[0])
    if x < 0 or y < 0 or x >= map_width or y >= map_height:
        return False
    return active_map[y][x] == 2


def is_wall(x, y, map_data=None, solid_grid=None):
    active_solid = solid_grid if solid_grid is not None else SOLID_GRID
    if active_solid is not None:
        h = len(active_solid)
        if h == 0 or x < 0 or y < 0 or y >= h or x >= len(active_solid[y]):
            return True
        return bool(active_solid[y][x])

    active_map = map_data if map_data is not None else WORLD_MAP
    if not active_map:
        return True
    map_height = len(active_map)
    map_width = len(active_map[0])
    if x < 0 or y < 0 or x >= map_width or y >= map_height:
        return True
    cell_type = active_map[y][x]
    return cell_types.is_wall(cell_type)


def can_move_to(x, y, PLAYER_RADIUS):
    for cx in (x - PLAYER_RADIUS, x + PLAYER_RADIUS):
        for cy in (y - PLAYER_RADIUS, y + PLAYER_RADIUS):
            if is_wall(math.floor(cx), math.floor(cy)):
                return False
            if is_water(math.floor(cx), math.floor(cy)):
                return False
    return True


def check_ray_clear(x1, y1, x2, y2):
    dist = math.hypot(x2 - x1, y2 - y1)
    if dist == 0:
        return True
    steps = int(dist * 15)
    for i in range(steps + 1):
        t = i / max(1, steps)
        cx = x1 + (x2 - x1) * t
        cy = y1 + (y2 - y1) * t
        if is_wall(math.floor(cx), math.floor(cy)):
            return False
    return True


def has_line_of_sight(x1, y1, x2, y2):
    if not check_ray_clear(x1, y1, x2, y2):
        return False

    dx = x2 - x1
    dy = y2 - y1
    dist = math.hypot(dx, dy)
    if dist == 0:
        return True

    dirX = dx / dist
    dirY = dy / dist
    perpX = -dirY
    perpY = dirX
    offset = 0.22

    if not check_ray_clear(x1 + perpX * offset, y1 + perpY * offset, x2 + perpX * offset, y2 + perpY * offset):
        return False
    if not check_ray_clear(x1 - perpX * offset, y1 - perpY * offset, x2 - perpX * offset, y2 - perpY * offset):
        return False
    return True


def check_enemy_encounters(posX, posY, dirX, dirY, planeX, planeY, opponents, in_combat):
    if in_combat:
        return in_combat, None, dirX, dirY, planeX, planeY, "An enemy blocks your path!"

    current_opp = None
    combat_msg = "An enemy blocks your path!"

    for opp in opponents:
        if opp.get("alive", True):
            dist_to_enemy = math.hypot(posX - opp["x"], posY - opp["y"])

            is_spider = opp.get("sprite") == "spider"
            trigger_dist = 1.5 if is_spider else 2.2

            if dist_to_enemy < trigger_dist and has_line_of_sight(posX, posY, opp["x"], opp["y"]):
                in_combat = True
                current_opp = opp
                combat_msg = f"Encountered a {opp['name']}! Combat started."

                toEnemyX = opp["x"] - posX
                toEnemyY = opp["y"] - posY
                dist = math.hypot(toEnemyX, toEnemyY)
                if dist > 0:
                    dirX = toEnemyX / dist
                    dirY = toEnemyY / dist
                    planeX = dirY * 0.4
                    planeY = -dirX * 0.4

                # --- Spiders spawn up close (0.9 cells), goblins at 1.5 cells ---
                combat_spawn_dist = 0.9 if is_spider else 1.5
                opp["x"] = posX + dirX * combat_spawn_dist
                opp["y"] = posY + dirY * combat_spawn_dist

                break

    return in_combat, current_opp, dirX, dirY, planeX, planeY, combat_msg


def award_party_exp(exp_amount):
    for hero in party_members:
        if hero["hp"] > 0:  # Only living party members gain XP
            hero["exp"] = hero.get("exp", 0) + exp_amount
    return f" Victory! Party gains {exp_amount} XP!"
