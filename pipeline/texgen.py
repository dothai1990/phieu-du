"""Procedural textures for the Hanoi-street look (SPEC D15). Runs inside Blender (numpy + bpy; no PIL).

Outputs in data/work/tex/ (all CC0-derived or fully procedural):
  wallwin_a/b_{diff,nor}.jpg  far-city wall tile = 2 bays x 2 floors (6.0 m x 6.6 m): windows, shutters, AC, balconies, grime
  wallbay_{diff,nor}.jpg      detail-zone wall tile = 1 bay x 1 floor (u 0..1 across the bay, v per 3.3 m): plaster + water streaks/moss/peeling
  roofcl_{diff,nor}.jpg       flat roof tile (16 m): concrete + tanks, tin patches, stair boxes, solar heaters, stains
  rooftin2_diff.jpg           rusty tin roof
  detail_atlas.png + atlas.json   sprite atlas (signs with Vietnamese words, shutters, gates, shop interiors, windows, cages, AC, plants,
                                  laundry, awnings, tin, tanks, white block for plain vertex-coloured geometry)
Why textures: far buildings stay 2 triangles per wall; grime and window detail are baked, not modelled.
"""
import json, math, os
import numpy as np
import bpy

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
TEX = os.path.join(ROOT, "data", "work", "tex")
FONT = os.path.join(os.path.dirname(bpy.app.binary_path), bpy.app.version_string.rsplit(".", 1)[0], "datafiles", "fonts", "Inter.woff2")  # OFL font shipped with Blender


# ------------------------------------------------------------------ numpy helpers
def upsample(g, h, w):
    gh, gw = g.shape
    ys = np.linspace(0, gh, h, endpoint=False); xs = np.linspace(0, gw, w, endpoint=False)
    y0 = np.floor(ys).astype(int); x0 = np.floor(xs).astype(int)
    fy = (ys - y0)[:, None]; fx = (xs - x0)[None, :]
    fy = fy * fy * (3 - 2 * fy); fx = fx * fx * (3 - 2 * fx)
    y1 = (y0 + 1) % gh; x1 = (x0 + 1) % gw
    a = g[y0][:, x0]; b = g[y0][:, x1]; c = g[y1][:, x0]; d = g[y1][:, x1]
    return ((a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy).astype(np.float32)


def fbm(rng, h, w, cells=(4, 8, 16, 32), wts=(1, .5, .25, .12), ky=1, kx=1):
    out = np.zeros((h, w), np.float32)
    for c, wt in zip(cells, wts):
        out += wt * upsample(rng.random((max(2, c * ky), max(2, c * kx))).astype(np.float32), h, w)
    return out / sum(wts)


class Cv:
    """RGBA float canvas, y down, straight alpha; optional height plane hz for normal maps."""
    def __init__(s, w, h, rgba=(0, 0, 0, 0), hz=False):
        s.w, s.h = w, h
        s.a = np.empty((h, w, 4), np.float32); s.a[:] = rgba
        s.hz = np.zeros((h, w), np.float32) if hz else None

    def over(s, x0, y0, mask, col, hgt=None):
        h, w = mask.shape
        X0, Y0 = max(x0, 0), max(y0, 0); X1, Y1 = min(x0 + w, s.w), min(y0 + h, s.h)
        if X1 <= X0 or Y1 <= Y0:
            return
        m = mask[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0, None].astype(np.float32); d = s.a[Y0:Y1, X0:X1]
        col = np.asarray(col, np.float32)
        if col.ndim == 3:
            col = col[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0]
        oa = m + d[..., 3:4] * (1 - m)
        d[..., :3] = (col * m + d[..., :3] * d[..., 3:4] * (1 - m)) / np.maximum(oa, 1e-6)
        d[..., 3:4] = oa
        if hgt is not None and s.hz is not None:
            hz = s.hz[Y0:Y1, X0:X1]; mm = m[..., 0]
            hz[:] = hz * (1 - mm) + hgt * mm

    def rect(s, x0, y0, x1, y1, col, a=1.0, hgt=None):
        x0, y0, x1, y1 = int(x0), int(y0), int(x1), int(y1)
        if x1 > x0 and y1 > y0:
            s.over(x0, y0, np.full((y1 - y0, x1 - x0), a, np.float32), col, hgt)

    def ell(s, cx, cy, rx, ry, col, a=1.0, hgt=None):
        x0, y0 = int(cx - rx) - 1, int(cy - ry) - 1
        xs = np.arange(x0, int(cx + rx) + 2)[None, :]; ys = np.arange(y0, int(cy + ry) + 2)[:, None]
        m = (((xs - cx) / max(rx, .5)) ** 2 + ((ys - cy) / max(ry, .5)) ** 2 <= 1.0) * a
        s.over(x0, y0, m, col, hgt)

    def line(s, ax, ay, bx, by, wd, col, a=1.0, hgt=None):
        pad = int(wd) + 2
        x0, y0 = int(min(ax, bx)) - pad, int(min(ay, by)) - pad; x1, y1 = int(max(ax, bx)) + pad, int(max(ay, by)) + pad
        xs = np.arange(x0, x1)[None, :]; ys = np.arange(y0, y1)[:, None]
        dx, dy = bx - ax, by - ay; L2 = max(dx * dx + dy * dy, 1e-6)
        t = np.clip(((xs - ax) * dx + (ys - ay) * dy) / L2, 0, 1)
        d = np.hypot(xs - (ax + t * dx), ys - (ay + t * dy))
        s.over(x0, y0, (d <= wd / 2) * a, col, hgt)

    def dark(s, x0, y0, mask, amount, tint=(1, 1, 1)):
        h, w = mask.shape
        X0, Y0 = max(x0, 0), max(y0, 0); X1, Y1 = min(x0 + w, s.w), min(y0 + h, s.h)
        if X1 <= X0 or Y1 <= Y0:
            return
        m = mask[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0, None] * amount
        d = s.a[Y0:Y1, X0:X1, :3]
        d[:] = d * (1 - m) + d * np.asarray(tint, np.float32) * m


def streak(cv, x, y0, length, width, amt, rng, tint=(.55, .5, .42)):
    """Vertical water streak hanging from (x, y0): dark, fading downwards, ragged edge."""
    length, width = int(length), max(2, int(width))
    ys = np.arange(length)[:, None]; xs = np.arange(-width * 2, width * 2)[None, :]
    prof = np.exp(-(xs / (width * (0.6 + 0.8 * ys / max(length, 1)))) ** 2) * np.clip(1 - ys / length, 0, 1) ** 0.8
    prof = prof * (0.6 + 0.4 * rng.random((length, 1)))
    cv.dark(int(x) - width * 2, int(y0), prof.astype(np.float32), amt, tint)


def normal_from_height(hz, strength=4.0):
    gy, gx = np.gradient(hz)
    n = np.stack([-gx * strength, gy * strength, np.ones_like(hz)], axis=-1)   # +Y up in the image (rows go down)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return n * 0.5 + 0.5


# ------------------------------------------------------------------ IO via bpy
def to_image(arr, name, alpha):
    h, w = arr.shape[:2]
    arr = np.asarray(arr, np.float32)
    if arr.shape[2] == 3:
        arr = np.concatenate([arr, np.ones((h, w, 1), np.float32)], axis=2)
    im = bpy.data.images.new(name, w, h, alpha=alpha)
    im.alpha_mode = "STRAIGHT"
    im.pixels.foreach_set(np.clip(arr[::-1], 0, 1).reshape(-1))
    return im


def save(arr, path, fmt="JPEG", alpha=False):
    im = to_image(arr, os.path.basename(path), alpha)
    im.file_format = fmt
    tmp = path + ".tmp" + os.path.splitext(path)[1]
    im.filepath_raw = tmp
    im.save()
    os.replace(tmp, path)
    bpy.data.images.remove(im)


def load(path):
    im = bpy.data.images.load(path)
    a = np.empty(len(im.pixels), np.float32); im.pixels.foreach_get(a)
    w, h = im.size
    a = a.reshape(h, w, 4)[::-1]
    bpy.data.images.remove(im)
    return a


def resize(a, h, w):
    """Nearest/bilinear-ish resize through index sampling (only used for integer-ish ratios)."""
    ys = (np.arange(h) * a.shape[0] / h).astype(int); xs = (np.arange(w) * a.shape[1] / w).astype(int)
    return a[ys][:, xs]


# ------------------------------------------------------------------ wall tiles
GLASS_TOP, GLASS_BOT = np.array([.20, .27, .33]), np.array([.36, .42, .47])
FRAMES = [(.93, .93, .9), (.8, .8, .78), (.45, .3, .2), (.25, .25, .27), (.9, .88, .8)]
SHUT = [(.32, .5, .33), (.42, .55, .42), (.45, .3, .2), (.55, .62, .68), (.72, .72, .68), (.28, .38, .3)]
CURT = [(.9, .75, .78), (.9, .85, .65), (.85, .88, .9), (.75, .85, .8), (.95, .9, .9)]


def window_cell(cv, ox, oy, kind, rng, S=512):
    """One bay x floor cell (S px square: 3.0 m wide, 3.3 m tall) at (ox, oy); floor slab at the bottom edge."""
    wx0 = ox + int(S * (0.30 + rng.uniform(-.04, .02))); wx1 = ox + int(S * (0.70 + rng.uniform(-.02, .04)))
    wy0 = oy + int(S * 0.27); wy1 = oy + int(S * 0.73)
    fr = FRAMES[rng.integers(len(FRAMES))]
    sill = wy1
    if kind == "blank":
        if rng.random() < .5:
            cv.rect(wx0 + 40, wy0 + 40, wx1 - 40, wy0 + 60, (.4, .4, .38), hgt=-.4)
        return None
    if kind == "balcony":
        dx0, dx1 = ox + int(S * .36), ox + int(S * .64); dy0 = oy + int(S * .12)
        cv.rect(dx0 - 9, dy0 - 9, dx1 + 9, oy + S - 40, fr, hgt=.3)
        cv.rect(dx0, dy0, dx1, oy + S - 40, (.12, .14, .16), hgt=-1.0)
        cv.rect(dx0 + 6, dy0 + 6, dx1 - 6, dy0 + 150, GLASS_TOP * 1.1, hgt=-1.0)
        cv.rect(ox + 36, oy + S - 40, ox + S - 36, oy + S - 22, (.74, .74, .7), hgt=1.2)       # slab edge
        rc = [(.15, .15, .16), (.9, .9, .88), (.3, .4, .32), (.45, .3, .15)][rng.integers(4)]
        for x in range(ox + 40, ox + S - 36, 16):
            cv.rect(x, oy + S - 150, x + 4, oy + S - 40, rc, hgt=.6)
        cv.rect(ox + 36, oy + S - 156, ox + S - 36, oy + S - 146, rc, hgt=.8)
        for _ in range(rng.integers(0, 4)):
            px = ox + int(rng.uniform(60, S - 60)); cv.ell(px, oy + S - 70, 20, 26, (.16, .4 + rng.random() * .2, .15), hgt=.8)
        sill = oy + S - 40
    else:
        lit = kind == "lit"
        cv.rect(wx0 - 9, wy0 - 9, wx1 + 9, wy1 + 9, fr, hgt=.4)
        if kind == "shutter":
            sc = SHUT[rng.integers(len(SHUT))]
            mid = (wx0 + wx1) // 2
            open_l = rng.random() < .25
            for (a, b) in ((wx0, mid - 2), (mid + 2, wx1)):
                if open_l and a == wx0:
                    cv.rect(a, wy0, b, wy1, (.1, .1, .12), hgt=-1.2); continue
                cv.rect(a, wy0, b, wy1, sc, hgt=-.2)
                for y in range(wy0 + 6, wy1 - 4, 10):
                    cv.rect(a + 4, y, b - 4, y + 3, tuple(np.array(sc) * .65), hgt=-.6)
                    cv.rect(a + 4, y + 3, b - 4, y + 5, tuple(np.minimum(np.array(sc) * 1.25, 1)), hgt=-.1)
        else:
            top = np.array([.95, .85, .6]) * 0.95 if lit else GLASS_TOP
            bot = np.array([1.0, .93, .7]) if lit else GLASS_BOT
            h = wy1 - wy0
            grad = (top[None, None, :] * (1 - np.linspace(0, 1, h)[:, None, None]) + bot[None, None, :] * np.linspace(0, 1, h)[:, None, None]) * np.ones((1, wx1 - wx0, 1))
            cv.over(wx0, wy0, np.ones((h, wx1 - wx0), np.float32), grad.astype(np.float32), hgt=-1.0)
            cv.rect((wx0 + wx1) // 2 - 3, wy0, (wx0 + wx1) // 2 + 3, wy1, fr, hgt=.2)
            cv.rect(wx0, wy0 + h // 3, wx1, wy0 + h // 3 + 4, fr, hgt=.2)
            if not lit:
                cv.line(wx0 + 8, wy1 - 6, wx0 + 60, wy0 + 6, 9, (1, 1, 1), .12)
            if rng.random() < .5:
                cc = CURT[rng.integers(len(CURT))]
                cx0 = wx0 if rng.random() < .5 else (wx0 + wx1) // 2
                cv.rect(cx0 + 3, wy0 + 3, cx0 + (wx1 - wx0) // 2 - 3, wy1 - 3, cc, .85, hgt=-.7)
        if kind == "grille":
            gc = [(.1, .1, .11), (.22, .3, .22), (.4, .12, .1)][rng.integers(3)]
            for x in range(wx0 - 9, wx1 + 10, 22):
                cv.rect(x, wy0 - 9, x + 5, wy1 + 9, gc, hgt=.9)
            for y in (wy0 - 6, (wy0 + wy1) // 2, wy1 + 4):
                cv.rect(wx0 - 9, y, wx1 + 9, y + 5, gc, hgt=.9)
        if kind == "ac":
            ax0 = wx1 + 6 if wx1 + 112 < ox + S else wx0 - 110
            ay0 = wy1 - 36
            body = [(.9, .9, .88), (.82, .82, .78), (.7, .72, .74)][rng.integers(3)]
            cv.rect(ax0 + 4, ay0 + 10, ax0 + 104, ay0 + 72, (0, 0, 0), .35, hgt=0)
            cv.rect(ax0, ay0, ax0 + 100, ay0 + 62, body, hgt=1.4)
            cv.ell(ax0 + 50, ay0 + 31, 24, 24, (.25, .27, .3), hgt=.2)
            cv.ell(ax0 + 50, ay0 + 31, 6, 6, (.6, .6, .6), hgt=.6)
            streak(cv, ax0 + 50, ay0 + 66, rng.integers(60, 140), 8, .35, rng)
    # sill + drip shadow + streaks under the opening
    cv.rect(wx0 - 14, sill + 9, wx1 + 14, sill + 17, (.82, .82, .78), hgt=.9)
    cv.dark(wx0 - 14, sill + 17, np.tile(np.linspace(1, 0, 14)[:, None], (1, wx1 - wx0 + 28)).astype(np.float32), .35)
    for _ in range(rng.integers(5, 10)):
        streak(cv, rng.uniform(wx0 - 6, wx1 + 6), sill + 14, rng.integers(70, 230), rng.integers(4, 11), rng.uniform(.3, .55), rng)
    return (wx0, wy0, wx1, wy1)


def build_wall_tile(name, seed, kinds, base):
    rng = np.random.default_rng(seed)
    S = 1024
    cv = Cv(S, S, (0, 0, 0, 1), hz=True)
    cv.a[..., :3] = base[..., :3]
    # plaster mottling, peeling patches
    mott = fbm(rng, S, S, (3, 6, 12, 24, 48), (1, .8, .6, .4, .3))
    cv.a[..., :3] *= (0.70 + 0.44 * mott)[..., None]
    peel = fbm(rng, S, S, (4, 8, 16), (1, .6, .3))
    pm = np.clip((peel - 0.66) * 7, 0, 1)
    cv.a[..., :3] = cv.a[..., :3] * (1 - pm[..., None] * .55) + pm[..., None] * np.array([.62, .55, .5]) * .55
    cv.hz -= pm * .4
    for cy in range(2):
        for cx in range(2):
            k = kinds[rng.integers(len(kinds))]
            window_cell(cv, cx * 512, cy * 512, k, rng)
            # floor slab band at the cell bottom + drip streaks under it
            by = cy * 512 + 486
            cv.rect(cx * 512, by, cx * 512 + 512, by + 26, (.82, .8, .76), hgt=1.5)
            cv.rect(cx * 512, by + 26, cx * 512 + 512, by + 30, (0, 0, 0), .35, hgt=1.5)
            for _ in range(rng.integers(5, 10)):
                streak(cv, cx * 512 + rng.uniform(5, 507), by + 30, rng.integers(30, 110), rng.integers(3, 9), rng.uniform(.28, .5), rng)
            cv.rect(cx * 512, cy * 512, cx * 512 + 18, cy * 512 + 486, (.86, .84, .8), .5)   # pilaster
            cv.rect(cx * 512 + 494, cy * 512, cx * 512 + 512, cy * 512 + 486, (.86, .84, .8), .5)
    moss = np.clip((fbm(rng, S, S, (5, 10, 20), (1, .6, .4)) - 0.62) * 6, 0, 1) * np.clip(((np.arange(S) % 512) / 512.0 - 0.55) * 3, 0, 1)[:, None]
    cv.a[..., :3] = cv.a[..., :3] * (1 - moss[..., None] * .55) + moss[..., None] * np.array([.16, .22, .12]) * .55
    cv.a[..., :3] *= (0.94 + 0.08 * fbm(rng, S, S, (64,), (1,)))[..., None]
    save(np.clip(cv.a[..., :3], 0, 1), os.path.join(TEX, name + "_diff.jpg"))
    hz = cv.hz + (fbm(rng, S, S, (64, 128), (1, .5)) - .5) * .35
    save(normal_from_height(hz, 5.0), os.path.join(TEX, name + "_nor.jpg"))


def build_bay_tile(base):
    """Plain wall (no openings) with grime. v wraps per 3.3 m floor: floor slab line at v = 0; window sill at v ~ 0.26 (streaks)."""
    rng = np.random.default_rng(21)
    W, H = 512, 512
    cv = Cv(W, H, (0, 0, 0, 1), hz=True)
    cv.a[..., :3] = resize(base[..., :3], H, W)
    cv.a[..., :3] *= (0.68 + 0.44 * fbm(rng, H, W, (3, 6, 12, 24), (1, .8, .6, .4)))[..., None]
    peel = np.clip((fbm(rng, H, W, (3, 6, 12), (1, .6, .3)) - 0.68) * 8, 0, 1)
    peel *= np.clip((np.abs(np.arange(W) / W - .5) * 2 - .45) * 4, 0, 1)[None, :]    # peel mostly near the piers
    cv.a[..., :3] = cv.a[..., :3] * (1 - peel[..., None] * .5) + peel[..., None] * np.array([.6, .52, .46]) * .5
    cv.hz -= peel * .4
    # streaks under the window zone (sill at 26 % of the tile height from the bottom) and from the slab line at the top
    for _ in range(24):
        streak(cv, rng.normal(W * .5, W * .2), H * (1 - .26), rng.integers(90, 220), rng.integers(4, 12), rng.uniform(.3, .55), rng)
    for _ in range(26):
        streak(cv, rng.uniform(4, W - 4), 0, rng.integers(30, 110), rng.integers(3, 8), rng.uniform(.28, .5), rng)
    moss = np.clip((fbm(rng, H, W, (4, 8, 16), (1, .6, .4)) - 0.64) * 6, 0, 1) * np.clip((np.arange(H) / H - .6) * 3, 0, 1)[:, None]
    cv.a[..., :3] = cv.a[..., :3] * (1 - moss[..., None] * .5) + moss[..., None] * np.array([.17, .23, .13]) * .5
    cv.a[:, :, :3][:, :, :] = np.clip(cv.a[:, :, :3], 0, 1)
    cv.a[H // 2 - 20:H // 2 + 20, 4:44, :3] = np.array([.78, .78, .76])         # clean plaster patch for uniform ledge / pier colour
    save(cv.a[..., :3], os.path.join(TEX, "wallbay_diff.jpg"))
    save(normal_from_height(cv.hz + (fbm(rng, H, W, (32, 64), (1, .5)) - .5) * .5, 4.0), os.path.join(TEX, "wallbay_nor.jpg"))


# ------------------------------------------------------------------ roofs
def build_roof_tiles(roof_flat, roof_flat_nor, tin):
    rng = np.random.default_rng(31)
    S = 1024
    cv = Cv(S, S, (0, 0, 0, 1), hz=True)
    cv.a[..., :3] = np.tile(roof_flat[..., :3], (S // roof_flat.shape[0], S // roof_flat.shape[1], 1)) * np.array([.74, .70, .66])   # weathered grey-brown, not snow-white
    cv.a[..., :3] *= (0.75 + 0.4 * fbm(rng, S, S, (3, 6, 12, 24), (1, .7, .5, .3)))[..., None]
    pond = np.clip((fbm(rng, S, S, (3, 6), (1, .5)) - .62) * 6, 0, 1)
    cv.a[..., :3] = cv.a[..., :3] * (1 - pond[..., None] * .5) + pond[..., None] * np.array([.12, .14, .10]) * .5
    for _ in range(6):                                         # tin patches
        w, h = rng.integers(120, 260), rng.integers(80, 170); x, y = rng.integers(0, S - w), rng.integers(0, S - h)
        c = np.array([[.55, .32, .22], [.5, .52, .55], [.62, .42, .3], [.4, .5, .6]][rng.integers(4)])
        cv.rect(x + 6, y + 8, x + w + 6, y + h + 8, (0, 0, 0), .35)
        cv.rect(x, y, x + w, y + h, c, hgt=1.5)
        for xx in range(x, x + w, 9):
            cv.rect(xx, y, xx + 3, y + h, tuple(c * .7), .7, hgt=1.0)
        cv.rect(x, y, x + w, y + 5, tuple(c * 1.2), hgt=1.8)
    for _ in range(5):                                         # stair-head / small boxes
        w, h = rng.integers(70, 140), rng.integers(70, 120); x, y = rng.integers(0, S - w), rng.integers(0, S - h)
        cv.rect(x + 10, y + 10, x + w + 10, y + h + 10, (0, 0, 0), .4)
        cv.rect(x, y, x + w, y + h, (.78, .76, .72), hgt=3)
        cv.rect(x + w // 2 - 12, y + h - 40, x + w // 2 + 12, y + h, (.25, .2, .17), hgt=2.5)
        cv.rect(x, y, x + w, y + 6, (.92, .9, .86), hgt=3.2)
    for _ in range(7):                                         # water tanks (stainless / white / blue plastic)
        r = int(rng.integers(26, 44)); x, y = int(rng.integers(r + 12, S - r - 12)), int(rng.integers(r + 12, S - r - 12))
        c = [(.84, .86, .88), (.86, .86, .84), (.2, .33, .6), (.78, .8, .82)][rng.integers(4)]
        cv.ell(x + 12, y + 14, r, r, (0, 0, 0), .4)
        cv.ell(x, y, r, r, tuple(np.array(c) * .75), hgt=6)
        cv.ell(x - 3, y - 3, r - 6, r - 6, c, hgt=6.5)
        cv.ell(x - 8, y - 9, r // 3, r // 3, (1, 1, 1), .5)
    for _ in range(3):                                         # solar water heaters
        x, y = int(rng.integers(20, S - 120)), int(rng.integers(20, S - 90))
        cv.rect(x + 8, y + 8, x + 108, y + 78, (0, 0, 0), .35)
        cv.rect(x, y, x + 100, y + 70, (.12, .17, .3), hgt=3)
        for xx in range(x + 6, x + 100, 12):
            cv.rect(xx, y + 4, xx + 2, y + 66, (.4, .5, .65), .8)
        cv.rect(x, y - 16, x + 100, y, (.9, .9, .9), hgt=4)
    for _ in range(8):                                         # pots / junk
        x, y = int(rng.integers(10, S - 30)), int(rng.integers(10, S - 30))
        cv.ell(x, y, 12, 12, (.2 + rng.random() * .1, .45, .2), hgt=2)
    cv.a[..., :3] *= (0.95 + 0.08 * fbm(rng, S, S, (64,), (1,)))[..., None]
    nor = np.tile(roof_flat_nor[..., :3], (S // roof_flat_nor.shape[0], S // roof_flat_nor.shape[1], 1))
    hz = normal_from_height(cv.hz, 6.0)
    mixn = hz.copy(); mixn[..., :2] = (hz[..., :2] - .5) + (nor[..., :2] - .5) * .8 + .5
    save(cv.a[..., :3], os.path.join(TEX, "roofcl_diff.jpg"))
    save(mixn, os.path.join(TEX, "roofcl_nor.jpg"))
    t = tin[..., :3] * (0.8 + 0.35 * fbm(rng, tin.shape[0], tin.shape[1], (3, 6, 12, 24), (1, .8, .5, .3)))[..., None]
    rust = np.clip((fbm(rng, tin.shape[0], tin.shape[1], (3, 6, 12), (1, .6, .3)) - .55) * 4, 0, 1)[..., None]
    t = t * (1 - rust * .5) + rust * np.array([.55, .27, .15]) * .5
    save(np.clip(t, 0, 1), os.path.join(TEX, "rooftin2_diff.jpg"))


# ------------------------------------------------------------------ text rendering (Blender text object -> alpha mask)
def render_words(words, w=640, h=128):
    """-> {word: (h,w) alpha mask, top-down}. Glyph outlines of Blender's OFL Inter font -> triangles -> numpy rasteriser
    (2x supersampled). Text fits ~88 % of the width / ~62 % of the height and is emboldened (painted signs)."""
    sc = bpy.context.scene
    font = bpy.data.fonts.load(FONT)
    cu = bpy.data.curves.new("txt", "FONT"); cu.font = font; cu.align_x = "CENTER"; cu.align_y = "CENTER"; cu.size = 1.0
    ob = bpy.data.objects.new("txt", cu); sc.collection.objects.link(ob)
    out = {}
    for wd in words:
        cu.body = wd
        dg = bpy.context.evaluated_depsgraph_get()
        me = ob.evaluated_get(dg).to_mesh()
        me.calc_loop_triangles()
        V = np.array([tuple(v.co)[:2] for v in me.vertices], np.float32)
        T = np.array([t.vertices[:] for t in me.loop_triangles], int)
        x0, y0 = V.min(0); x1, y1 = V.max(0)
        k = min(0.88 * w / (x1 - x0), 0.62 * h / (y1 - y0)) * 2          # supersample 2x
        P = np.empty_like(V); P[:, 0] = (V[:, 0] - (x0 + x1) / 2) * k + w; P[:, 1] = h - (V[:, 1] - (y0 + y1) / 2) * k
        m = np.zeros((2 * h, 2 * w), np.float32)
        for a, b, c in T:
            pa, pb, pc = P[a], P[b], P[c]
            bx0, bx1 = int(min(pa[0], pb[0], pc[0])), int(max(pa[0], pb[0], pc[0])) + 2
            by0, by1 = int(min(pa[1], pb[1], pc[1])), int(max(pa[1], pb[1], pc[1])) + 2
            xs = (np.arange(bx0, bx1) + .5)[None, :]; ys = (np.arange(by0, by1) + .5)[:, None]
            d = (pb[1] - pc[1]) * (pa[0] - pc[0]) + (pc[0] - pb[0]) * (pa[1] - pc[1])
            if abs(d) < 1e-9:
                continue
            l1 = ((pb[1] - pc[1]) * (xs - pc[0]) + (pc[0] - pb[0]) * (ys - pc[1])) / d
            l2 = ((pc[1] - pa[1]) * (xs - pc[0]) + (pa[0] - pc[0]) * (ys - pc[1])) / d
            ins = (l1 >= 0) & (l2 >= 0) & (l1 + l2 <= 1)
            m[by0:by1, bx0:bx1] = np.maximum(m[by0:by1, bx0:bx1], ins)
        a = m.reshape(h, 2, w, 2).mean(axis=(1, 3))
        a = np.maximum.reduce([a, np.roll(a, 1, 0), np.roll(a, -1, 0), np.roll(a, 1, 1), np.roll(a, -1, 1)])
        out[wd] = a
        ob.evaluated_get(dg).to_mesh_clear()
    bpy.data.objects.remove(ob)
    return out


# ------------------------------------------------------------------ sprite atlas
SIGN_WORDS = ["Cà phê", "Tạp hóa", "Bánh mì", "Lưu niệm", "Phở bò", "Quần áo", "Giặt là", "Nhà nghỉ", "Hiệu thuốc", "Cắt tóc",
              "Bún chả", "Trà đá", "Sửa xe", "Điện thoại", "Nhà hàng", "Kem tươi"]
SIGN_BG = [((205, 45, 45), (255, 255, 255)), ((45, 95, 185), (255, 255, 255)), ((235, 195, 40), (40, 30, 20)), ((45, 140, 75), (255, 255, 255)),
           ((245, 245, 240), (190, 40, 40)), ((235, 125, 40), (255, 255, 255)), ((30, 30, 35), (250, 210, 60)), ((160, 40, 120), (255, 255, 255))]


def sprite_sign(txt, i, rng, vertical=False):
    bg, fg = SIGN_BG[(i * 3 + 1) % len(SIGN_BG)]
    w, h = 640, 128
    cv = Cv(w, h, tuple(c / 255 for c in bg) + (1,))
    cv.a[..., :3] *= (0.86 + 0.14 * fbm(rng, h, w, (2, 6, 20), (1, .6, .4)))[..., None]
    fgc = tuple(c / 255 for c in fg)
    cv.rect(6, 6, w - 6, 10, fgc, .9); cv.rect(6, h - 10, w - 6, h - 6, fgc, .9)
    cv.rect(0, 0, 4, h, tuple(np.array(fgc) * .5)); cv.rect(w - 4, 0, w, h, tuple(np.array(fgc) * .5))
    m = txt
    cv.over(0, 0, np.clip(m * 1.0, 0, 1), fgc)
    for _ in range(rng.integers(3, 8)):
        streak(cv, rng.uniform(10, w - 10), 8, rng.integers(20, 70), rng.integers(3, 8), rng.uniform(.15, .35), rng)
    a = cv.a
    if vertical:
        a = resize(np.ascontiguousarray(np.rot90(cv.a, -1)), 384, 96)   # text runs top-to-bottom
    c = Cv(a.shape[1], a.shape[0]); c.a = np.ascontiguousarray(a)
    return c


def sprite_shutter(col, rng):
    w, h = 128, 256
    cv = Cv(w, h, tuple(c / 255 for c in col) + (1,))
    for y in range(0, h - 18, 8):
        cv.rect(0, y, w, y + 3, tuple(np.array(col) / 255 * .72)); cv.rect(0, y + 3, w, y + 5, tuple(np.minimum(np.array(col) / 255 * 1.2, 1)))
    cv.a[..., :3] *= (0.82 + 0.2 * fbm(rng, h, w, (2, 8, 24), (1, .7, .4), ky=2))[..., None]
    for _ in range(5):
        streak(cv, rng.uniform(0, w), 0, rng.integers(60, 200), rng.integers(4, 10), .22, rng)
    cv.rect(0, h - 16, w, h, tuple(np.array(col) / 255 * .6)); cv.rect(w // 2 - 10, h - 11, w // 2 + 10, h - 5, (.1, .1, .1))
    return cv


def sprite_gate(col):
    w = h = 256
    cv = Cv(w, h, (0, 0, 0, 0))
    c = tuple(x / 255 for x in col)
    P = 36
    for k in range(-8, 9):
        cv.line(k * P, 0, k * P + h, h, 5, c); cv.line(k * P + h, 0, k * P, h, 5, c)
    for y in (0, h - 7):
        cv.rect(0, y, w, y + 7, c)
    cv.rect(0, 0, 7, h, c); cv.rect(w - 7, 0, w, h, c)
    cv.a[..., 3] = np.where(cv.a[..., 3] > .4, 1, 0)
    return cv


def sprite_shop(kind, rng):
    w = h = 256
    cv = Cv(w, h, (.13, .12, .12, 1))
    if kind == 1:
        cv.a[..., :3] = (.5, .38, .26)
    cv.rect(0, 0, w, 40, (.9, .85, .6) if kind in (1, 2) else (.75, .8, .85), .9)           # ceiling light
    if kind == 0:                                  # grocery shelves
        for y in (70, 120, 170, 220):
            cv.rect(8, y, w - 8, y + 5, (.7, .7, .68))
            for x in range(14, w - 20, 16):
                cv.rect(x, y - rng.integers(14, 28), x + 11, y, [(.8, .15, .12), (.15, .4, .75), (.9, .8, .2), (.2, .6, .3), (.9, .9, .88)][rng.integers(5)])
    elif kind == 1:                                # café: stools / tables
        for x in (50, 130, 200):
            cv.rect(x, 150, x + 40, 158, (.25, .15, .1)); cv.rect(x + 17, 158, x + 23, 230, (.2, .12, .08))
            cv.ell(x + 20, 140, 9, 9, [(.8, .2, .2), (.2, .4, .8), (.9, .8, .2)][rng.integers(3)])
        cv.rect(20, 60, 236, 100, (.1, .1, .1)); cv.rect(30, 68, 130, 76, (.9, .9, .85)); cv.rect(30, 82, 100, 88, (.9, .7, .3))
    elif kind == 2:                                # clothes
        cv.rect(0, 70, w, 76, (.6, .6, .6))
        for x in range(10, w - 20, 22):
            cv.rect(x, 76, x + 17, 76 + rng.integers(60, 110), [(.8, .2, .3), (.2, .4, .8), (.9, .8, .3), (.9, .9, .9), (.25, .6, .4), (.5, .3, .7)][rng.integers(6)])
    else:                                          # souvenir / hardware: dense small items + lanterns
        for _ in range(60):
            x, y = int(rng.integers(8, w - 24)), int(rng.integers(50, h - 20))
            cv.rect(x, y, x + rng.integers(8, 22), y + rng.integers(8, 26), [(.85, .1, .1), (.95, .8, .1), (.2, .5, .8), (.9, .9, .85), (.3, .6, .3)][rng.integers(5)])
        for x in (40, 120, 200):
            cv.ell(x, 55, 15, 20, (.85, .1, .1))
    cv.rect(0, h - 30, w, h, (.35, .3, .26))
    cv.a[..., :3] *= (0.88 + 0.16 * fbm(rng, h, w, (4, 12), (1, .5)))[..., None]
    cv.rect(w - 6, 0, w, h, (.13, .12, .12)); cv.rect(w - 4, h - 4, w, h, (.13, .12, .12))
    return cv


def sprite_win(kind, rng):
    w, h = 128, 160
    cv = Cv(w, h, (0, 0, 0, 0))
    if kind == "glass":
        cv.rect(0, 0, w, h, (.92, .92, .9)); gh = h - 16
        g = np.linspace(0, 1, gh - 8)[:, None, None]
        cv.over(8, 8, np.ones((gh - 8, w - 16), np.float32), (GLASS_TOP * (1 - g) + GLASS_BOT * g) * np.ones((1, w - 16, 1)))
        cv.rect(w // 2 - 3, 8, w // 2 + 3, gh, (.92, .92, .9))
        cv.rect(8, 8, w // 2 - 3, 70, (.9, .78, .7), .6)
        cv.rect(0, gh, w, h, (.82, .82, .78))
    else:  # louvre shutters
        sc = SHUT[rng.integers(len(SHUT))]; c = np.array(sc)
        cv.rect(0, 0, w, h, tuple(c * .8))
        for (a, b) in ((4, w // 2 - 2), (w // 2 + 2, w - 4)):
            cv.rect(a, 4, b, h - 18, tuple(c))
            for y in range(10, h - 24, 8):
                cv.rect(a + 3, y, b - 3, y + 3, tuple(c * .6)); cv.rect(a + 3, y + 3, b - 3, y + 5, tuple(np.minimum(c * 1.25, 1)))
        cv.rect(0, h - 14, w, h, (.82, .82, .78))
    cv.a[..., :3] *= (0.85 + 0.2 * fbm(rng, h, w, (3, 10), (1, .5)))[..., None]
    return cv


def sprite_cage(col, rng):
    w, h = 128, 192
    cv = Cv(w, h, (0, 0, 0, 0))
    c = tuple(x / 255 for x in col)
    cv.rect(0, 0, w, 8, c); cv.rect(0, h - 8, w, h, c); cv.rect(0, 0, 8, h, c); cv.rect(w - 8, 0, w, h, c)
    for x in range(20, w - 10, 14):
        cv.rect(x, 0, x + 4, h, c)
    for y in (h // 3, 2 * h // 3):
        cv.rect(0, y, w, y + 5, c)
    if rng.random() < .5:                      # scroll motif: two crossing diagonals
        cv.line(8, 8, w - 8, h // 2, 4, c); cv.line(w - 8, 8, 8, h // 2, 4, c)
    cv.a[..., 3] = np.where(cv.a[..., 3] > .4, 1, 0)
    return cv


def sprite_ac(body, rng):
    w, h = 128, 80
    cv = Cv(w, h, tuple(c / 255 for c in body) + (1,))
    cv.rect(0, 0, w, 6, tuple(np.array(body) / 255 * .85))
    cv.ell(70, 42, 30, 30, (.22, .24, .27)); cv.ell(70, 42, 24, 24, (.1, .11, .12))
    for r in (6, 14, 21):
        cv.line(70 - r, 42, 70 + r, 42, 1, (.3, .3, .3)); cv.line(70, 42 - r, 70, 42 + r, 1, (.3, .3, .3))
    for y in range(12, h - 8, 6):
        cv.rect(6, y, 26, y + 2, tuple(np.array(body) / 255 * .6))
    cv.a[..., :3] *= (0.82 + 0.22 * fbm(rng, h, w, (3, 10), (1, .5)))[..., None]
    streak(cv, 64, h - 14, 14, 10, .35, rng)
    cv.rect(w - 6, h - 6, w, h, tuple(np.array(body) / 255 * .9))   # side colour probe
    return cv


def sprite_plant(kind, rng):
    w, h = 128, 128
    cv = Cv(w, h, (0, 0, 0, 0))
    pot = [(.7, .35, .22), (.85, .85, .8), (.3, .35, .45)][kind % 3]
    cv.rect(40, h - 34, w - 40, h, pot); cv.rect(36, h - 38, w - 36, h - 30, tuple(np.minimum(np.array(pot) * 1.15, 1)))
    for _ in range(26):
        x, y = rng.uniform(22, w - 22), rng.uniform(26, h - 40)
        r = rng.uniform(9, 18)
        g = rng.uniform(.3, .6)
        cv.ell(x, y, r, r * .8, (.1 + rng.random() * .12, g, .12 + rng.random() * .1))
    if kind == 1:
        for _ in range(9):
            cv.ell(rng.uniform(25, w - 25), rng.uniform(26, 70), 6, 6, [(.95, .3, .5), (.95, .45, .2), (.95, .9, .3)][rng.integers(3)])
    cv.a[..., 3] = np.where(cv.a[..., 3] > .4, 1, 0)
    return cv


def sprite_vine(rng):
    w, h = 64, 160
    cv = Cv(w, h, (0, 0, 0, 0))
    for i in range(60):
        y = rng.uniform(0, h - 8); x = w / 2 + rng.normal(0, 10 + y * .05)
        cv.ell(x, y, rng.uniform(5, 9), rng.uniform(6, 11), (.1 + rng.random() * .1, .35 + rng.random() * .3, .12))
    for i in range(10):
        cv.ell(rng.uniform(14, w - 14), rng.uniform(10, h - 20), 5, 5, [(.95, .3, .55), (.95, .5, .2)][rng.integers(2)])
    cv.a[..., 3] = np.where(cv.a[..., 3] > .4, 1, 0)
    return cv


def sprite_laundry(rng):
    w, h = 192, 128
    cv = Cv(w, h, (0, 0, 0, 0))
    cv.line(2, 6, w - 2, 10, 2, (.15, .15, .15))
    x = 8
    while x < w - 30:
        c = [(.9, .9, .9), (.8, .25, .3), (.25, .45, .8), (.95, .85, .3), (.3, .65, .45), (.9, .6, .7)][rng.integers(6)]
        kind = rng.integers(3)
        ww = rng.integers(22, 34)
        if kind == 0:   # shirt
            cv.rect(x, 10, x + ww, 10 + rng.integers(40, 56), c); cv.rect(x - 8, 10, x, 24, c); cv.rect(x + ww, 10, x + ww + 8, 24, c)
        elif kind == 1:  # trousers
            hh = rng.integers(55, 78); cv.rect(x, 10, x + ww, 10 + hh, c); cv.rect(x + ww // 2 - 1, 30, x + ww // 2 + 1, 10 + hh, (0, 0, 0), .35)
        else:            # towel
            cv.rect(x, 10, x + ww + 6, 10 + rng.integers(34, 48), c)
        x += ww + 14
    cv.a[..., :3] *= (0.9 + 0.15 * fbm(rng, h, w, (3, 8), (1, .5)))[..., None]
    cv.a[..., 3] = np.where(cv.a[..., 3] > .4, 1, 0)
    return cv


def sprite_awning(c1, c2, rng):
    w, h = 128, 64
    cv = Cv(w, h, (0, 0, 0, 0))
    for k in range(8):
        c = c1 if k % 2 == 0 else c2
        cv.rect(k * 16, 0, k * 16 + 16, h - 10, tuple(x / 255 for x in c))
        cv.ell(k * 16 + 8, h - 10, 8, 9, tuple(x / 255 for x in c))
    cv.a[..., :3] *= (0.84 + 0.2 * fbm(rng, h, w, (3, 8), (1, .5)))[..., None]
    for _ in range(4):
        streak(cv, rng.uniform(4, w - 4), 4, rng.integers(12, 40), rng.integers(2, 5), .3, rng)
    cv.a[..., 3] = np.where(cv.a[..., 3] > .4, 1, 0)
    return cv


def sprite_tin(col, rng):
    w = h = 128
    c = np.array(col) / 255
    cv = Cv(w, h, tuple(c) + (1,))
    for x in range(0, w, 8):
        cv.rect(x, 0, x + 3, h, tuple(c * .7)); cv.rect(x + 3, 0, x + 5, h, tuple(np.minimum(c * 1.2, 1)))
    cv.a[..., :3] *= (0.7 + 0.5 * fbm(rng, h, w, (3, 8, 20), (1, .6, .4)))[..., None]
    rust = np.clip((fbm(rng, h, w, (3, 8), (1, .5)) - .55) * 4, 0, 1)[..., None]
    cv.a[..., :3] = cv.a[..., :3] * (1 - rust * .5) + rust * np.array([.55, .27, .15]) * .5
    return cv


def sprite_tank(rng):
    w = h = 128
    cv = Cv(w, h, (.82, .84, .86, 1))
    x = np.linspace(-1, 1, w)[None, :]
    cv.a[..., :3] *= (0.6 + 0.4 * (1 - np.abs(x) ** 2)).astype(np.float32)[..., None]
    for y in (20, 64, 108):
        cv.rect(0, y, w, y + 4, (.5, .52, .55))
    cv.a[..., :3] *= (0.85 + 0.2 * fbm(rng, h, w, (3, 8), (1, .5)))[..., None]
    return cv


def sprite_solar(rng):
    w = h = 128
    cv = Cv(w, h, (.1, .15, .27, 1))
    for xx in range(6, w, 14):
        cv.rect(xx, 40, xx + 3, h - 4, (.35, .45, .6))
    cv.rect(0, 0, w, 32, (.9, .9, .9)); cv.rect(0, 28, w, 32, (.6, .6, .6))
    cv.rect(0, h - 5, w, h, (.7, .7, .7))
    return cv


def sprite_rail(col):
    w, h = 256, 96
    cv = Cv(w, h, (0, 0, 0, 0))
    c = tuple(x / 255 for x in col)
    cv.rect(0, 0, w, 7, c); cv.rect(0, h - 10, w, h, c); cv.rect(0, 0, 6, h, c); cv.rect(w - 6, 0, w, h, c)
    for x in range(8, w - 8, 12):
        cv.rect(x, 0, x + 4, h, c)
    cv.a[..., 3] = np.where(cv.a[..., 3] > .4, 1, 0)
    return cv


def pack(sprites, size=2048, gut=4):
    """Shelf-pack {name: Cv}; -> (atlas array, {name: [u0, v0, u1, v1, w_px, h_px]}) with v up (glTF-style after the exporter's flip)."""
    order = sorted(sprites.items(), key=lambda kv: -kv[1].h)
    atlas = np.zeros((size, size, 4), np.float32)
    rects = {}
    x = y = rowh = 0
    for name, cv in order:
        if x + cv.w + gut > size:
            x = 0; y += rowh + gut; rowh = 0
        if y + cv.h + gut > size:
            raise RuntimeError("atlas full at " + name)
        a = cv.a.copy()
        a[a[..., 3] < 0.02, :3] = a[a[..., 3] > 0.5, :3].mean(axis=0) if (a[..., 3] > 0.5).any() else .5   # no dark halo in mips
        atlas[y:y + cv.h, x:x + cv.w] = a
        rects[name] = [x / size, 1 - (y + cv.h) / size, (x + cv.w) / size, 1 - y / size, cv.w, cv.h]
        x += cv.w + gut; rowh = max(rowh, cv.h)
    return atlas, rects


def build_atlas():
    rng = np.random.default_rng(77)
    words = render_words(SIGN_WORDS)
    S = {}
    for i, wd in enumerate(SIGN_WORDS):
        S["sign_%d" % i] = sprite_sign(words[wd], i, rng)
    for i, wd in enumerate(["Phở bò", "Cắt tóc", "Nhà nghỉ", "Hiệu thuốc", "Cà phê", "Giặt là"]):
        S["vsign_%d" % i] = sprite_sign(words[wd], i + 2, rng, vertical=True)
    for i, c in enumerate([(150, 150, 148), (205, 200, 185), (80, 140, 85), (125, 85, 60), (110, 130, 160)]):
        S["shutter_%d" % i] = sprite_shutter(c, rng)
    for i, c in enumerate([(30, 30, 32), (40, 90, 55), (120, 60, 40)]):
        S["gate_%d" % i] = sprite_gate(c)
    for k in range(4):
        S["shop_%d" % k] = sprite_shop(k, rng)
    for i, k in enumerate(("glass", "glass", "louvre", "louvre")):
        S["win_%d" % i] = sprite_win(k, rng)
    for i, c in enumerate([(30, 30, 32), (40, 90, 55), (235, 235, 230), (120, 60, 40)]):
        S["cage_%d" % i] = sprite_cage(c, rng)
    for i, c in enumerate([(235, 235, 230), (215, 215, 205), (190, 195, 200), (225, 215, 185)]):
        S["ac_%d" % i] = sprite_ac(c, rng)
    for k in range(3):
        S["plant_%d" % k] = sprite_plant(k, rng)
    S["vine_0"] = sprite_vine(rng)
    for k in range(3):
        S["laundry_%d" % k] = sprite_laundry(rng)
    for i, (c1, c2) in enumerate([((200, 50, 45), (245, 240, 230)), ((40, 100, 170), (245, 240, 230)), ((230, 190, 50), (245, 240, 230)), ((60, 140, 80), (240, 235, 220))]):
        S["awning_%d" % i] = sprite_awning(c1, c2, rng)
    for i, c in enumerate([(150, 155, 160), (190, 130, 90)]):
        S["tin_%d" % i] = sprite_tin(c, rng)
    S["tank_0"] = sprite_tank(rng); S["solar_0"] = sprite_solar(rng)
    for i, c in enumerate([(30, 30, 32), (235, 235, 230), (60, 110, 70)]):
        S["rail_%d" % i] = sprite_rail(c)
    S["white"] = Cv(16, 16, (1, 1, 1, 1))
    atlas, rects = pack(S)
    save(atlas, os.path.join(TEX, "detail_atlas.png"), "PNG", alpha=True)
    tmp = os.path.join(TEX, "atlas.json.tmp")
    json.dump(rects, open(tmp, "w"), indent=0)
    os.replace(tmp, os.path.join(TEX, "atlas.json"))
    return rects


def main():
    os.makedirs(TEX, exist_ok=True)
    base = load(os.path.join(TEX, "wall_a_diff.jpg"))
    build_wall_tile("wallwin_a", 101, ["glass", "glass", "ac", "ac", "lit", "balcony", "grille", "blank"], base)
    build_wall_tile("wallwin_b", 202, ["shutter", "shutter", "shutter", "glass", "balcony", "grille", "ac", "blank"], load(os.path.join(TEX, "wall_c_diff.jpg")))
    build_bay_tile(load(os.path.join(TEX, "wall_b_diff.jpg")))
    build_roof_tiles(load(os.path.join(TEX, "roof_flat_diff.jpg")), load(os.path.join(TEX, "roof_flat_nor.jpg")), load(os.path.join(TEX, "roof_tin_diff.jpg")))
    r = build_atlas()
    print("[texgen] done; atlas sprites", len(r), flush=True)


if __name__ == "__main__":
    main()
