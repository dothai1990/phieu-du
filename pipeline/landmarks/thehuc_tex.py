"""Procedural textures for Cau The Huc and Dac Nguyet Lau (numpy only; run inside Blender, saved with bpy).
Colours are sampled from the Commons reference photos (docs/research/thehuc.md); no photo pixels are used.
Cached in data/raw/textures/landmarks/thehuc/ (bump VER to regenerate)."""
import math, os
import numpy as np
import bpy
from bl_common import ROOT
from thaprua_tex import fbm, smooth, lerp

OUT = os.path.join(ROOT, "data", "raw", "textures", "landmarks", "thehuc")
VER = "v9"  # v9 (2026-12-18): glyph scale fix + padded raster box (no wrap lines) (Blender FONT mesh is ~1/3 em) + lighter embolden; text panels at 520-720 px/m

RED = np.array([0.74, 0.10, 0.07], np.float32)       # vermilion paint (sRGB)
RED_DARK = np.array([0.55, 0.09, 0.08], np.float32)
PRIMER = np.array([0.36, 0.24, 0.20], np.float32)     # bare/primed wood under chipped paint
GREY = np.array([0.52, 0.52, 0.52], np.float32)       # gate stucco
BLUE = np.array([0.50, 0.77, 0.84], np.float32)       # gate relief panels


def save(arr, name, jpeg=True, q=92):
    """arr float (h, w, 3|4) sRGB 0..1, row 0 = bottom. Atomic write."""
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "%s_%s.%s" % (name, VER, "jpg" if jpeg else "png"))
    h, w, c = arr.shape
    img = bpy.data.images.new("tmp_" + name, w, h, alpha=(c == 4))
    img.colorspace_settings.name = "sRGB"
    rgba = np.ones((h, w, 4), np.float32)
    rgba[..., :c] = np.clip(arr, 0, 1)
    img.pixels.foreach_set(rgba.ravel())
    sc = bpy.context.scene
    sc.render.image_settings.file_format = "JPEG" if jpeg else "PNG"
    if jpeg:
        sc.render.image_settings.quality = q
    tmp = path[:-4] + ".tmp" + path[-4:]
    img.filepath_raw = tmp
    img.file_format = "JPEG" if jpeg else "PNG"
    img.save()
    bpy.data.images.remove(img)
    os.replace(tmp, path)
    return path


def cached(name, jpeg=True):
    p = os.path.join(OUT, "%s_%s.%s" % (name, VER, "jpg" if jpeg else "png"))
    return p if os.path.exists(p) else None


# ---------------------------------------------------------------- drawing helpers (canvas coords in pixels, row 0 = bottom)
def stroke(img, pts, w, col, alpha=1.0):
    """Anti-aliased thick polyline on img (h, w, 3)."""
    h, wd = img.shape[:2]
    for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
        r = int(w) + 2
        xa, xb = max(0, int(min(x0, x1)) - r), min(wd, int(max(x0, x1)) + r + 1)
        ya, yb = max(0, int(min(y0, y1)) - r), min(h, int(max(y0, y1)) + r + 1)
        if xb <= xa or yb <= ya:
            continue
        Y, X = np.mgrid[ya:yb, xa:xb].astype(np.float32)
        dx, dy = x1 - x0, y1 - y0
        L2 = dx * dx + dy * dy + 1e-9
        t = np.clip(((X - x0) * dx + (Y - y0) * dy) / L2, 0, 1)
        d = np.hypot(X - (x0 + t * dx), Y - (y0 + t * dy))
        a = np.clip((w / 2 - d) + 0.5, 0, 1) * alpha
        img[ya:yb, xa:xb] = img[ya:yb, xa:xb] * (1 - a[..., None]) + np.array(col, np.float32) * a[..., None]


def ellipse(img, cx, cy, rx, ry, col, alpha=1.0, rot=0.0):
    h, wd = img.shape[:2]
    r = int(max(rx, ry)) + 2
    xa, xb, ya, yb = max(0, int(cx) - r), min(wd, int(cx) + r), max(0, int(cy) - r), min(h, int(cy) + r)
    Y, X = np.mgrid[ya:yb, xa:xb].astype(np.float32)
    c, s = math.cos(rot), math.sin(rot)
    u, v = (X - cx) * c + (Y - cy) * s, -(X - cx) * s + (Y - cy) * c
    d = np.sqrt((u / rx) ** 2 + (v / ry) ** 2)
    a = np.clip((1 - d) * min(rx, ry) + 0.5, 0, 1) * alpha
    img[ya:yb, xa:xb] = img[ya:yb, xa:xb] * (1 - a[..., None]) + np.array(col, np.float32) * a[..., None]


def bezier(p0, p1, p2, p3, n=16):
    t = np.linspace(0, 1, n)[:, None]
    P = [np.array(p, np.float32) for p in (p0, p1, p2, p3)]
    return list((1 - t) ** 3 * P[0] + 3 * (1 - t) ** 2 * t * P[1] + 3 * (1 - t) * t ** 2 * P[2] + t ** 3 * P[3])


_FONT = None
_GL = {}
GLYPH_K = 3.0   # Blender converts this woff2 at ~1/3 of its em: one character at size 1.0 spans only ~0.31 units


def _glyph_tris(ch):
    """Filled outline triangles of one character from the CJK font bundled with Blender (Noto Sans CJK, SIL OFL 1.1; baked into
    textures only, the font file is not shipped). Coordinates in em units, y up."""
    if ch in _GL:
        return _GL[ch]
    global _FONT
    if _FONT is None:
        _FONT = bpy.data.fonts.load(os.path.join(bpy.utils.system_resource("DATAFILES"), "fonts", "Noto Sans CJK Regular.woff2"))
    cu = bpy.data.curves.new("g_" + ch, "FONT")
    cu.body, cu.font, cu.size = ch, _FONT, 1.0
    ob = bpy.data.objects.new("g_" + ch, cu)
    bpy.context.scene.collection.objects.link(ob)
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    me.calc_loop_triangles()
    V = np.array([(v.co.x, v.co.y) for v in me.vertices], np.float32)
    tr = np.array([t.vertices[:] for t in me.loop_triangles], np.int32)
    bpy.data.objects.remove(ob)
    bpy.data.curves.remove(cu)
    bpy.data.meshes.remove(me)
    tris = V[tr] if len(tr) else np.zeros((0, 3, 2), np.float32)
    c = (tris.reshape(-1, 2).min(0) + tris.reshape(-1, 2).max(0)) / 2 if len(tris) else np.zeros(2, np.float32)
    _GL[ch] = (tris - c) * GLYPH_K
    return _GL[ch]


def draw_char(img, ch, cx, cy, size, col, alpha=1.0, ss=3, bold=0.018):
    """Rasterise one real character centred at (cx, cy) px, `size` px per em (supersampled, anti-aliased)."""
    tris = _glyph_tris(ch) * size
    if not len(tris):
        return
    h, w = img.shape[:2]
    pad = int(bold * size) + 3                                           # room for the embolden shift (np.roll wraps around the box)
    x0, y0 = int(math.floor(cx + tris[..., 0].min())) - pad, int(math.floor(cy + tris[..., 1].min())) - pad
    x1, y1 = int(math.ceil(cx + tris[..., 0].max())) + pad, int(math.ceil(cy + tris[..., 1].max())) + pad
    x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, w), min(y1, h)
    if x1 <= x0 or y1 <= y0:
        return
    Hs, Ws = (y1 - y0) * ss, (x1 - x0) * ss
    m = np.zeros((Hs, Ws), bool)
    for t in tris:
        P = (t + (cx - x0, cy - y0)) * ss
        bx0, bx1 = int(max(P[:, 0].min(), 0)), int(min(P[:, 0].max() + 1, Ws))
        by0, by1 = int(max(P[:, 1].min(), 0)), int(min(P[:, 1].max() + 1, Hs))
        if bx1 <= bx0 or by1 <= by0:
            continue
        Y, X = np.mgrid[by0:by1, bx0:bx1].astype(np.float32) + 0.5
        d = (P[1, 1] - P[2, 1]) * (P[0, 0] - P[2, 0]) + (P[2, 0] - P[1, 0]) * (P[0, 1] - P[2, 1])
        if abs(d) < 1e-9:
            continue
        l1 = ((P[1, 1] - P[2, 1]) * (X - P[2, 0]) + (P[2, 0] - P[1, 0]) * (Y - P[2, 1])) / d
        l2 = ((P[2, 1] - P[0, 1]) * (X - P[2, 0]) + (P[0, 0] - P[2, 0]) * (Y - P[2, 1])) / d
        l3 = 1 - l1 - l2
        m[by0:by1, bx0:bx1] |= (l1 >= -0.01) & (l2 >= -0.01) & (l3 >= -0.01)
    k = max(1, int(bold * size * ss))                                    # the Regular weight is thin at this size: embolden
    m = m | np.roll(m, k, 0) | np.roll(m, k, 1) | np.roll(np.roll(m, k, 0), k, 1)
    a = m.reshape(y1 - y0, ss, x1 - x0, ss).mean((1, 3)).astype(np.float32) * alpha
    img[y0:y1, x0:x1] = img[y0:y1, x0:x1] * (1 - a[..., None]) + np.array(col, np.float32) * a[..., None]


def text_h(img, chars, cx, cy, size, pitch, col, alpha=1.0):
    """Characters left to right, centred on (cx, cy)."""
    n = len(chars)
    for i, ch in enumerate(chars):
        draw_char(img, ch, cx + (i - (n - 1) / 2) * pitch, cy, size, col, alpha)


def text_v(img, chars, cx, cy, size, pitch, col, alpha=1.0):
    """Characters top to bottom, centred on (cx, cy)."""
    n = len(chars)
    for i, ch in enumerate(chars):
        draw_char(img, ch, cx, cy - (i - (n - 1) / 2) * pitch, size, col, alpha)


# ---------------------------------------------------------------- tiling materials
def red_paint(name="red_paint", size=1024, seed=11):
    """Vermilion paint over wood: sun-faded patches, chipped paint showing primer, drips of dirt."""
    p = cached(name)
    if p:
        return p
    rng = np.random.default_rng(seed)
    h = w = size
    lo, mid, hi = fbm(h, w, 3.0, rng), fbm(h, w, 2.0, rng), fbm(h, w, 1.0, rng)
    col = RED[None, None, :] * (1 + 0.05 * lo + 0.04 * mid + 0.025 * hi)[..., None]
    fade = smooth(fbm(h, w, 3.4, rng), 0.3, 1.4)                      # sun-bleached orange-ish patches
    col = lerp(col, np.broadcast_to(np.array([0.86, 0.30, 0.20], np.float32), col.shape), 0.22 * fade)
    grain = fbm(h, w, 0.6, rng, sx=4.0, sy=0.15)                      # faint long grain
    col *= (1 + 0.035 * grain)[..., None]
    chip = fbm(h, w, 2.6, rng)
    m = smooth(chip, 1.45, 1.9)
    col = lerp(col, np.broadcast_to(PRIMER, col.shape) * (1 + 0.15 * hi[..., None]), 0.85 * m)
    scr = smooth(fbm(h, w, 1.8, rng, sx=3.0, sy=0.2), 2.1, 2.7)      # thin scratches along the grain
    col = lerp(col, np.broadcast_to(PRIMER, col.shape), 0.6 * scr)
    dirt = smooth(fbm(h, w, 2.8, rng, sx=0.25, sy=2.5), 0.6, 1.8)    # vertical dirty streaks
    col = lerp(col, np.broadcast_to(RED_DARK, col.shape), 0.35 * dirt)
    return save(col, name)


def deck_planks(name="deck", W=3.2, Lm=4.0, ppm=200, seed=5):
    """Lengthwise weathered planks 3.2 m wide x 4 m long (u across the deck, v along). Tan where walked, darker grey near the rails."""
    p = cached(name)
    if p:
        return p
    rng = np.random.default_rng(seed)
    w, h = int(W * ppm), int(Lm * ppm)
    xs = (np.arange(w, dtype=np.float32) + 0.5) / ppm
    zs = (np.arange(h, dtype=np.float32) + 0.5) / ppm
    X, Z = np.meshgrid(xs, zs)
    nb = int(round(W / 0.145))
    bw = W / nb
    bi = np.minimum((X / bw).astype(int), nb - 1)
    fx = (X / bw) - bi
    tone = rng.uniform(-1, 1, nb).astype(np.float32)
    # butt joints: each board has its own break positions along its length
    brk = np.zeros((nb, 6), np.float32)
    for i in range(nb):
        brk[i] = np.sort(rng.uniform(0, Lm, 6))
    seg = np.zeros((h, w), np.float32)
    jn = np.zeros((h, w), np.float32)
    rows = zs[:, None]
    for i in range(nb):
        cols = bi[0] == i
        cnt = (rows >= brk[i][None, :]).sum(1)
        segv = (np.sin(cnt * 12.9 + i * 78.2) * 0.5).astype(np.float32)
        seg[:, cols] = segv[:, None]
        dist = np.min(np.abs(rows - brk[i][None, :]), 1)
        jn[:, cols] = np.exp(-(dist / 0.006) ** 2)[:, None]
    base = np.array([0.54, 0.45, 0.38], np.float32)
    grey = np.array([0.38, 0.34, 0.32], np.float32)
    mid, hi = fbm(h, w, 2.2, rng), fbm(h, w, 1.0, rng)
    grain = fbm(h, w, 1.0, rng, sx=0.12, sy=3.0)
    centre = np.exp(-(((X - W / 2) / (W * 0.38)) ** 2))               # worn lighter in the middle
    col = lerp(np.broadcast_to(grey, (h, w, 3)).copy(), np.broadcast_to(base, (h, w, 3)).copy(), 0.35 + 0.65 * centre)
    col = col * (1 + 0.10 * tone[bi] + 0.06 * seg + 0.05 * mid + 0.04 * hi + 0.05 * grain)[..., None]
    gap = np.clip(1 - np.minimum(fx, 1 - fx) / 0.04, 0, 1)            # dark seam between boards
    col = col * (1 - 0.65 * gap)[..., None]
    col = col * (1 - 0.55 * jn)[..., None]
    nail = np.zeros((h, w), np.float32)                               # nail heads along the joists every 0.5 m
    for k in range(int(Lm / 0.5)):
        yy = int((k * 0.5 + 0.25) * ppm)
        nail[max(0, yy - 1):yy + 2, :] = np.where((fx > 0.42) & (fx < 0.58), 1.0, 0.0)[0][None, :]
    col = col * (1 - 0.35 * nail)[..., None]
    return save(col, name)


def post_foot(name="post_foot", size=512, seed=21):
    """Grey concrete sleeve at the waterline. Tile 6 m on v: z=-1.8..-0.15 covers v 0.70..0.975; waterline z=-0.6 is v=0.90."""
    p = cached(name)
    if p:
        return p
    rng = np.random.default_rng(seed)
    h, w = size * 2, size
    zs = ((np.arange(h, dtype=np.float32) + 0.5) / h) * 6.0 % 6.0 - 6.0 * ((np.arange(h) / h) > 0.7)   # v -> z (wraps negative)
    zs = ((np.arange(h, dtype=np.float32) + 0.5) / h) * 6.0
    zs = np.where(zs > 4.0, zs - 6.0, zs)                              # z in -1.8..4.2
    Z = np.repeat(zs[:, None], w, 1)
    lo, hi = fbm(h, w, 2.4, rng), fbm(h, w, 1.1, rng)
    base = np.array([0.80, 0.77, 0.70], np.float32)
    col = base[None, None, :] * (1 + 0.06 * lo + 0.04 * hi)[..., None]
    wet = smooth(-(Z + 0.6), -0.15, 0.35) + 0.6 * smooth(-(Z + 0.15), -0.5, -0.1)   # darker under and just above water
    wet = np.clip(wet, 0, 1)
    col = lerp(col, np.broadcast_to(np.array([0.30, 0.34, 0.26], np.float32), col.shape), 0.75 * wet * smooth(lo, -1.0, 0.5))
    line = np.exp(-(((Z + 0.62) / 0.05) ** 2))                         # slime line at the water
    col = lerp(col, np.broadcast_to(np.array([0.22, 0.28, 0.14], np.float32), col.shape), 0.7 * line[..., None][..., 0])
    return save(col, name)


def stucco(name="stucco_grey", size=1024, seed=31):
    """Weathered grey cement render for the gates (tile 2.5 m)."""
    p = cached(name)
    if p:
        return p
    rng = np.random.default_rng(seed)
    h = w = size
    lo, mid, hi = fbm(h, w, 3.0, rng), fbm(h, w, 2.0, rng), fbm(h, w, 1.0, rng)
    col = GREY[None, None, :] * (1 + 0.05 * lo + 0.04 * mid + 0.03 * hi)[..., None]
    soot = smooth(fbm(h, w, 2.8, rng, sx=0.3, sy=2.5), 0.5, 1.8)
    col = lerp(col, np.broadcast_to(np.array([0.34, 0.35, 0.33], np.float32), col.shape), 0.45 * soot)
    moss = smooth(fbm(h, w, 2.4, rng), 1.2, 2.0)
    col = lerp(col, np.broadcast_to(np.array([0.30, 0.38, 0.26], np.float32), col.shape), 0.5 * moss)
    pit = smooth(fbm(h, w, 0.8, rng), 1.6, 2.4)
    col *= (1 - 0.18 * pit)[..., None]
    return save(col, name)


def tile_floor(name="brick_floor", size=512, seed=41):
    """Old red-brown brick/tile paving for the gate floor (tile 2 m)."""
    p = cached(name)
    if p:
        return p
    rng = np.random.default_rng(seed)
    h = w = size
    n = 8
    Y, X = np.mgrid[0:h, 0:w].astype(np.float32)
    bi, bj = (X / (w / n)).astype(int), (Y / (h / n)).astype(int)
    fx, fy = X / (w / n) - bi, Y / (h / n) - bj
    tone = rng.uniform(-1, 1, (n, n)).astype(np.float32)[bj % n, bi % n]
    col = np.array([0.52, 0.34, 0.27], np.float32)[None, None, :] * (1 + 0.12 * tone + 0.05 * fbm(h, w, 1.6, rng))[..., None]
    seam = np.clip(1 - np.minimum(np.minimum(fx, 1 - fx), np.minimum(fy, 1 - fy)) / 0.06, 0, 1)
    col = lerp(col, np.broadcast_to(np.array([0.30, 0.27, 0.24], np.float32), col.shape), 0.8 * seam)
    return save(col, name)


# ---------------------------------------------------------------- single-use panels
def phoenix_panel(name="gate_upper", W=2.9, H=2.0, ppm=190, seed=51):
    """Light-blue upper panel of Dac Nguyet Lau: two phoenixes either side of the round window, green waves, white couplet boards at both ends.
    The round window is cut in the geometry (centre at W/2, H/2)."""
    p = cached(name)
    if p:
        return p
    rng = np.random.default_rng(seed)
    w, h = int(W * ppm), int(H * ppm)
    img = np.ones((h, w, 3), np.float32) * BLUE[None, None, :] * (1 + 0.05 * fbm(h, w, 2.4, rng))[..., None]
    img *= (1 - 0.12 * smooth(fbm(h, w, 3.0, rng, sx=0.3, sy=2.0), 0.5, 1.8))[..., None]
    deep, gold, teal = (0.16, 0.30, 0.72), (0.90, 0.62, 0.25), (0.15, 0.45, 0.38)
    for side in (-1, 1):
        cx = w / 2 + side * W * 0.27 * ppm
        base = 0.20 * h
        ellipse(img, cx, base + 0.40 * h, 0.10 * w * 0.5, 0.15 * h, deep, rot=side * 0.5)             # body
        ellipse(img, cx - side * 0.012 * w, base + 0.54 * h, 0.035 * w, 0.045 * h, gold)               # head
        for k in range(5):                                                                              # wing fan
            a = 0.2 + 0.25 * k
            stroke(img, bezier((cx, base + 0.42 * h), (cx + side * 0.05 * w, base + (0.55 + 0.04 * k) * h),
                               (cx + side * 0.10 * w, base + (0.70 + 0.03 * k) * h), (cx + side * (0.12 + 0.01 * k) * w, base + (0.80 - 0.02 * k) * h)), 5 - k * 0.5, deep if k % 2 else gold)
        for k in range(4):                                                                              # tail plumes
            stroke(img, bezier((cx, base + 0.30 * h), (cx - side * 0.04 * w, base + 0.08 * h),
                               (cx - side * 0.09 * w, base + (0.22 + 0.04 * k) * h), (cx - side * (0.12 + 0.015 * k) * w, base + (0.02 + 0.05 * k) * h)), 4.5 - k * 0.6, deep if k % 2 == 0 else teal)
    for x in np.linspace(0.18 * w, 0.82 * w, 4):                                                       # waves
        stroke(img, bezier((x - 40, 0.1 * h), (x - 15, 0.2 * h), (x + 15, 0.0), (x + 40, 0.1 * h)), 4, teal)
    img = up2(img)                                                                                      # painted detail stays soft; the couplet text below is drawn at 2x
    W2, H2, ppm2 = w * 2, h * 2, ppm * 2
    for xb in (0.045 * W * ppm2, W2 - 0.045 * W * ppm2):                                               # couplet boards
        img[int(0.08 * H2):int(0.92 * H2), int(xb - 0.05 * W * ppm2 * 0.9):int(xb + 0.05 * W * ppm2 * 0.9)] = 0.93
        text_v(img, "宛在水中央" if xb < W2 / 2 else "不厭湖上月", xb, H2 / 2, 0.075 * W * ppm2 * 0.9, 0.17 * H * ppm2, (0.05, 0.05, 0.05))
    return save(img, name)


def up2(img):
    """2x bilinear-ish upsample (numpy only): doubles the pixel grid, then a light 3x3 blur to hide the steps."""
    u = np.repeat(np.repeat(img, 2, 0), 2, 1)
    k = (u + np.roll(u, 1, 0) + np.roll(u, -1, 0) + np.roll(u, 1, 1) + np.roll(u, -1, 1)) / 5.0
    return (u * 0.5 + k * 0.5).astype(np.float32)


def relief_panel(name, kind, W=1.8, H=1.5, ppm=170, seed=61):
    """Blue wing-wall relief: turtle + lotus on waves (kind 'turtle') or a qilin on waves ('qilin')."""
    p = cached(name)
    if p:
        return p
    rng = np.random.default_rng(seed)
    w, h = int(W * ppm), int(H * ppm)
    img = np.ones((h, w, 3), np.float32) * np.array([0.40, 0.72, 0.84], np.float32) * (1 + 0.05 * fbm(h, w, 2.4, rng))[..., None]
    wave = (0.10, 0.30, 0.66)
    for r in range(4):
        y = 0.04 * h + r * 0.065 * h
        for x in np.arange(-10, w + 30, 34):
            stroke(img, bezier((x, y), (x + 8, y + 22), (x + 26, y + 22), (x + 34, y)), 4, wave if r % 2 == 0 else (0.85, 0.92, 0.95))
    if kind == "turtle":
        ellipse(img, 0.50 * w, 0.36 * h, 0.16 * w, 0.09 * h, (0.28, 0.30, 0.26))                      # shell
        ellipse(img, 0.50 * w, 0.37 * h, 0.12 * w, 0.06 * h, (0.62, 0.64, 0.58))
        ellipse(img, 0.69 * w, 0.40 * h, 0.04 * w, 0.03 * h, (0.28, 0.30, 0.26))
        for sx in (0.30, 0.65):
            stroke(img, bezier((sx * w, 0.34 * h), (sx * w - 10, 0.55 * h), (sx * w + 10, 0.70 * h), (sx * w, 0.88 * h)), 3, (0.2, 0.5, 0.25))
            ellipse(img, sx * w, 0.88 * h, 0.06 * w, 0.03 * h, (0.95, 0.75, 0.80), rot=0.3)             # lotus
    else:
        ellipse(img, 0.50 * w, 0.46 * h, 0.17 * w, 0.10 * h, (0.90, 0.58, 0.20))                      # body
        ellipse(img, 0.67 * w, 0.62 * h, 0.07 * w, 0.07 * h, (0.92, 0.50, 0.12))                       # head
        for lx in (0.38, 0.45, 0.58, 0.64):
            stroke(img, [(lx * w, 0.40 * h), (lx * w + rng.uniform(-8, 8), 0.20 * h)], 6, (0.90, 0.58, 0.20))
        stroke(img, bezier((0.33 * w, 0.50 * h), (0.22 * w, 0.62 * h), (0.20 * w, 0.40 * h), (0.14 * w, 0.58 * h)), 7, (0.92, 0.50, 0.12))
    img *= (1 - 0.10 * smooth(fbm(h, w, 3.0, rng, sx=0.3, sy=2.0), 0.5, 1.8))[..., None]
    return save(img, name)


def couplet(name, text, W=0.42, H=2.0, ppm=600, seed=71):
    """White board, black real characters top to bottom."""
    p = cached(name)
    if p:
        return p
    rng = np.random.default_rng(seed)
    w, h = int(W * ppm), int(H * ppm)
    img = np.ones((h, w, 3), np.float32) * 0.92 * (1 + 0.03 * fbm(h, w, 2.4, rng))[..., None]
    text_v(img, text, w / 2, h / 2, w * 0.78, h * 0.97 / len(text), (0.05, 0.05, 0.05))
    return save(img, name)


def plaque(name, text, W=1.0, H=0.4, ppm=560, seed=81, bg=(0.50, 0.08, 0.07), fg=(0.92, 0.72, 0.28), size=0.62, spread=None):
    """Name board: real characters left to right (spread = fraction of the width used by the row)."""
    p = cached(name)
    if p:
        return p
    rng = np.random.default_rng(seed)
    w, h = int(W * ppm), int(H * ppm)
    img = np.ones((h, w, 3), np.float32) * np.array(bg, np.float32) * (1 + 0.05 * fbm(h, w, 2.4, rng))[..., None]
    pitch = (spread or 0.9) * w / len(text)
    text_h(img, text, w / 2, h / 2, h * size, pitch, fg)
    return save(img, name)


def roof_tile(name="gate_tile", size=512, seed=91):
    """Dark grey weathered clay pan-tile roof (tile 1.4 m): tile rows, lighter ridges, moss and soot patches."""
    p = cached(name)
    if p:
        return p
    rng = np.random.default_rng(seed)
    h = w = size
    Y, X = np.mgrid[0:h, 0:w].astype(np.float32)
    nrow, ncol = 9, 12
    fy = (Y / (h / nrow)) % 1.0
    fx = (X / (w / ncol) + 0.5 * ((Y / (h / nrow)).astype(int) % 2)) % 1.0
    ridge = 0.5 + 0.5 * np.cos(2 * math.pi * fx)
    low, hi = fbm(h, w, 2.4, rng), fbm(h, w, 1.0, rng)
    col = np.array([0.30, 0.29, 0.29], np.float32)[None, None, :] * (1 + 0.10 * low + 0.06 * hi + 0.12 * (ridge - 0.5))[..., None]
    col *= (1 - 0.55 * smooth(fy, 0.82, 1.0))[..., None]                       # shadow under each course
    moss = smooth(fbm(h, w, 2.6, rng), 0.9, 1.8)
    col = lerp(col, np.broadcast_to(np.array([0.27, 0.31, 0.22], np.float32), col.shape), 0.5 * moss)
    ter = smooth(fbm(h, w, 2.2, rng), 1.5, 2.2)
    col = lerp(col, np.broadcast_to(np.array([0.42, 0.28, 0.22], np.float32), col.shape), 0.35 * ter)   # a few fresher terracotta tiles
    return save(col, name)
