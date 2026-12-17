import pygame
import random
import math


def create_hills_texture():
    """Crystalline slate-gray mountain rock with per-pixel 3D relief (256x256 SRCALPHA).

    The ridge silhouette is unchanged. The rock face is now lit from a true
    geological heightfield instead of flat triangles: per-pixel surface normals
    give broad form shading across whole buttresses plus crisp micro-relief,
    a saturating mass profile makes flanks steepen toward the crests, crevice
    ambient occlusion, elevation-banded strata, directional cast shadows, and
    crest rim light sell the illusion that the hills extend in depth.
    """
    tex_size = 256
    surf = pygame.Surface((tex_size, tex_size), pygame.SRCALPHA)
    surf.fill((0, 0, 0, 0))
    rng = random.Random(91)

    # 1. Craggy, multi-stepped silhouette with two prominent spires near the top
    # Left (x=0) and right (x=256) share y=112 for seamless horizontal tiling
    ridge_pts = [
        (0, 112),
        (12, 102),
        (24, 106),
        (38, 86),
        (48, 92),
        (64, 66),
        (74, 72),
        (90, 34),     # Secondary spire
        (102, 54),
        (114, 48),
        (124, 62),
        (136, 30),
        (148, 10),    # Primary spire near top of cell
        (160, 38),
        (172, 34),
        (184, 58),
        (196, 52),
        (212, 78),
        (224, 74),
        (240, 98),
        (256, 112),
    ]

    def ridge_y_at(x: float) -> float:
        x = max(0.0, min(float(tex_size), x))
        for i in range(len(ridge_pts) - 1):
            x0, y0 = ridge_pts[i]
            x1, y1 = ridge_pts[i + 1]
            if x0 <= x <= x1:
                if x1 == x0:
                    return float(y0)
                t = (x - x0) / (x1 - x0)
                return y0 + t * (y1 - y0)
        return float(ridge_pts[-1][1])

    # 2. Heightfield: same crest layout, but the base rock mass now uses a
    # saturating profile (steep right under the crest, gentle foot slopes) so
    # the terrain reads as volume instead of a constant-slope slab. Spine
    # distances wrap around the tile edge so the heightfield tiles seamlessly.
    spines = [
        (90.0, 56.0, 28.0, 44.0),     # Secondary spire main ridge
        (90.0, 118.0, 15.0, 34.0),    # Secondary spire inner spur
        (148.0, 132.0, 38.0, 54.0),   # Primary spire central arete
        (148.0, 194.0, 24.0, 44.0),   # Primary spire right buttress
        (64.0, 24.0, 18.0, 38.0),     # Left shoulder ridge
        (212.0, 236.0, 17.0, 38.0),   # Right shoulder ridge
    ]

    p1, p2, p3, p4 = (rng.uniform(0, math.tau) for _ in range(4))

    def sample_elevation(px: float, py: float) -> tuple[float, float]:
        """Return (z_height, ridge_factor 0..1) for normals, AO and strata."""
        ry = ridge_y_at(px)
        depth = max(0.0, py - ry)

        # Saturating mass: fast rise near the crest, flattening toward the base
        z = 46.0 * (1.0 - math.exp(-depth / 58.0))
        ridge_accum = 0.0

        for sx_top, sx_bot, strength, width in spines:
            t = max(0.0, min(1.0, (py - 10.0) / (tex_size - 10.0)))
            sx = sx_top + (sx_bot - sx_top) * t
            dist = abs(px - sx)
            dist = min(dist, tex_size - dist)  # wrap for seamless tiling
            if dist < width:
                falloff = (1.0 - dist / width) ** 1.45
                z += strength * falloff
                ridge_accum = max(ridge_accum, falloff)

        # Sharp crystalline ridge-crease field (unchanged recipe)
        u = px * math.tau / tex_size
        v = py * math.tau / tex_size
        crease1 = 1.0 - abs(math.sin(u * 3.0 + v * 1.5 + p1))
        crease2 = 1.0 - abs(math.sin(u * 5.0 - v * 3.0 + p2))
        crease3 = 1.0 - abs(math.sin(u * 8.0 + v * 6.0 + p3))
        micro = math.sin(u * 13.0 - v * 11.0 + p4)

        z += (crease1 ** 1.7) * 14.0 + (crease2 ** 1.8) * 8.5 + (crease3 ** 2.0) * 4.0 + micro * 2.2
        ridge_factor = min(1.0, ridge_accum * 0.65 + (crease1 ** 2) * 0.35)
        return z, ridge_factor

    # 3. Precompute the height grid with a 1-px apron for central differences.
    # The apron is 12 px wide so the cast-shadow march never leaves the grid.
    pad = 12
    gw = tex_size + 2 * pad
    H: list[list[float]] = [[0.0] * gw for _ in range(gw)]
    RF: list[list[float]] = [[0.0] * gw for _ in range(gw)]
    for gy in range(gw):
        py = gy - pad
        for gx in range(gw):
            z, rf = sample_elevation(gx - pad, py)
            H[gy][gx] = z
            RF[gy][gx] = rf

    # Smoothed copy of the heightfield (two 3x3 box passes): drives broad
    # whole-buttress form shading and crevice ambient occlusion
    def _box_blur(field: list[list[float]]) -> list[list[float]]:
        out = [[0.0] * gw for _ in range(gw)]
        for yy in range(gw):
            row = field[yy]
            up = field[max(0, yy - 1)]
            dn = field[min(gw - 1, yy + 1)]
            for xx in range(gw):
                xl = max(0, xx - 1)
                xr = min(gw - 1, xx + 1)
                out[yy][xx] = (
                    row[xl] + row[xr] + up[xx] * 2 + dn[xx] * 2 + row[xx] * 4
                    + up[xl] + up[xr] + dn[xl] + dn[xr]
                ) / 16.0
        return out

    HS = _box_blur(_box_blur(H))

    # 4. Per-pixel lighting: top-left key light, broad form + crisp detail
    lx, ly, lz = -0.58, -0.44, 0.68
    base_rgb = (112, 118, 128)
    detail_scale = 2.4   # bump strength of crisp micro-relief normals
    form_scale = 2.0     # bump strength of broad buttress normals
    ray_slope = 0.5      # elevation of the shadow-marching light ray
    shadow_scale = 0.05
    shadow_max = 0.13
    shadow_thresh = 2.5

    for x in range(tex_size):
        ry = ridge_y_at(x)
        y0 = min(tex_size - 1, max(0, math.ceil(ry)))
        for y in range(y0, tex_size):
            gx, gy = x + pad, y + pad
            hL, hR = H[gy][gx - 1], H[gy][gx + 1]
            hU, hD = H[gy - 1][gx], H[gy + 1][gx]
            sL, sR = HS[gy][gx - 1], HS[gy][gx + 1]
            sU, sD = HS[gy - 1][gx], HS[gy + 1][gx]

            # Crisp detail normal from central differences of the heightfield
            nx = (hL - hR) * 0.5 * detail_scale
            ny = (hU - hD) * 0.5 * detail_scale
            il = 1.0 / math.sqrt(nx * nx + ny * ny + 1.0)
            ndotl = max(0.0, (nx * lx + ny * ly + lz) * il)

            # Broad form normal from the smoothed field: whole spurs and
            # buttresses shade as coherent 3D masses
            fx = (sL - sR) * 0.5 * form_scale
            fy = (sU - sD) * 0.5 * form_scale
            fl = 1.0 / math.sqrt(fx * fx + fy * fy + 1.0)
            sdot = max(0.0, (fx * lx + fy * ly + lz) * fl)

            # Crevice ambient occlusion (blur dips below H in pits, rises on crests)
            occ = HS[gy][gx] - H[gy][gx]
            ao = 0.92 - min(0.16, max(0.0, occ) * 0.045) + RF[gy][gx] * 0.08
            if occ < 0.0:
                ao += min(0.05, -occ * 0.02)

            z = H[gy][gx]

            # Sedimentary strata bands wrapped around the 3D form
            strata = math.sin(z * 0.45 + 1.7 * math.sin(z * 0.11)) * 0.028
            alt_lift = (1.0 - y / tex_size) * 0.04
            facet_jitter = rng.uniform(-0.02, 0.02)

            # Directional cast shadow: march up-left toward the light; rock
            # towering above the ray (and still inside the silhouette) darkens
            # the lee side of every crest
            sh = 0.0
            for d in (3, 6, 10):
                sx_, sy_ = gx - d, gy - d
                if sx_ < 0 or sy_ < 0:
                    break
                if (sy_ - pad) < ridge_y_at(sx_ - pad):
                    break  # ray left the rock mass into open sky
                sh = max(sh, H[sy_][sx_] - (z + d * ray_slope))
            shadow = min(shadow_max, max(0.0, sh - shadow_thresh) * shadow_scale)

            lum = (
                0.48
                + 0.24 * (sdot ** 0.9)
                + 0.32 * (ndotl ** 0.75)
                + alt_lift
                + strata
                + facet_jitter
            ) * ao
            lum *= 1.0 - shadow

            col = (
                max(40, min(202, int(base_rgb[0] * lum))),
                max(44, min(208, int(base_rgb[1] * lum))),
                max(50, min(220, int(base_rgb[2] * lum))),
            )
            surf.set_at((x, y), (*col, 255))

    # 5. Crisp sunlit rim along the crest silhouette (sky is already transparent)
    for x in range(tex_size):
        ry = int(round(ridge_y_at(x)))
        for dy, boost in ((0, 26), (1, 12)):
            yy = ry + dy
            if 0 <= yy < tex_size:
                pr, pg, pb, pa = surf.get_at((x, yy))
                if pa > 0:
                    surf.set_at(
                        (x, yy),
                        (min(225, pr + boost), min(229, pg + boost), min(238, pb + boost), 255),
                    )

    # 6. Directional stone striations & fine mineral grain (unchanged)
    for _ in range(420):
        x = rng.randint(2, tex_size - 6)
        y = rng.randint(14, tex_size - 4)
        pr, pg, pb, pa = surf.get_at((x, y))
        if pa < 220:
            continue
        d = rng.randint(-11, 10)
        length = rng.randint(2, 4)
        dy_dir = rng.choice((-1, 1))
        for step in range(length):
            sx = x + step
            sy = y + step * dy_dir
            if 0 <= sx < tex_size and 0 <= sy < tex_size:
                sr, sg, sb, sa = surf.get_at((sx, sy))
                if sa > 220:
                    surf.set_at(
                        (sx, sy),
                        (
                            max(38, min(215, sr + d)),
                            max(42, min(220, sg + d)),
                            max(48, min(230, sb + d)),
                            255,
                        ),
                    )

    for _ in range(1600):
        x = rng.randrange(tex_size)
        y = rng.randrange(tex_size)
        pr, pg, pb, pa = surf.get_at((x, y))
        if pa > 220:
            d = rng.randint(-7, 7)
            surf.set_at(
                (x, y),
                (
                    max(38, min(215, pr + d)),
                    max(42, min(220, pg + d)),
                    max(48, min(230, pb + d)),
                    255,
                ),
            )

    return surf
