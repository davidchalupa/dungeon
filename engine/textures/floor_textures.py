import pygame

from engine.textures.floors.grass import create_grass_texture, create_grass_flowers_texture
from engine.textures.floors.water import create_water_texture, WATER_FRAME_COUNT
from engine.textures.floors.cobblestone import create_cobblestone_texture, create_cobblestone_cavern_pit_texture


# Named procedural floor textures (single Surface or animated list[Surface])
FLOOR_TEXTURES: dict[str, pygame.Surface | list[pygame.Surface]] = {
    "grass": create_grass_texture(),
    "grass_flowers": create_grass_flowers_texture(),
    "water": [create_water_texture(f) for f in range(WATER_FRAME_COUNT)],
    "cobblestone": create_cobblestone_texture(),
    "cobblestone_cavern": create_cobblestone_cavern_pit_texture(),
}

LEGACY_FLOOR_TEXTURE_KEYS = {
    1: "grass",
    2: "water",
    3: "cobblestone",
    4: "cobblestone_cavern",
}
