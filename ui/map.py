import math
import pygame
from ui.common import VIRTUAL_WIDTH, VIRTUAL_HEIGHT, initialize_fonts


def _resolve_floor_color(floor_texture_id, texture_id):
    if floor_texture_id in (1, "grass", "grass_flowers"):
        return (60, 175, 80)  # grass
    if floor_texture_id in (3, "cobblestone"):
        return (138, 134, 126)  # cobblestone
    if texture_id in (2, "organic"):
        return (130, 120, 110)  # cavern floor
    return (150, 140, 130)  # stone keep / default floor


def draw_map(
    surface,
    world_map,
    player_pos,
    dir_vec,
    opponents,
    level_name="The Dungeon",
    floor_texture_id=None,
    texture_id=1,
    floor_tex_grid=None,
    solid_grid=None,
    door_cells=None,
    visited_cells=None,
):
    font_med, font_large, font_title = initialize_fonts()

    display_title = level_name.split(":")[-1].strip().upper()

    map_box = pygame.Rect(80, 50, VIRTUAL_WIDTH - 160, VIRTUAL_HEIGHT - 100)
    pygame.draw.rect(surface, (15, 20, 32), map_box)
    pygame.draw.rect(surface, (100, 180, 255), map_box, 3)

    title_surf = font_title.render(display_title, True, (150, 220, 255))
    inst_surf = font_med.render("Press [M] or [ESC] to Close Map", True, (180, 180, 180))
    surface.blit(title_surf, (map_box.x + 20, map_box.y + 15))
    surface.blit(inst_surf, (map_box.right - inst_surf.get_width() - 20, map_box.y + 20))

    legend_y = map_box.y + 55
    legends = [
        ("Wall", (90, 90, 110)),
        ("Door", (150, 105, 60)),
        ("Floor", (150, 140, 130)),
        ("Grass", (60, 175, 80)),
        ("Water", (50, 130, 230)),
    ]

    lx = map_box.x + 20
    for name, color in legends:
        pygame.draw.rect(surface, color, (lx, legend_y, 14, 14))
        pygame.draw.rect(surface, (200, 200, 200), (lx, legend_y, 14, 14), 1)
        lbl = font_med.render(name, True, (220, 220, 220))
        surface.blit(lbl, (lx + 18, legend_y - 2))
        lx += 115

    grid_rect = pygame.Rect(map_box.x + 20, map_box.y + 85, map_box.width - 40, map_box.height - 105)
    pygame.draw.rect(surface, (10, 12, 18), grid_rect)
    pygame.draw.rect(surface, (50, 70, 100), grid_rect, 1)

    rows = len(world_map) if world_map else 0
    cols = len(world_map[0]) if rows > 0 else 0
    if cols == 0 or rows == 0:
        return

    cell_w = grid_rect.width / cols
    cell_h = grid_rect.height / rows
    cell_size = min(cell_w, cell_h) * 0.65

    offset_x = grid_rect.x + (grid_rect.width - (cols * cell_size)) / 2
    offset_y = grid_rect.y + (grid_rect.height - (rows * cell_size)) / 2

    default_floor_color = _resolve_floor_color(floor_texture_id, texture_id)

    for r in range(rows):
        display_r = rows - 1 - r
        map_row = world_map[display_r]
        floor_row = (
            floor_tex_grid[display_r]
            if floor_tex_grid and display_r < len(floor_tex_grid)
            else None
        )
        for c in range(cols):
            if c >= len(map_row):
                continue

            cell_val = map_row[c]
            cell_type = (
                int(cell_val)
                if isinstance(cell_val, (int, str)) and str(cell_val).isdigit()
                else cell_val
            )

            f_key = floor_row[c] if floor_row and c < len(floor_row) else None

            is_solid_cell = (
                bool(solid_grid[display_r][c])
                if solid_grid and display_r < len(solid_grid) and c < len(solid_grid[display_r])
                else False
            )
            is_door_cell = bool(door_cells and (c, display_r) in door_cells)

            if f_key == "water" or (solid_grid is None and cell_type == 2):
                color = (50, 130, 230)  # Water
            elif is_door_cell or (solid_grid is None and cell_type in (4, 7)):
                color = (150, 105, 60)  # Doorways
            elif is_solid_cell or (solid_grid is None and cell_type in (1, 3, 6, 8)):
                color = (90, 90, 110)  # Walls
            elif f_key in ("grass", "grass_flowers"):
                color = (60, 175, 80)  # Grass
            elif f_key == "cobblestone":
                color = (138, 134, 126)  # Cobblestone
            else:
                color = default_floor_color

            # Showing only visited cells
            is_visited = True if visited_cells is None else ((c, display_r) in visited_cells)
            if not is_visited:
                cell_rect = pygame.Rect(
                    int(offset_x + c * cell_size),
                    int(offset_y + r * cell_size),
                    int(math.ceil(cell_size)),
                    int(math.ceil(cell_size)),
                )
                pygame.draw.rect(surface, (10, 12, 18), cell_rect)
                pygame.draw.rect(surface, (20, 24, 32), cell_rect, 1)
                continue

            cell_rect = pygame.Rect(
                int(offset_x + c * cell_size),
                int(offset_y + r * cell_size),
                int(math.ceil(cell_size)),
                int(math.ceil(cell_size)),
            )
            pygame.draw.rect(surface, color, cell_rect)
            pygame.draw.rect(surface, (30, 35, 45), cell_rect, 1)

    px, py = player_pos
    p_screen_x = offset_x + px * cell_size
    p_screen_y = offset_y + (rows - py) * cell_size

    dirX, dirY = dir_vec
    mag = math.hypot(dirX, dirY)
    if mag > 0:
        dirX /= mag
        dirY /= mag

    dx = dirX
    dy = -dirY

    arrow_len = cell_size * 0.65
    arrow_width = cell_size * 0.45

    tip_x = p_screen_x + dx * arrow_len
    tip_y = p_screen_y + dy * arrow_len

    back_x = p_screen_x - dx * (arrow_len * 0.4)
    back_y = p_screen_y - dy * (arrow_len * 0.4)

    perpX = -dy
    perpY = dx

    left_x = back_x + perpX * (arrow_width * 0.5)
    left_y = back_y + perpY * (arrow_width * 0.5)

    right_x = back_x - perpX * (arrow_width * 0.5)
    right_y = back_y - perpY * (arrow_width * 0.5)

    arrow_points = [
        (int(tip_x), int(tip_y)),
        (int(left_x), int(left_y)),
        (int(right_x), int(right_y)),
    ]

    pygame.draw.polygon(surface, (255, 60, 60), arrow_points)
    pygame.draw.polygon(surface, (255, 200, 200), arrow_points, 1)

    coord_str = f"Pos: X={px:.2f}, Y={py:.2f}"
    coord_surf = font_med.render(coord_str, True, (200, 220, 240))
    surface.blit(coord_surf, (map_box.right - coord_surf.get_width() - 20, map_box.bottom - 32))
