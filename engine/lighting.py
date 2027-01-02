import math
import pygame


def _smoothstep(edge0: float, edge1: float, x: float) -> float:
    if edge0 == edge1:
        return 1.0 if x >= edge1 else 0.0
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def _lerp_rgb(
    a: tuple[int, int, int],
    b: tuple[int, int, int],
    t: float,
) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, float(t)))
    return (
        int(round(a[0] + (b[0] - a[0]) * t)),
        int(round(a[1] + (b[1] - a[1]) * t)),
        int(round(a[2] + (b[2] - a[2]) * t)),
    )


def compute_lighting(minutes_since_midnight: int) -> dict:
    """Gradual 24-hour lighting parameters.

    7:00 PM is clearly dusk/fading; 2:00 AM is cool night without crushing UI.
    """
    m = minutes_since_midnight % 1440
    hour = m / 60.0

    # Dawn rises ~04:45-07:00; dusk falls ~16:45-19:15 so 19:00 is already dim.
    dawn = _smoothstep(4.75, 7.0, hour)
    dusk = 1.0 - _smoothstep(16.75, 19.25, hour)
    daylight = dawn * dusk

    # Twilight accent peaks around 05:50 and 18:00, then tapers into night.
    dawn_glow = math.exp(-((hour - 5.85) / 0.95) ** 2)
    dusk_glow = math.exp(-((hour - 18.0) / 0.95) ** 2)
    twilight = min(1.0, max(dawn_glow, dusk_glow))

    night_top, night_bot = (10, 15, 34), (24, 34, 64)
    day_top, day_bot = (104, 158, 235), (196, 224, 248)
    twi_top, twi_bot = (48, 38, 86), (168, 92, 76)

    sky_top = _lerp_rgb(night_top, day_top, daylight)
    sky_bot = _lerp_rgb(night_bot, day_bot, daylight)

    twi_mix = twilight * (0.20 + 0.80 * daylight)
    sky_top = _lerp_rgb(sky_top, twi_top, twi_mix * 0.50)
    sky_bot = _lerp_rgb(sky_bot, twi_bot, twi_mix * 0.55)

    # Keep floor/wall scaling moderate if you also apply a BLEND_MULT tint pass.
    scene_light = 0.36 + 0.64 * daylight

    night_tint = (145, 170, 232)
    twi_tint = (242, 196, 172)
    day_tint = (255, 255, 255)
    tint = _lerp_rgb(night_tint, day_tint, daylight)
    tint = _lerp_rgb(tint, twi_tint, twilight * 0.30)

    sun_visible = daylight > 0.06
    sun_alpha = max(0.0, min(1.0, (daylight - 0.06) / 0.24))

    day_span = max(0.0, min(1.0, (hour - 5.0) / 14.0))
    sun_azimuth = math.radians(75.0 + day_span * 210.0)
    sun_height = max(0.06, math.sin(day_span * math.pi) * 0.75)

    return {
        "daylight": daylight,
        "scene_light": scene_light,
        "sky_top": sky_top,
        "sky_bot": sky_bot,
        "tint": tint,
        "sun_visible": sun_visible,
        "sun_alpha": sun_alpha,
        "sun_azimuth": sun_azimuth,
        "sun_height": sun_height,
    }


def apply_scene_tint(
    surface: pygame.Surface,
    tint: tuple[int, int, int],
    scratch: pygame.Surface | None = None,
) -> pygame.Surface:
    """Multiply the scene by a tint without modifying the HUD."""

    if tint == (255, 255, 255):
        return surface

    # Always create a separate overlay for this diagnostic version.
    overlay = pygame.Surface(surface.get_size())
    overlay.fill(tint)

    surface.blit(
        overlay,
        (0, 0),
        special_flags=pygame.BLEND_MULT,
    )

    return surface


DEFAULT_DUNGEON_TINT: tuple[int, int, int] = (32, 28, 36)


def compute_dungeon_lighting(torch_boost: float = 0.0) -> dict:
    """Ambient lighting for indoor/dungeon levels; optional torchlight lift."""
    boost = max(0.0, min(1.0, float(torch_boost)))
    base = DEFAULT_DUNGEON_TINT
    warm_torch = (255, 224, 175)
    tint = _lerp_rgb(base, (255, 255, 255), boost * 0.75)
    tint = _lerp_rgb(tint, warm_torch, boost * 0.25)
    scene_light = 0.78 + 0.22 * boost
    return {
        "daylight": 0.0,
        "scene_light": scene_light,
        "tint": tint,
        "sun_visible": False,
        "sun_alpha": 0.0,
    }
