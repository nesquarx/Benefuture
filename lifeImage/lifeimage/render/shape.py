"""Render the event points of an entity headlessly and measure the shape of the image (LI.134).

An image is the entity's fuzzy event points (`levels.event_points`) deposited on a grid over the unit disc and blurred. The blur is tied
to the image's granularity: with N placed domains at the finest level a domain's cell has edge sqrt(pi / N) in unit-disc coordinates, and the
blur sigma is `render.blur_per_granularity` cell edges. A finer image therefore needs a smaller blur, and spots one cell apart stay two peaks.

Shape statistics are measured on the blurred grid, never on pixels compared for equality: sector mass shares, radial centroid and spread,
the effective number of sectors (angular spread, its inverse the angular concentration), the share held by the top sectors.
"""
import math

import numpy as np

from .. import governed as gv

EXTENT = 1.25  # half-width of the grid, as `Basemap.extent`


def granularity(bm):
    """Placed domains at the finest level of the image: fine domains where there are any, else the coarse fields."""
    if bm.fine:
        return len(bm.fine)
    return sum(1 for s in bm.slices.values() if s.ring == "field")


def blur_sigma(n_domains):
    """Blur sigma in unit-disc coordinates for an image of `n_domains` placed domains: governed cell edges of sqrt(pi / N)."""
    return float(gv.governed("render.blur_per_granularity")) * math.sqrt(math.pi / max(1, int(n_domains)))


def _gauss_kernel(sigma_px):
    half = max(1, int(math.ceil(4.0 * sigma_px)))
    k = np.exp(-0.5 * (np.arange(-half, half + 1) / max(sigma_px, 1e-9)) ** 2)
    return k / k.sum()


def blur(grid, sigma_px):
    """Separable Gaussian blur (zero padding) of a 2-D or (h, w, c) array."""
    if sigma_px <= 1e-6:
        return grid.copy()
    k = _gauss_kernel(sigma_px)
    out = grid.astype(float)
    for axis in (0, 1):
        out = np.apply_along_axis(lambda v: np.convolve(v, k, mode="same"), axis, out)
    return out


def deposit(points, size=400, weight=lambda p: 1.0):
    """Sum point intensity onto a (size, size, 3) grid over [-EXTENT, EXTENT]^2; returns the grid (y down is not flipped: row = y)."""
    grid = np.zeros((size, size, 3))
    scale = size / (2.0 * EXTENT)
    for p in points:
        ix = int(round((p["x"] + EXTENT) * scale - 0.5))
        iy = int(round((p["y"] + EXTENT) * scale - 0.5))
        if 0 <= ix < size and 0 <= iy < size:
            w = weight(p)
            for k in range(3):
                grid[iy, ix, k] += w * p["rgb"][k] * p["sat"]
    return grid


def render(points, bm, size=400, sigma=None):
    """Blurred RGB grid of the points and the sigma (unit-disc coordinates) used; `sigma=None` takes the granularity rule."""
    if sigma is None:
        sigma = blur_sigma(granularity(bm))
    scale = size / (2.0 * EXTENT)
    return blur(deposit(points, size), sigma * scale), sigma


def to_png(grid, path):
    from PIL import Image
    peak = float(grid.max()) or 1.0
    img = (255.0 * np.clip(grid / peak, 0, 1) ** 0.6).astype("uint8")
    Image.fromarray(img, "RGB").save(path)


def _sector_table(bm):
    return sorted(((s.id, s.start, s.width) for s in bm.slices.values() if s.ring == "sector"), key=lambda t: t[1])


def sector_of(bm, angle_deg):
    for sid, start, width in _sector_table(bm):
        if (angle_deg - start) % 360.0 < width:
            return sid
    return None


def stats(grid, bm):
    """Shape statistics of a blurred grid: {sector_share, radial_centroid, radial_sd, effective_sectors, top3_share, mass}."""
    h = grid.sum(axis=2)
    n = h.shape[0]
    coords = (np.arange(n) + 0.5) * (2.0 * EXTENT / n) - EXTENT
    xx, yy = np.meshgrid(coords, coords)
    rr = np.hypot(xx, yy)
    ang = np.degrees(np.arctan2(yy, xx)) % 360.0
    inside = rr <= 1.0
    mass = float(h[inside].sum())
    if mass <= 0:
        raise ValueError("empty image")
    share = {}
    for sid, start, width in _sector_table(bm):
        m = inside & (((ang - start) % 360.0) < width)
        share[sid] = float(h[m].sum()) / mass
    centroid = float((h[inside] * rr[inside]).sum()) / mass
    sd = math.sqrt(max(0.0, float((h[inside] * (rr[inside] - centroid) ** 2).sum()) / mass))
    ent = -sum(v * math.log(v) for v in share.values() if v > 0)
    top3 = sum(sorted(share.values(), reverse=True)[:3])
    return {"sector_share": share, "radial_centroid": centroid, "radial_sd": sd,
            "effective_sectors": math.exp(ent), "top3_share": top3, "mass": mass}


def time_radius_rank_correlation(points, events):
    """Spearman correlation between event time and the mean radius of its direct points (radial progression over a life or history)."""
    by = {}
    for p in points:
        if p.get("bleed") == 0:
            by.setdefault(p["ei"], []).append(p["r"])
    pairs = [(events[ei]["d"], sum(rs) / len(rs)) for ei, rs in sorted(by.items())]
    if len(pairs) < 3:
        return 0.0

    def ranks(vals):
        order = sorted(range(len(vals)), key=lambda i: vals[i])
        r = [0.0] * len(vals)
        for pos, i in enumerate(order):
            r[i] = float(pos)
        return r
    a, b = ranks([t for t, _ in pairs]), ranks([r for _, r in pairs])
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    den = math.sqrt(sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b))
    return num / den if den else 0.0
