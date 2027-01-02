import pygame

from assets.party_members import party_members, HERO_PORTRAIT_SIZE
from ui.common import get_fonts, get_virtual_mouse_pos_from_raw, global_party_portrait_rects
from assets.party_members import get_class_abbrev_str, get_strength_attack_bonus
from assets.items import get_item_icon
from engine.common import INVENTORY_SLOTS


# Internal drag-and-drop & mouse state trackers
_dragged_item = None
_drag_source = None
_prev_mouse_pressed = False

# Global rect references accessible across drawing and event handling
armor_slot_rect = pygame.Rect(0, 0, 0, 0)
weapon_slot_rect = pygame.Rect(0, 0, 0, 0)
shield_slot_rect = pygame.Rect(0, 0, 0, 0)
ring_slot_rects = []
silhouette_drop_rect = pygame.Rect(0, 0, 0, 0)
inv_slot_rects = []

_char_subscreen_tab = "attributes"
_char_tab_rects = {}


# ==========================================
# CHARACTER SUBSCREEN RENDER & DRAG/DROP
# ==========================================
def draw_character_subscreen(surface, hero):
    global _dragged_item, _drag_source, _prev_mouse_pressed
    global armor_slot_rect, weapon_slot_rect, shield_slot_rect, ring_slot_rects
    global silhouette_drop_rect, inv_slot_rects, _last_potion_message

    if "rings" not in hero or len(hero["rings"]) != 4:
        existing = list(hero.get("rings", []))[:4]
        hero["rings"] = existing + [None] * (4 - len(existing))

    font_med, font_large, _ = get_fonts()
    w = surface.get_width()
    bg_rect = pygame.Rect(0, 0, w, 580)
    pygame.draw.rect(surface, (22, 22, 28), bg_rect)
    pygame.draw.rect(surface, (160, 140, 90), bg_rect, 3)

    title_txt = font_large.render(
        f"Character Sheet: {hero['name']} ({hero['class']})",
        True,
        (240, 220, 150),
    )
    surface.blit(title_txt, (bg_rect.x + 20, bg_rect.y + 15))
    pygame.draw.line(surface, (90, 80, 55), (bg_rect.x + 20, bg_rect.y + 45), (bg_rect.right - 20, bg_rect.y + 45), 1)

    if "inventory" not in hero:
        hero["inventory"] = [None] * INVENTORY_SLOTS
    if "shield" not in hero:
        hero["shield"] = None

    avatar_x = bg_rect.x + 25
    avatar_y = bg_rect.y + 60
    surface.blit(hero["avatar"], (avatar_x, avatar_y))

    global _char_subscreen_tab, _char_tab_rects

    # 1. Identity block (avatar + name/class/level/exp)
    avatar_x = bg_rect.x + 25
    avatar_y = bg_rect.y + 60
    avatar_rect = pygame.Rect(avatar_x, avatar_y, HERO_PORTRAIT_SIZE, HERO_PORTRAIT_SIZE)
    surface.blit(hero["avatar"], avatar_rect.topleft)

    info_x = avatar_x + HERO_PORTRAIT_SIZE + 14
    info_y = avatar_y + 2
    name_txt = font_large.render(hero["name"], True, (255, 255, 255))
    class_txt = font_med.render(f"Class: {hero['class']}", True, (180, 180, 190))

    lvl = hero.get("level", 1)
    exp = hero.get("exp", 0)
    target_exp = lvl * (lvl + 1) * 500

    level_txt = font_med.render(f"Level: {lvl}", True, (220, 200, 100))
    exp_txt = font_med.render(f"Experience: {exp} / {target_exp}", True, (220, 200, 100))

    surface.blit(name_txt, (info_x, info_y))
    surface.blit(class_txt, (info_x, info_y + 20))
    surface.blit(level_txt, (info_x, info_y + 42))
    surface.blit(exp_txt, (info_x, info_y + 62))

    # 2. Narrow provisional tabs directly below the avatar (swap text for icons later)
    tabs = [("attributes", "ATTR"), ("skills", "SKL")]
    tab_w = 44
    tab_h = 20
    tab_gap = 8
    tab_y = avatar_y + HERO_PORTRAIT_SIZE + 10
    _char_tab_rects = {}

    for idx, (tab_key, tab_label) in enumerate(tabs):
        tx = avatar_x + idx * (tab_w + tab_gap)
        t_rect = pygame.Rect(tx, tab_y, tab_w, tab_h)
        _char_tab_rects[tab_key] = t_rect

        is_active = _char_subscreen_tab == tab_key
        fill = (65, 60, 45) if is_active else (30, 30, 38)
        border = (210, 185, 110) if is_active else (80, 80, 95)
        pygame.draw.rect(surface, fill, t_rect, border_radius=3)
        pygame.draw.rect(surface, border, t_rect, 1, border_radius=3)

        t_txt = font_med.render(tab_label, True, (255, 240, 180) if is_active else (170, 175, 185))
        surface.blit(t_txt, t_txt.get_rect(center=t_rect.center))

    # 3. Borderless stats & attributes below the tabs
    content_x = avatar_x
    content_y = tab_y + tab_h + 12

    if _char_subscreen_tab == "attributes":
        armor = hero.get("armor")
        shield = hero.get("shield")

        strength = hero.get("stats", {}).get("strength", 15)
        str_bonus = get_strength_attack_bonus(strength)
        if hero.get("weapon"):
            min_atk = hero["weapon"]["min_atk"] + str_bonus
            max_atk = hero["weapon"]["max_atk"] + str_bonus
            atk_str = f"{min_atk}-{max_atk}"
        else:
            atk_str = str(str_bonus)

        min_def = (armor["min_def"] if armor else 0) + (shield["min_def"] if shield else 0)
        max_def = (armor["max_def"] if armor else 0) + (shield["max_def"] if shield else 0)
        def_str = f"{min_def}-{max_def}" if (armor or shield) else "0"

        is_poisoned = bool(hero.get("poisoned"))
        status_text = "Poisoned" if is_poisoned else "Healthy"
        status_color = (120, 240, 120) if is_poisoned else (160, 170, 180)

        vitals = [
            ("Hit Points", f"{hero['hp']} / {hero['max_hp']}", (120, 220, 120)),
            ("Mana", f"{hero['mp']} / {hero['max_mp']}", (120, 180, 255)),
            ("Attack", atk_str, (220, 120, 120)),
            ("Defense", def_str, (120, 160, 220)),
            ("Status", status_text, status_color),
        ]
        for i, (label, val, col) in enumerate(vitals):
            ry = content_y + i * 20
            surface.blit(font_med.render(f"{label}:", True, (185, 190, 200)), (content_x, ry))
            surface.blit(font_med.render(val, True, col), (content_x + 110, ry))

        div_y = content_y + len(vitals) * 20 + 6
        pygame.draw.line(surface, (65, 65, 78), (content_x, div_y), (content_x + 210, div_y), 1)

        stats = hero.get("stats", {})
        attr_rows = [
            ("Strength", stats.get("strength", 15)),
            ("Intellect", stats.get("intellect", 15)),
            ("Endurance", stats.get("endurance", 15)),
            ("Speed", stats.get("speed", 15)),
        ]
        attr_y = div_y + 10
        for i, (label, val) in enumerate(attr_rows):
            ry = attr_y + i * 20
            surface.blit(font_med.render(f"{label}:", True, (210, 200, 150)), (content_x, ry))
            surface.blit(font_med.render(str(val), True, (240, 240, 240)), (content_x + 110, ry))
    else:
        skills = hero.get("skills", [])
        if not skills:
            surface.blit(font_med.render("No skills learned.", True, (160, 165, 175)), (content_x, content_y))
        else:
            for i, sk in enumerate(skills):
                surface.blit(font_med.render(f"• {sk}", True, (220, 220, 230)), (content_x, content_y + i * 20))

    # Silhouette & Equipment Slots
    sil_center_x = bg_rect.centerx - 40
    sil_center_y = bg_rect.centery + 10
    sil_color = (55, 55, 70)

    pygame.draw.circle(surface, sil_color, (sil_center_x, sil_center_y - 80), 20)
    torso_rect = pygame.Rect(sil_center_x - 28, sil_center_y - 55, 56, 85)
    pygame.draw.rect(surface, sil_color, torso_rect, border_radius=6)
    pygame.draw.rect(surface, sil_color, (sil_center_x - 46, sil_center_y - 50, 14, 75), border_radius=4)
    pygame.draw.rect(surface, sil_color, (sil_center_x + 32, sil_center_y - 50, 14, 75), border_radius=4)

    armor_slot_rect = pygame.Rect(sil_center_x - 20, sil_center_y - 40, 40, 40)
    weapon_slot_rect = pygame.Rect(sil_center_x - 80, sil_center_y - 20, 40, 40)
    shield_slot_rect = pygame.Rect(sil_center_x + 40, sil_center_y - 20, 40, 40)
    silhouette_drop_rect = pygame.Rect(sil_center_x - 90, sil_center_y - 100, 180, 150)

    # Armor slot
    pygame.draw.rect(surface, (30, 30, 38), armor_slot_rect)
    pygame.draw.rect(surface, (110, 100, 70), armor_slot_rect, 2)
    if hero.get("armor") is not None:
        armor_icon = get_item_icon(hero["armor"])
        surface.blit(armor_icon, armor_icon.get_rect(center=armor_slot_rect.center))

    # Weapon slot
    pygame.draw.rect(surface, (30, 30, 38), weapon_slot_rect)
    pygame.draw.rect(surface, (110, 100, 70), weapon_slot_rect, 2)
    if hero["weapon"] is not None:
        w_icon = get_item_icon(hero["weapon"])
        surface.blit(w_icon, w_icon.get_rect(center=weapon_slot_rect.center))

    # Shield slot
    pygame.draw.rect(surface, (30, 30, 38), shield_slot_rect)
    pygame.draw.rect(surface, (110, 100, 70), shield_slot_rect, 2)
    if shield is not None:
        s_icon = get_item_icon(shield)
        surface.blit(s_icon, s_icon.get_rect(center=shield_slot_rect.center))

    # 4 compact ring slots below the silhouette (~2x smaller than 40x40 equipment slots)
    ring_size = 28
    ring_gap = 8
    rings = hero["rings"]
    total_rings_w = 4 * ring_size + 3 * ring_gap
    rings_start_x = sil_center_x - total_rings_w // 2
    rings_y = max(sil_center_y + 62, 465)  # stays above the y=555 footer

    ring_slot_rects = []
    for r_idx in range(4):
        r_rect = pygame.Rect(
            rings_start_x + r_idx * (ring_size + ring_gap),
            rings_y,
            ring_size,
            ring_size,
        )
        ring_slot_rects.append(r_rect)

        pygame.draw.rect(surface, (30, 30, 38), r_rect)
        pygame.draw.rect(surface, (110, 100, 70), r_rect, 2)

        ring_item = rings[r_idx]
        if ring_item is not None:
            r_icon = get_item_icon(ring_item)
            scaled_r_icon = pygame.transform.smoothscale(r_icon, (ring_size - 6, ring_size - 6))
            surface.blit(scaled_r_icon, scaled_r_icon.get_rect(center=r_rect.center))

    # 10 Inventory Slots (Right Hand Side)
    inv_start_x = bg_rect.right - 340
    inv_start_y = bg_rect.y + 60
    slot_width = 320
    slot_height = 42
    slot_spacing = 6

    inv_slot_rects = []
    for i in range(INVENTORY_SLOTS):
        sy = inv_start_y + i * (slot_height + slot_spacing)
        s_rect = pygame.Rect(inv_start_x, sy, slot_width, slot_height)
        inv_slot_rects.append(s_rect)

        pygame.draw.rect(surface, (30, 30, 40), s_rect)
        pygame.draw.rect(surface, (90, 80, 60), s_rect, 1)

        item = hero["inventory"][i]
        if item is not None:
            icon_box = pygame.Rect(s_rect.x + 4, s_rect.y + 4, 34, 34)
            pygame.draw.rect(surface, (45, 45, 60), icon_box)
            item_icon = get_item_icon(item)
            surface.blit(item_icon, item_icon.get_rect(center=icon_box.center))

            name_surf = font_med.render(item.get("name", "Unknown Item"), True, (240, 240, 240))
            surface.blit(name_surf, (s_rect.x + 48, s_rect.y + 11))
        else:
            empty_surf = font_med.render(f"Empty Slot {i + 1}", True, (100, 100, 115))
            surface.blit(empty_surf, (s_rect.x + 15, s_rect.y + 11))

    # ==========================================
    # MOUSE INPUT POLLING & DRAG/DROP LOGIC
    # ==========================================
    # Get window size from the active surface or display
    window_size = surface.get_size()
    mouse_pos = get_virtual_mouse_pos_from_raw(pygame.mouse.get_pos(), window_size)

    mouse_buttons = pygame.mouse.get_pressed()
    left_clicked = mouse_buttons[0] and not _prev_mouse_pressed
    left_released = not mouse_buttons[0] and _prev_mouse_pressed

    # Mouse down (Pick up item or quick unequip on right-click / shift-click)
    if left_clicked:
        if weapon_slot_rect.collidepoint(mouse_pos) and hero["weapon"]:
            _dragged_item = hero["weapon"]
            _drag_source = ("weapon", None)
            hero["weapon"] = None
        elif armor_slot_rect.collidepoint(mouse_pos) and hero.get("armor"):
            _dragged_item = hero["armor"]
            _drag_source = ("armor", None)
            hero["armor"] = None
        elif shield_slot_rect.collidepoint(mouse_pos) and hero.get("shield"):
            _dragged_item = hero["shield"]
            _drag_source = ("shield", None)
            hero["shield"] = None
        elif any(r.collidepoint(mouse_pos) for r in ring_slot_rects):
            for r_idx, r_rect in enumerate(ring_slot_rects):
                if r_rect.collidepoint(mouse_pos) and hero["rings"][r_idx]:
                    _dragged_item = hero["rings"][r_idx]
                    _drag_source = ("ring", r_idx)
                    hero["rings"][r_idx] = None
                    break
        else:
            for i, rect in enumerate(inv_slot_rects):
                if rect.collidepoint(mouse_pos) and hero["inventory"][i]:
                    _dragged_item = hero["inventory"][i]
                    _drag_source = ("inventory", i)
                    hero["inventory"][i] = None
                    break

    # Mouse up (Drop item or unequip / transfer to party member)
    elif left_released and _dragged_item is not None:
        target_placed = False
        target_hero = None

        # 1. Check if dropped on any global party portrait (bottom HUD)
        for p_idx, p_rect in enumerate(global_party_portrait_rects):
            if p_rect.collidepoint(mouse_pos):
                target_hero = party_members[p_idx]
                break

        if target_hero is not None:
            # Transfer item to target hero's inventory
            placed = False
            for i in range(INVENTORY_SLOTS):
                if target_hero["inventory"][i] is None:
                    target_hero["inventory"][i] = _dragged_item
                    placed = True
                    target_placed = True
                    break
            if not placed:
                # Target hero inventory is full, return item to source
                _return_item(hero, _dragged_item, _drag_source)
                target_placed = True
        elif _dragged_item.get("type") == "potion" and silhouette_drop_rect.collidepoint(mouse_pos):
            if "heal" in _dragged_item:
                if hero["hp"] >= hero["max_hp"]:
                    _last_potion_message = f"{hero['name']} is already at full HP!"
                    _return_item(hero, _dragged_item, _drag_source)
                else:
                    was_fainted = hero["hp"] <= 0
                    healed = min(_dragged_item["heal"], hero["max_hp"] - hero["hp"])
                    hero["hp"] += healed
                    hero["heal_flash"] = 30
                    if was_fainted:
                        _last_potion_message = f"{hero['name']} drinks a Healing potion, revives, and recovers {healed} HP!"
                    else:
                        _last_potion_message = f"{hero['name']} drinks a Healing potion and recovers {healed} HP!"
                target_placed = True
            elif "mana" in _dragged_item:
                max_mp = hero.get("max_mp", 0)
                if max_mp <= 0:
                    _last_potion_message = f"{hero['name']} has no mana pool!"
                    _return_item(hero, _dragged_item, _drag_source)
                elif hero.get("mp", 0) >= max_mp:
                    _last_potion_message = f"{hero['name']} is already at full Mana!"
                    _return_item(hero, _dragged_item, _drag_source)
                else:
                    restored = min(_dragged_item["mana"], max_mp - hero.get("mp", 0))
                    hero["mp"] = hero.get("mp", 0) + restored
                    _last_potion_message = f"{hero['name']} drinks a Mana potion and restores {restored} MP!"
                target_placed = True
            elif _dragged_item.get("id") == "poison-antidote":
                if not hero.get("poisoned"):
                    _last_potion_message = f"{hero['name']} is not poisoned!"
                    _return_item(hero, _dragged_item, _drag_source)
                else:
                    hero["poisoned"] = False
                    _last_potion_message = f"{hero['name']} drinks a Poison antidote and is cured!"
                target_placed = True
        else:
            item_is_weapon = "min_atk" in _dragged_item or _dragged_item.get("type") == "weapon"
            item_is_shield = _dragged_item.get("type") == "shield"
            item_is_armor = not item_is_shield and ("min_def" in _dragged_item or _dragged_item.get("type") == "armor")
            item_is_ring = _dragged_item.get("type") == "ring"

            is_weapon_drop = weapon_slot_rect.collidepoint(mouse_pos) or (
                    silhouette_drop_rect.collidepoint(mouse_pos) and mouse_pos[0] < sil_center_x - 20
            )
            is_shield_drop = shield_slot_rect.collidepoint(mouse_pos) or (
                    silhouette_drop_rect.collidepoint(mouse_pos) and mouse_pos[0] > sil_center_x + 20
            )
            is_armor_drop = armor_slot_rect.collidepoint(mouse_pos) or (
                    silhouette_drop_rect.collidepoint(mouse_pos) and not is_weapon_drop and not is_shield_drop
            )

            if is_weapon_drop and item_is_weapon:
                allowed = _dragged_item.get("allowed_classes", ["Warrior", "Ranger", "Mage"])
                if hero["class"] in allowed:
                    # Two-handed weapons cannot be used alongside a shield
                    if _dragged_item.get("two_handed") and hero.get("shield"):
                        placed_shield = False
                        for i in range(INVENTORY_SLOTS):
                            if hero["inventory"][i] is None:
                                hero["inventory"][i] = hero["shield"]
                                placed_shield = True
                                break
                        if placed_shield:
                            hero["shield"] = None
                        else:
                            # Inventory full: cannot unequip shield to equip 2H weapon
                            _return_item(hero, _dragged_item, _drag_source)
                            target_placed = True

                    if not target_placed:
                        old_weapon = hero["weapon"]
                        hero["weapon"] = _dragged_item
                        target_placed = True
                        if old_weapon:
                            _return_item(hero, old_weapon, _drag_source)
                else:
                    _return_item(hero, _dragged_item, _drag_source)
                    target_placed = True

            elif is_armor_drop and item_is_armor:
                allowed = _dragged_item.get("allowed_classes", ["Warrior", "Ranger", "Mage"])
                if hero["class"] in allowed:
                    old_armor = hero.get("armor")
                    hero["armor"] = _dragged_item
                    target_placed = True
                    if old_armor:
                        _return_item(hero, old_armor, _drag_source)
                else:
                    _return_item(hero, _dragged_item, _drag_source)
                    target_placed = True

            elif is_shield_drop and item_is_shield:
                allowed = _dragged_item.get("allowed_classes", ["Warrior", "Ranger", "Mage"])
                has_two_handed_weapon = bool(hero.get("weapon") and hero["weapon"].get("two_handed"))
                if hero["class"] in allowed and not has_two_handed_weapon:
                    old_shield = hero.get("shield")
                    hero["shield"] = _dragged_item
                    target_placed = True
                    if old_shield:
                        _return_item(hero, old_shield, _drag_source)
                else:
                    _return_item(hero, _dragged_item, _drag_source)
                    target_placed = True

            elif item_is_ring and any(r.collidepoint(mouse_pos) for r in ring_slot_rects):
                for r_idx, r_rect in enumerate(ring_slot_rects):
                    if r_rect.collidepoint(mouse_pos):
                        allowed = _dragged_item.get("allowed_classes", ["Warrior", "Ranger", "Mage"])
                        if hero["class"] in allowed:
                            old_ring = hero["rings"][r_idx]
                            hero["rings"][r_idx] = _dragged_item
                            target_placed = True
                            if old_ring:
                                _return_item(hero, old_ring, _drag_source)
                        else:
                            _return_item(hero, _dragged_item, _drag_source)
                            target_placed = True
                        break

            else:
                # Only allow dropping into EMPTY inventory slots (unequip to inventory)
                for i, rect in enumerate(inv_slot_rects):
                    if rect.collidepoint(mouse_pos) and hero["inventory"][i] is None:
                        hero["inventory"][i] = _dragged_item
                        target_placed = True

            # If dropped on occupied slot or no empty slots found, restore to original equipment slot
            if not target_placed and _drag_source[0] in ("weapon", "armor", "shield"):
                stype = _drag_source[0]
                hero[stype] = _dragged_item  # Restore: hero["armor"] = item
            elif not target_placed and _drag_source[0] == "ring":
                r_idx = _drag_source[1]
                if hero["rings"][r_idx] is None:
                    hero["rings"][r_idx] = _dragged_item
                else:
                    for i in range(INVENTORY_SLOTS):
                        if hero["inventory"][i] is None:
                            hero["inventory"][i] = _dragged_item
                            break

            elif not target_placed and _drag_source[0] == "inventory":
                for i in range(INVENTORY_SLOTS):
                    if hero["inventory"][i] is None:
                        hero["inventory"][i] = _dragged_item
                        break

        _dragged_item = None
        _drag_source = None

    _prev_mouse_pressed = mouse_buttons[0]

    # ==========================================
    # MOUSE HOVER TOOLTIPS (Equipment & Inventory)
    # ==========================================
    hovered_item = None
    hover_title = ""
    hover_stats = ""
    hover_classes = ""

    if weapon_slot_rect.collidepoint(mouse_pos) and hero["weapon"]:
        hovered_item = hero["weapon"]
        two_hand_tag = " (2H)" if hero["weapon"].get("two_handed") else ""
        hover_title = f"Weapon: {hero['weapon']['name']}{two_hand_tag}"
        hover_stats = f"Atk: {hero['weapon']['min_atk']}-{hero['weapon']['max_atk']}"
        allowed_str = get_class_abbrev_str(hero['weapon'].get("allowed_classes", []))
        hover_classes = f"Classes: {allowed_str}"
    elif armor_slot_rect.collidepoint(mouse_pos) and hero.get("armor"):
        hovered_item = hero["armor"]
        hover_title = f"Armor: {hero['armor']['name']}"
        hover_stats = f"Def: {hero['armor']['min_def']}-{hero['armor']['max_def']}"
        allowed_str = get_class_abbrev_str(hero['armor'].get("allowed_classes", []))
        hover_classes = f"Classes: {allowed_str}"
    elif shield_slot_rect.collidepoint(mouse_pos) and hero.get("shield"):
        hovered_item = hero["shield"]
        hover_title = f"Shield: {hero['shield']['name']}"
        hover_stats = f"Def: {hero['shield']['min_def']}-{hero['shield']['max_def']}"
        allowed_str = get_class_abbrev_str(hero['shield'].get("allowed_classes", []))
        hover_classes = f"Classes: {allowed_str}"
    elif any(r.collidepoint(mouse_pos) for r in ring_slot_rects):
        for r_idx, r_rect in enumerate(ring_slot_rects):
            ring_item = hero["rings"][r_idx]
            if r_rect.collidepoint(mouse_pos) and ring_item:
                hovered_item = ring_item
                hover_title = f"Ring: {ring_item['name']}"
                hover_stats = "Accessory (Ring)"
                allowed_str = get_class_abbrev_str(ring_item.get("allowed_classes", []))
                hover_classes = f"Classes: {allowed_str}"
                break
    else:
        # Check inventory slots for hovers
        for i, rect in enumerate(inv_slot_rects):
            if rect.collidepoint(mouse_pos) and hero["inventory"][i]:
                item = hero["inventory"][i]
                hovered_item = item
                hover_title = f"{item['name']}"

                # Format stats based on item type
                if "min_atk" in item:
                    hover_stats = f"Atk: {item['min_atk']}-{item['max_atk']}"
                elif "min_def" in item:
                    hover_stats = f"Def: {item['min_def']}-{item['max_def']}"
                elif item.get("type") == "potion" and "heal" in item:
                    hover_stats = f"Restores {item['heal']} HP (Drag to body)"
                elif item.get("type") == "potion" and "mana" in item:
                    hover_stats = f"Restores {item['mana']} MP (Drag to body)"
                elif item.get("type") == "potion" and item.get("id") == "poison-antidote":
                    hover_stats = "Cures Poison (Drag to body)"
                elif item.get("type") == "ring":
                    hover_stats = "Accessory (Ring)"
                else:
                    hover_stats = "Item"

                allowed_str = get_class_abbrev_str(item.get("allowed_classes", []))
                hover_classes = f"Classes: {allowed_str}"
                break

    if hovered_item:
        tip_surf_title = font_med.render(hover_title, True, (255, 255, 150))
        tip_surf_stats = font_med.render(hover_stats, True, (200, 200, 200))
        tip_surf_classes = font_med.render(hover_classes, True, (150, 200, 255))

        max_w = max(tip_surf_title.get_width(), tip_surf_stats.get_width(), tip_surf_classes.get_width())
        tip_rect = pygame.Rect(mouse_pos[0] + 10, mouse_pos[1] - 40, max_w + 16, 64)

        # Keep tooltip on-screen if near right/bottom edges
        if tip_rect.right > surface.get_width():
            tip_rect.x = mouse_pos[0] - tip_rect.width - 10

        pygame.draw.rect(surface, (15, 15, 25), tip_rect)
        pygame.draw.rect(surface, (200, 180, 100), tip_rect, 1)

        surface.blit(tip_surf_title, (tip_rect.x + 8, tip_rect.y + 4))
        surface.blit(tip_surf_stats, (tip_rect.x + 8, tip_rect.y + 22))
        surface.blit(tip_surf_classes, (tip_rect.x + 8, tip_rect.y + 40))

    # Dragged item cursor icon
    if _dragged_item is not None:
        surface.blit(get_item_icon(_dragged_item), (mouse_pos[0] - 16, mouse_pos[1] - 16))

    footer_txt = font_med.render("Drag items to equip/unequip/inventory | [ESC] Return", True, (170, 170, 170))
    surface.blit(footer_txt, footer_txt.get_rect(center=(bg_rect.centerx, 555)))


def _return_item(hero, item, source):
    if not source:
        return
    stype, idx = source
    if stype == "weapon":
        hero["weapon"] = item
    elif stype == "armor":
        hero["armor"] = item
    elif stype == "shield":
        hero["shield"] = item
    elif stype == "ring":
        if hero["rings"][idx] is None:
            hero["rings"][idx] = item
        else:
            for i in range(INVENTORY_SLOTS):
                if hero["inventory"][i] is None:
                    hero["inventory"][i] = item
                    break
    elif stype == "inventory":
        if hero["inventory"][idx] is None:
            hero["inventory"][idx] = item
        else:
            for i in range(INVENTORY_SLOTS):
                if hero["inventory"][i] is None:
                    hero["inventory"][i] = item
                    break
