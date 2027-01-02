import math
import numpy as np
import pygame

TEX_SIZE = 256
TEX_FLAT = TEX_SIZE * TEX_SIZE

SUN_AZIMUTH = math.radians(135)   # fallback world angle of the sun
SUN_HEIGHT = 0.30                  # fallback fraction of sky band height


def surface_to_array(surf: pygame.Surface) -> np.ndarray:
    """Return a (tex_x, tex_y, 3) uint8 array indexed [tx, ty]."""
    return pygame.surfarray.array3d(surf).copy()


def make_sky(
    width: int,
    height: int,
    top=(104, 158, 235),
    bottom=(196, 224, 248),
) -> pygame.Surface:
    sky = pygame.Surface((width, height))
    if height <= 1:
        sky.fill(top)
        return sky

    denom = float(height - 1)
    for y in range(height):
        t = y / denom
        color = (
            int(top[0] + (bottom[0] - top[0]) * t),
            int(top[1] + (bottom[1] - top[1]) * t),
            int(top[2] + (bottom[2] - top[2]) * t),
        )
        sky.fill(color, (0, y, width, 1))
    return sky


def draw_sun(
    surface: pygame.Surface,
    dir_x: float,
    dir_y: float,
    plane_x: float,
    plane_y: float,
    azimuth: float = SUN_AZIMUTH,
    height: float = SUN_HEIGHT,
    alpha: float = 1.0,
) -> None:
    """Draw the sun at a fixed world azimuth and height, fading with alpha."""
    if alpha <= 0.02:
        return

    sun_x = math.cos(azimuth)
    sun_y = math.sin(azimuth)

    det = plane_x * dir_y - dir_x * plane_y
    if abs(det) < 1e-6:
        return
    inv_det = 1.0 / det
    transform_x = inv_det * (dir_y * sun_x - dir_x * sun_y)
    transform_y = inv_det * (-plane_y * sun_x + plane_x * sun_y)

    if transform_y <= 0.1:
        return

    w = surface.get_width()
    sky_band_height = surface.get_height() // 2 + 1

    cx = int((w / 2.0) * (1.0 + transform_x / transform_y))
    clamped_height = max(0.0, min(1.0, height))
    cy = int(sky_band_height * (1.0 - clamped_height))

    if cx < -48 or cx > w + 48:
        return

    a = int(max(0, min(255, round(255.0 * alpha))))
    halo_a = int(a * 0.35)

    sun_surf = pygame.Surface((96, 96), pygame.SRCALPHA)
    pygame.draw.circle(sun_surf, (255, 224, 150, halo_a), (48, 48), 40)
    pygame.draw.circle(sun_surf, (255, 240, 180, a), (48, 48), 26)
    pygame.draw.circle(sun_surf, (255, 250, 215, a), (48, 48), 18)
    surface.blit(sun_surf, (cx - 48, cy - 48))


def _normalize_texture(arr: np.ndarray, tex_size: int = TEX_SIZE) -> np.ndarray:
    arr = np.asarray(arr, dtype=np.uint8)
    if arr.ndim != 3 or arr.shape[2] != 3:
        raise ValueError(f"Expected texture shape (H, W, 3), got {arr.shape}")
    if arr.shape[0] != tex_size or arr.shape[1] != tex_size:
        surf = pygame.surfarray.make_surface(arr)
        surf = pygame.transform.smoothscale(surf, (tex_size, tex_size))
        arr = pygame.surfarray.array3d(surf)
    return arr


def build_floor_luts(map_array: np.ndarray, tex_arrays: dict):
    """Build per-level sampling tables for FloorCaster.

    tex_arrays: {cell_value: texture array OR list of frames (animated)}.
    Returns (kind_lut, stacks).
    """
    if not tex_arrays:
        raise ValueError("tex_arrays must contain at least one texture")

    frames = {
        value: (arrs if isinstance(arrs, list) else [arrs])
        for value, arrs in tex_arrays.items()
    }
    values = sorted(frames)
    kind_of = {v: i for i, v in enumerate(values)}

    kind_lut = np.zeros(map_array.shape, dtype=np.int32)
    for value, kind in kind_of.items():
        kind_lut[map_array == value] = kind

    frame_count = max(len(f) for f in frames.values())
    stacks = []
    for fi in range(frame_count):
        stack = np.empty((len(values), TEX_FLAT, 3), dtype=np.uint8)
        for value, kind in kind_of.items():
            raw = frames[value][fi % len(frames[value])]
            norm = _normalize_texture(raw, TEX_SIZE)
            stack[kind] = norm.reshape(TEX_FLAT, 3)
        stacks.append(stack)
    return kind_lut, stacks


class FloorCaster:
    """Textured floor casting into a low-res band surface."""

    def __init__(self, render_width: int, render_height: int, scale: int = 2):
        self.scale = max(1, int(scale))
        self.band_w = max(1, render_width // self.scale)
        self.horizon = render_height // 2
        self.band_h = max(1, (render_height - self.horizon) // self.scale)

        self.cam_z = float(self.horizon)

        r = np.arange(self.band_h, dtype=np.float32)
        denom = np.maximum(1.0, r * self.scale + 0.5)
        self.row_dist = (self.cam_z / denom).astype(np.float32)

        self.t = np.linspace(0.0, 1.0, self.band_w, dtype=np.float32)
        self.band = pygame.Surface((self.band_w, self.band_h))

        # Reusable scratch buffers for optional depth/lighting shading
        self._fog_scale = np.clip(1.0 / (1.0 + 0.035 * self.row_dist), 0.25, 1.0).astype(
            np.float32
        )

    def draw(
        self,
        pos_x: float,
        pos_y: float,
        dir_x: float,
        dir_y: float,
        plane_x: float,
        plane_y: float,
        kind_lut: np.ndarray,
        lut_stack: np.ndarray,
        light_scale: float = 1.0,
        distance_fog: bool = False,
    ) -> None:
        """Update self.band with the current floor view."""
        rd0x, rd0y = dir_x - plane_x, dir_y - plane_y
        rd1x, rd1y = dir_x + plane_x, dir_y + plane_y

        ix = rd0x + (rd1x - rd0x) * self.t[:, None]
        iy = rd0y + (rd1y - rd0y) * self.t[:, None]

        fx = pos_x + self.row_dist[None, :] * ix
        fy = pos_y + self.row_dist[None, :] * iy

        tx = np.floor(fx * TEX_SIZE).astype(np.int32) & (TEX_SIZE - 1)
        ty = np.floor(fy * TEX_SIZE).astype(np.int32) & (TEX_SIZE - 1)
        flat = tx * TEX_SIZE + ty

        kh, kw = kind_lut.shape
        cx = np.clip(np.floor(fx).astype(np.int32), 0, kw - 1)
        cy = np.clip(np.floor(fy).astype(np.int32), 0, kh - 1)
        kinds = kind_lut[cy, cx]

        pix_rgb = lut_stack[kinds, flat]

        effective_light = max(0.0, min(1.0, float(light_scale)))
        if distance_fog or effective_light < 0.999:
            row_mul = self._fog_scale if distance_fog else np.ones(self.band_h, dtype=np.float32)
            row_mul = (row_mul * effective_light)[None, :, None]
            pix_rgb = np.clip(pix_rgb.astype(np.float32) * row_mul, 0.0, 255.0).astype(
                np.uint8
            )

        pix = pygame.surfarray.pixels3d(self.band)
        pix[...] = pix_rgb
        del pix
