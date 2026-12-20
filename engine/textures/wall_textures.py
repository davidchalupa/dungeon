import pygame

from engine.textures.walls.bond_brick import create_running_bond_brick_texture, create_running_bond_brick_texture_alternative
from engine.textures.walls.organic_wall import create_organic_texture, create_organic_ladder_texture
from engine.textures.walls.stone_wall import create_stone_texture
from engine.textures.walls.wooden_house import create_wooden_house_window_texture, create_wooden_house_door_texture, create_wooden_house_plain_texture
from engine.textures.walls.town_wall import create_mossy_fieldstone_texture, create_mossy_fieldstone_door_texture, create_town_gate_texture
from engine.textures.walls.hills import create_hills_texture


# Named procedural wall textures (easy to expand with new generators/variants)
WALL_TEXTURES: dict[str, pygame.Surface] = {
    "brick": create_running_bond_brick_texture(),
    "brick_alt": create_running_bond_brick_texture_alternative(),
    "organic": create_organic_texture(),
    "mossy_stone": create_mossy_fieldstone_texture(),
    "stone_blocks": create_stone_texture(),
    "wooden_house_door": create_wooden_house_door_texture(),
    "wooden_house_window": create_wooden_house_window_texture(),
    "town_door": create_mossy_fieldstone_door_texture(),
    "town_gate": create_town_gate_texture(),
    "hills": create_hills_texture(),
    "organic_ladder": create_organic_ladder_texture(),
    "wooden_house_wall": create_wooden_house_plain_texture(),
}
