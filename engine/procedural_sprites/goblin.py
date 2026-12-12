import math
import random
import pygame

GOBLIN_ANIM_FRAMES = 4
goblin_sprite_cache: dict[tuple, pygame.Surface] = {}


def _clamp_rgb(r: int, g: int, b: int) -> tuple[int, int, int]:
    return (
        max(0, min(255, r)),
        max(0, min(255, g)),
        max(0, min(255, b)),
    )


def _shade(rgb: tuple[int, int, int], dr: int, dg: int, db: int) -> tuple[int, int, int]:
    return _clamp_rgb(rgb[0] + dr, rgb[1] + dg, rgb[2] + db)


def _draw_polygon_outline(
    surf: pygame.Surface,
    points: list[tuple[float, float]],
    fill_rgba: tuple[int, int, int, int],
    outline_rgba: tuple[int, int, int, int] = (22, 24, 20, 240),
    width: int = 3,
) -> None:
    if len(points) >= 3:
        pygame.draw.polygon(surf, fill_rgba, points)
        pygame.draw.polygon(surf, outline_rgba, points, width)


def _draw_limb_segment(
    surf: pygame.Surface,
    p0: tuple[float, float],
    p1: tuple[float, float],
    radius_start: float,
    radius_end: float,
    fill_rgb: tuple[int, int, int],
    outline_rgb: tuple[int, int, int] = (22, 24, 20),
    alpha: int = 255,
    steps: int = 10,
) -> None:
    """Tapered capsule-like limb drawn as overlapping shaded circles with outline."""
    dx = p1[0] - p0[0]
    dy = p1[1] - p0[1]
    length = math.hypot(dx, dy)
    if length < 1e-4:
        pygame.draw.circle(surf, (*fill_rgb, alpha), (int(p0[0]), int(p0[1])), int(radius_start))
        return

    for i in range(steps + 1):
        t = i / steps
        x = p0[0] + dx * t
        y = p0[1] + dy * t
        rad = radius_start * (1.0 - t) + radius_end * t + 2.5
        pygame.draw.circle(surf, (*outline_rgb, alpha), (int(x), int(y)), max(1, int(rad)))

    for i in range(steps + 1):
        t = i / steps
        x = p0[0] + dx * t
        y = p0[1] + dy * t
        rad = radius_start * (1.0 - t) + radius_end * t
        pygame.draw.circle(surf, (*fill_rgb, alpha), (int(x), int(y)), max(1, int(rad)))

    highlight_rgb = _shade(fill_rgb, 28, 32, 20)
    for i in range(1, steps):
        t = i / steps
        rad = radius_start * (1.0 - t) + radius_end * t
        x = p0[0] + dx * t - rad * 0.25
        y = p0[1] + dy * t - rad * 0.25
        if rad >= 4.0:
            pygame.draw.circle(
                surf,
                (*highlight_rgb, min(255, alpha)),
                (int(x), int(y)),
                max(1, int(rad * 0.35)),
            )


def _draw_club(
    surf: pygame.Surface,
    hand_pos: tuple[float, float],
    angle_rad: float,
    club_scale: float = 1.0,
    outline_rgb: tuple[int, int, int] = (20, 18, 16),
) -> None:
    """Draws a gnarled wooden war-club with iron studs anchored near the goblin's hand."""
    ux = math.cos(angle_rad)
    uy = math.sin(angle_rad)
    nx = -uy
    ny = ux

    handle_len = 13.0 * club_scale
    club_len = 50.0 * club_scale
    base_x = hand_pos[0] - ux * handle_len
    base_y = hand_pos[1] - uy * handle_len
    tip_x = hand_pos[0] + ux * club_len
    tip_y = hand_pos[1] + uy * club_len

    w_base = 4.5 * club_scale
    w_grip = 6.5 * club_scale
    w_head = 13.5 * club_scale
    w_tip = 8.0 * club_scale

    pts = [
        (base_x + nx * w_base, base_y + ny * w_base),
        (hand_pos[0] + nx * w_grip, hand_pos[1] + ny * w_grip),
        (tip_x + nx * w_head, tip_y + ny * w_head),
        (tip_x + ux * 6.0 * club_scale + nx * w_tip, tip_y + uy * 6.0 * club_scale + ny * w_tip),
        (tip_x + ux * 6.0 * club_scale - nx * w_tip, tip_y + uy * 6.0 * club_scale - ny * w_tip),
        (tip_x - nx * w_head, tip_y - ny * w_head),
        (hand_pos[0] - nx * w_grip, hand_pos[1] - ny * w_grip),
        (base_x - nx * w_base, base_y - ny * w_base),
    ]

    _draw_polygon_outline(surf, pts, (112, 72, 38, 255), (*outline_rgb, 255), width=3)

    mid_x = (hand_pos[0] + tip_x) * 0.5
    mid_y = (hand_pos[1] + tip_y) * 0.5
    pygame.draw.line(
        surf,
        (152, 104, 56, 230),
        (hand_pos[0] + nx * 4.0 * club_scale, hand_pos[1] + ny * 4.0 * club_scale),
        (tip_x + nx * 9.0 * club_scale, tip_y + ny * 9.0 * club_scale),
        2,
    )
    pygame.draw.line(
        surf,
        (74, 46, 24, 220),
        (mid_x - nx * 3.0 * club_scale, mid_y - ny * 3.0 * club_scale),
        (tip_x - nx * 6.0 * club_scale, tip_y - ny * 6.0 * club_scale),
        2,
    )

    for frac, side in ((0.68, 1.0), (0.82, -1.0), (0.92, 1.0)):
        sx = base_x + (tip_x - base_x) * frac + nx * side * 11.0 * club_scale
        sy = base_y + (tip_y - base_y) * frac + ny * side * 11.0 * club_scale
        r = max(2, int(4 * club_scale))
        pygame.draw.circle(surf, (138, 144, 154, 255), (int(sx), int(sy)), r)
        pygame.draw.circle(surf, (35, 38, 42, 255), (int(sx), int(sy)), r, 1)


def generate_goblin_frame(
    skin_rgb: tuple[int, int, int] = (86, 146, 62),
    tunic_rgb: tuple[int, int, int] = (118, 66, 44),
    anim_frame: int = 0,
    state: str = "walk",
    seed: int = 101,
    facing: int = 1,
) -> pygame.Surface:
    """Generates a detailed 256x256 front-facing procedural goblin sprite frame.

    state: "idle", "walk", "windup", or "attack"
    anim_frame: int in [0, GOBLIN_ANIM_FRAMES)
    facing: 1 for weapon on screen-right, -1 for mirrored
    """
    base_size = 256
    surf = pygame.Surface((base_size, base_size), pygame.SRCALPHA)
    rng = random.Random(seed)

    phase = (anim_frame % GOBLIN_ANIM_FRAMES) / GOBLIN_ANIM_FRAMES
    angle = phase * math.tau

    # 3-step shading + dark outline
    outline_rgb = _shade(skin_rgb, -68, -74, -48)
    skin_shadow = _shade(skin_rgb, -34, -38, -24)
    skin_deep = _shade(skin_rgb, -52, -56, -36)
    skin_hi = _shade(skin_rgb, 34, 42, 22)

    tunic_shadow = _shade(tunic_rgb, -32, -22, -16)
    tunic_hi = _shade(tunic_rgb, 28, 22, 16)
    cloth_dark = (52, 46, 40)

    # Front-facing motion parameters per state
    if state == "idle":
        bob_y = math.sin(angle) * 3.0
        sway_x = math.sin(angle) * 2.0
        lift_l = max(0.0, math.sin(angle)) * 2.0
        lift_r = max(0.0, math.sin(angle + math.pi)) * 2.0
        club_angle = -0.95 + math.sin(angle) * 0.12
        club_scale = 0.95
        weapon_hand_offset = (34.0, 16.0)
    elif state == "windup":
        bob_y = -4.0 + math.sin(angle) * 2.0
        sway_x = -4.0
        lift_l = 4.0
        lift_r = 0.0
        club_angle = -1.95 - phase * 0.25
        club_scale = 0.90
        weapon_hand_offset = (30.0, -14.0)
    elif state == "attack":
        bob_y = 5.0 + math.cos(angle) * 2.0
        sway_x = 5.0
        lift_l = 0.0
        lift_r = 5.0
        club_angle = 1.15 + math.sin(angle) * 0.25
        club_scale = 1.18
        weapon_hand_offset = (16.0, 26.0)
    else:  # "walk"
        bob_y = abs(math.sin(angle)) * -6.0
        sway_x = math.sin(angle) * 4.5
        lift_l = max(0.0, math.sin(angle)) * 12.0
        lift_r = max(0.0, math.sin(angle + math.pi)) * 12.0
        club_angle = -0.95 + math.cos(angle) * 0.28
        club_scale = 0.95
        weapon_hand_offset = (34.0, 14.0 - lift_l * 0.3)

    # Grounded contact shadow
    shadow_w = int(124 - abs(bob_y) * 1.4)
    pygame.draw.ellipse(
        surf,
        (12, 14, 11, 130),
        (base_size // 2 - shadow_w // 2, 220, shadow_w, 22),
    )

    work = pygame.Surface((base_size, base_size), pygame.SRCALPHA)
    cx = 128.0 + sway_x
    hip_y = 154.0 + bob_y
    shoulder_y = 110.0 + bob_y

    # ---- 1. Legs (Left & Right in Front View) ----
    l_hip = (cx - 17.0, hip_y + 2.0)
    l_foot = (cx - 22.0, 217.0 - lift_l)
    l_knee = (cx - 25.0, (l_hip[1] + l_foot[1]) * 0.5 - lift_l * 0.35)
    _draw_limb_segment(work, l_hip, l_knee, 13.5, 10.5, skin_rgb, outline_rgb)
    _draw_limb_segment(work, l_knee, l_foot, 10.5, 8.0, skin_rgb, outline_rgb)
    pygame.draw.ellipse(work, (*skin_rgb, 255), (int(l_foot[0] - 13), int(l_foot[1] - 5), 25, 13))
    pygame.draw.ellipse(work, (*outline_rgb, 255), (int(l_foot[0] - 13), int(l_foot[1] - 5), 25, 13), 2)
    for toe_dx in (-9, -3, 3):
        pygame.draw.circle(work, (*skin_deep, 255), (int(l_foot[0] + toe_dx), int(l_foot[1] + 6)), 2)

    r_hip = (cx + 17.0, hip_y + 2.0)
    r_foot = (cx + 22.0, 217.0 - lift_r)
    r_knee = (cx + 25.0, (r_hip[1] + r_foot[1]) * 0.5 - lift_r * 0.35)
    _draw_limb_segment(work, r_hip, r_knee, 13.5, 10.5, skin_rgb, outline_rgb)
    _draw_limb_segment(work, r_knee, r_foot, 10.5, 8.0, skin_rgb, outline_rgb)
    pygame.draw.ellipse(work, (*skin_rgb, 255), (int(r_foot[0] - 12), int(r_foot[1] - 5), 25, 13))
    pygame.draw.ellipse(work, (*outline_rgb, 255), (int(r_foot[0] - 12), int(r_foot[1] - 5), 25, 13), 2)
    for toe_dx in (-3, 3, 9):
        pygame.draw.circle(work, (*skin_deep, 255), (int(r_foot[0] + toe_dx), int(r_foot[1] + 6)), 2)

    # ---- 2. Broad Hunched Torso & Ragged Tunic ----
    torso_pts = [
        (cx - 34.0, shoulder_y - 1.0),
        (cx - 15.0, shoulder_y - 8.0),
        (cx + 15.0, shoulder_y - 8.0),
        (cx + 34.0, shoulder_y - 1.0),
        (cx + 29.0, hip_y + 8.0),
        (cx - 29.0, hip_y + 8.0),
    ]
    _draw_polygon_outline(work, torso_pts, (*skin_rgb, 255), (*outline_rgb, 255), width=3)

    pygame.draw.arc(
        work,
        (*skin_hi, 190),
        (int(cx - 23.0), int(shoulder_y - 4.0), 46, 16),
        3.3,
        6.1,
        2,
    )
    for _ in range(18):
        sx = cx + rng.uniform(-25.0, 25.0)
        sy = shoulder_y + rng.uniform(0.0, hip_y - shoulder_y - 2.0)
        sr = rng.randint(2, 4)
        spot_col = skin_shadow if rng.random() < 0.65 else skin_hi
        pygame.draw.circle(work, (*spot_col, 130), (int(sx), int(sy)), sr)

    tunic_pts = [
        (cx - 32.0, shoulder_y + 4.0),
        (cx - 12.0, shoulder_y + 2.0),
        (cx, shoulder_y + 16.0),
        (cx + 12.0, shoulder_y + 2.0),
        (cx + 32.0, shoulder_y + 4.0),
        (cx + 30.0, hip_y + 16.0),
        (cx + 15.0, hip_y + 10.0),
        (cx + 3.0, hip_y + 19.0),
        (cx - 9.0, hip_y + 11.0),
        (cx - 21.0, hip_y + 18.0),
        (cx - 30.0, hip_y + 13.0),
    ]
    _draw_polygon_outline(work, tunic_pts, (*tunic_rgb, 255), (*cloth_dark, 255), width=3)

    pygame.draw.line(
        work,
        (*tunic_hi, 200),
        (int(cx - 27.0), int(shoulder_y + 7.0)),
        (int(cx - 13.0), int(shoulder_y + 5.0)),
        3,
    )
    pygame.draw.line(
        work,
        (*tunic_shadow, 220),
        (int(cx - 13.0), int(shoulder_y + 16.0)),
        (int(cx - 16.0), int(hip_y + 12.0)),
        2,
    )
    pygame.draw.line(
        work,
        (*tunic_shadow, 220),
        (int(cx + 13.0), int(shoulder_y + 16.0)),
        (int(cx + 16.0), int(hip_y + 12.0)),
        2,
    )

    pygame.draw.rect(work, (*cloth_dark, 255), (int(cx - 30.0), int(hip_y - 2.0), 60, 9), border_radius=2)
    pygame.draw.rect(work, (206, 174, 74, 255), (int(cx - 7.0), int(hip_y - 3.0), 14, 11), border_radius=2)
    pygame.draw.rect(work, (*cloth_dark, 255), (int(cx - 3.0), int(hip_y - 1.0), 6, 7))

    # ---- 3. Off-Hand Arm (Screen-Left) ----
    off_shoulder = (cx - 30.0, shoulder_y + 4.0)
    off_elbow = (cx - 41.0, shoulder_y + 22.0 - lift_r * 0.25)
    off_hand = (cx - 36.0, shoulder_y + 40.0 - lift_r * 0.4)
    _draw_limb_segment(work, off_shoulder, off_elbow, 11.5, 9.0, skin_rgb, outline_rgb)
    _draw_limb_segment(work, off_elbow, off_hand, 9.0, 7.2, skin_rgb, outline_rgb)
    pygame.draw.circle(work, (*skin_rgb, 255), (int(off_hand[0]), int(off_hand[1])), 7)
    pygame.draw.circle(work, (*outline_rgb, 255), (int(off_hand[0]), int(off_hand[1])), 7, 2)

    # ---- 4. Front-Facing Head, Splayed Ears, Two Glowing Eyes & Snarl ----
    head_cx = cx
    head_cy = shoulder_y - 27.0

    left_ear = [
        (head_cx - 24.0, head_cy - 8.0),
        (head_cx - 66.0, head_cy - 21.0 + bob_y * 0.2),
        (head_cx - 25.0, head_cy + 8.0),
    ]
    right_ear = [
        (head_cx + 24.0, head_cy - 8.0),
        (head_cx + 66.0, head_cy - 21.0 + bob_y * 0.2),
        (head_cx + 25.0, head_cy + 8.0),
    ]
    _draw_polygon_outline(work, left_ear, (*skin_rgb, 255), (*outline_rgb, 255), width=3)
    _draw_polygon_outline(work, right_ear, (*skin_rgb, 255), (*outline_rgb, 255), width=3)

    pygame.draw.polygon(
        work,
        (*skin_deep, 220),
        [
            (head_cx - 27.0, head_cy - 4.0),
            (head_cx - 54.0, head_cy - 15.0 + bob_y * 0.2),
            (head_cx - 27.0, head_cy + 4.0),
        ],
    )
    pygame.draw.polygon(
        work,
        (*skin_deep, 220),
        [
            (head_cx + 27.0, head_cy - 4.0),
            (head_cx + 54.0, head_cy - 15.0 + bob_y * 0.2),
            (head_cx + 27.0, head_cy + 4.0),
        ],
    )

    head_pts = [
        (head_cx - 25.0, head_cy - 19.0),
        (head_cx, head_cy - 27.0),
        (head_cx + 25.0, head_cy - 19.0),
        (head_cx + 30.0, head_cy + 2.0),
        (head_cx + 21.0, head_cy + 19.0),
        (head_cx, head_cy + 24.0),
        (head_cx - 21.0, head_cy + 19.0),
        (head_cx - 30.0, head_cy + 2.0),
    ]
    _draw_polygon_outline(work, head_pts, (*skin_rgb, 255), (*outline_rgb, 255), width=3)

    pygame.draw.arc(
        work,
        (*skin_hi, 210),
        (int(head_cx - 20.0), int(head_cy - 23.0), 40, 21),
        3.3,
        5.9,
        3,
    )

    eye_y = head_cy - 3.0
    for side in (-1, 1):
        ex = head_cx + side * 12.5
        pygame.draw.line(
            work,
            (*outline_rgb, 255),
            (int(ex - side * 8.0), int(eye_y - 3.0)),
            (int(ex + side * 7.0), int(eye_y - 8.0)),
            4,
        )
        pygame.draw.circle(work, (255, 218, 65, 255), (int(ex), int(eye_y)), 5)
        pygame.draw.circle(work, (210, 45, 25, 255), (int(ex), int(eye_y)), 2)
        pygame.draw.circle(work, (255, 255, 235, 240), (int(ex - 1), int(eye_y - 2)), 1)

    pygame.draw.ellipse(work, (*skin_hi, 230), (int(head_cx - 7.5), int(head_cy), 15, 11))
    pygame.draw.ellipse(work, (*outline_rgb, 255), (int(head_cx - 7.5), int(head_cy), 15, 11), 2)
    pygame.draw.circle(work, (*outline_rgb, 255), (int(head_cx - 3.0), int(head_cy + 7.0)), 1)
    pygame.draw.circle(work, (*outline_rgb, 255), (int(head_cx + 3.0), int(head_cy + 7.0)), 1)

    # Wide snarling mouth + smaller teeth
    mouth_y = head_cy + 14.0
    pygame.draw.arc(
        work,
        (42, 16, 16, 255),
        (int(head_cx - 14.0), int(mouth_y - 3.0), 28, 8),
        0.15,
        math.pi - 0.15,
        2,
    )
    tooth_col = (238, 232, 208, 255)
    for tx, ty, dir_y in (
        (head_cx - 8.0, mouth_y + 0.5, -2.5),
        (head_cx - 2.5, mouth_y + 1.0, 2.2),
        (head_cx + 3.0, mouth_y + 1.0, 2.2),
        (head_cx + 8.5, mouth_y + 0.5, -2.5),
    ):
        pygame.draw.polygon(work, tooth_col, [(tx - 1.5, ty), (tx + 1.5, ty), (tx, ty + dir_y)])

    # ---- 5. Weapon Arm + War-Club (Screen-Right) ----
    w_shoulder = (cx + 30.0, shoulder_y + 4.0)
    w_hand = (cx + weapon_hand_offset[0] * 1.08, shoulder_y + weapon_hand_offset[1] * 1.05)
    w_elbow = (
        (w_shoulder[0] + w_hand[0]) * 0.5 + 8.0,
        (w_shoulder[1] + w_hand[1]) * 0.5 + 4.0,
    )

    _draw_club(work, w_hand, club_angle, club_scale=club_scale * 1.08, outline_rgb=outline_rgb)
    _draw_limb_segment(work, w_shoulder, w_elbow, 11.5, 9.0, skin_rgb, outline_rgb)
    _draw_limb_segment(work, w_elbow, w_hand, 9.0, 7.2, skin_rgb, outline_rgb)
    pygame.draw.circle(work, (*skin_hi, 230), (int(w_hand[0]), int(w_hand[1])), 7)
    pygame.draw.circle(work, (*outline_rgb, 255), (int(w_hand[0]), int(w_hand[1])), 7, 2)

    if facing < 0:
        work = pygame.transform.flip(work, True, False)

    surf.blit(work, (0, 0))
    return surf


def get_cached_goblin_sprite(
    width: int,
    height: int,
    anim_frame: int = 0,
    state: str = "walk",
    skin_rgb: tuple[int, int, int] = (86, 146, 62),
    tunic_rgb: tuple[int, int, int] = (118, 66, 44),
    seed: int = 101,
    facing: int = 1,
) -> pygame.Surface:
    """Cached, size-scaled front-facing procedural goblin sprite."""
    target_w = max(10, width)
    target_h = max(10, height)
    frame_idx = anim_frame % GOBLIN_ANIM_FRAMES

    key = ("goblin", target_w, target_h, frame_idx, state, skin_rgb, tunic_rgb, seed, facing)
    if key not in goblin_sprite_cache:
        base_surf = generate_goblin_frame(
            skin_rgb=skin_rgb,
            tunic_rgb=tunic_rgb,
            anim_frame=frame_idx,
            state=state,
            seed=seed,
            facing=facing,
        )
        goblin_sprite_cache[key] = pygame.transform.smoothscale(base_surf, (target_w, target_h))

    return goblin_sprite_cache[key]
