"""Pre-cached vertical wall strips keyed by named procedural wall textures."""

from engine.textures.wall_textures import WALL_TEXTURES

# Pre-cache 1px-wide vertical strips for every registered wall texture
TEXTURE_STRIPS: dict[str, list] = {
    tex_key: [tex.subsurface((x, 0, 1, tex.get_height())) for x in range(tex.get_width())]
    for tex_key, tex in WALL_TEXTURES.items()
}


def get_wall_strips(
    wall_tex_grid: list[list[str | None]] | None,
    map_x: int,
    map_y: int,
    fallback_key: str = "mossy_stone",
):
    """Returns vertical texture strips for the hit wall cell (x, y)."""
    tex_key = fallback_key
    if wall_tex_grid and 0 <= map_y < len(wall_tex_grid) and 0 <= map_x < len(wall_tex_grid[map_y]):
        candidate = wall_tex_grid[map_y][map_x]
        if candidate in TEXTURE_STRIPS:
            tex_key = candidate
    return TEXTURE_STRIPS.get(tex_key) or next(iter(TEXTURE_STRIPS.values()))
