"""Procedural aged lime-plaster textures for Thap Rua (numpy only; run inside Blender, saved with bpy).
Colours are sampled from the Commons reference photos (docs/research/thaprua.md); no photo pixels are used.
Textures are cached in data/raw/textures/landmarks/thaprua/ (bump VER to regenerate)."""
import math, os
import numpy as np
import bpy
from bl_common import ROOT

OUT = os.path.join(ROOT, "data", "raw", "textures", "landmarks", "thaprua")
VER = "v3"
PPM = 230           # texture pixels per metre on wall faces

BASE = np.array([0.63, 0.61, 0.565], np.float32)     # light warm grey lime plaster (sRGB)
OCHRE = np.array([0.76, 0.69, 0.55], np.float32)
DARK = np.array([0.20, 0.205, 0.17], np.float32)       # soot / algae streak
MOSS = np.array([0.30, 0.34, 0.24], np.float32)
PEEL = np.array([0.50, 0.465, 0.425], np.float32)      # exposed old lime under flaked paint
WASH = np.array([0.83, 0.81, 0.75], np.float32)        # remaining whitewash


def fbm(h, w, beta, rng, sx=1.0, sy=1.0):
    """Periodic 1/f^beta noise, zero mean unit std. sx/sy > 1 stretch features along that axis' inverse (streaks)."""
    n = rng.standard_normal((h, w)).astype(np.float32)
    F = np.fft.rfft2(n)
    fy = np.fft.fftfreq(h)[:, None] * sy
    fx = np.fft.rfftfreq(w)[None, :] * sx
    f = np.sqrt(fx ** 2 + fy ** 2)
    f[0, 0] = 1.0
    F *= f ** (-beta / 2.0)
    F[0, 0] = 0
    a = np.fft.irfft2(F, s=(h, w)).astype(np.float32)
    return (a - a.mean()) / (a.std() + 1e-9)


def smooth(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return a + (b - a) * t[..., None]


def save(arr, name, jpeg=True, q=86):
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
    else:
        sc.render.image_settings.color_mode = "RGBA"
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


def arch_apex(a):
    cx, w, z0, hr = a
    return z0 + hr + 0.866 * w


def face_texture(name, W, H, seed, arches=(), panels=(), top_dirt=0.8, damp=0.5, windows=(), medal=None, plaque=None, bright=1.0):
    """Wall face texture covering exactly W x H metres (x right, z up); everything painted at its real position."""
    p = cached(name)
    if p:
        return p
    h, w = int(round(H * PPM)), int(round(W * PPM))
    rng = np.random.default_rng(seed)
    xs = (np.arange(w, dtype=np.float32) + 0.5) / PPM
    zs = (np.arange(h, dtype=np.float32) + 0.5) / PPM
    X, Z = np.meshgrid(xs, zs)
    low, mid, hi = fbm(h, w, 3.2, rng), fbm(h, w, 2.2, rng), fbm(h, w, 1.1, rng)
    lum = 1 + 0.07 * low + 0.04 * mid + 0.03 * hi
    col = BASE[None, None, :] * lum[..., None] * bright
    warm = smooth(fbm(h, w, 3.4, rng), -0.2, 1.2)
    col = lerp(col, OCHRE[None, None, :] * lum[..., None], 0.45 * warm)
    # flaked paint / exposed lime patches
    pm = fbm(h, w, 2.8, rng)
    col = lerp(col, np.broadcast_to(PEEL, col.shape) * (1 + 0.06 * hi[..., None]), 0.75 * smooth(pm, 1.15, 1.7))
    col = lerp(col, np.broadcast_to(WASH, col.shape), 0.6 * smooth(-pm, 1.3, 1.9))
    # dark streaks running down
    S = np.zeros((h, w), np.float32)

    def streak(x0, z0, wd, ln, st):
        i0, i1 = max(0, int((x0 - 3 * wd) * PPM)), min(w, int((x0 + 3 * wd) * PPM) + 1)
        j1, j0 = min(h, int(z0 * PPM)), max(0, int((z0 - ln * 3.0) * PPM))
        if i1 <= i0 or j1 <= j0:
            return
        prof = np.exp(-(((xs[i0:i1] - x0) / wd) ** 2))[None, :]
        dec = np.exp(-(z0 - zs[j0:j1]) / ln)[:, None]
        S[j0:j1, i0:i1] = np.maximum(S[j0:j1, i0:i1], st * prof * dec)

    for _ in range(int(W * 20)):                                   # from the cornice above
        streak(rng.uniform(0, W), H, rng.uniform(0.012, 0.045), rng.uniform(0.25, 1.5) * (0.5 + top_dirt), rng.uniform(0.45, 1.0) * top_dirt)
    for (x0, x1, zp) in panels:                                    # water running off the recess lip
        for _ in range(int((x1 - x0) * 12)):
            streak(rng.uniform(x0, x1), zp, rng.uniform(0.01, 0.03), rng.uniform(0.15, 0.6), rng.uniform(0.3, 0.7))
    for a in arches:                                               # stains beside the opening and under the sill
        cx, aw, z0, hr = a
        ap = arch_apex(a)
        for side in (-1, 1):
            for _ in range(5):
                streak(cx + side * (aw / 2 + rng.uniform(0.02, 0.13)), ap - rng.uniform(0.05, 0.5), rng.uniform(0.012, 0.04), rng.uniform(0.3, 1.2), rng.uniform(0.35, 0.8))
        for _ in range(int(aw * 14)):
            streak(cx + rng.uniform(-aw / 2, aw / 2), z0 + 0.01, rng.uniform(0.012, 0.035), rng.uniform(0.15, 0.6), rng.uniform(0.35, 0.8))
    vn = fbm(h, w, 2.0, rng, sx=1.0, sy=6.0)                       # breaks streaks into patches
    S = np.clip(S * (0.65 + 0.35 * np.clip(vn, -1.2, 1.6)), 0, 1)
    greenish = smooth(fbm(h, w, 2.6, rng), 0.0, 1.0)
    sc = lerp(np.broadcast_to(DARK, col.shape), np.broadcast_to(MOSS, col.shape), 0.55 * greenish)
    col = lerp(col, sc, np.clip(S * 0.9, 0, 0.88))
    # damp / moss rising from the base, ragged edge
    colprof = np.convolve(rng.standard_normal(w), np.ones(61) / 61, "same").astype(np.float32)
    colprof = colprof / (colprof.std() + 1e-6)
    hd = damp * (0.7 + 0.3 * colprof)[None, :] + 0.15 * mid
    dm = smooth(hd - Z, 0.0, 0.35)
    col = lerp(col, np.broadcast_to(np.array([0.33, 0.35, 0.29], np.float32), col.shape), 0.62 * dm * (0.7 + 0.3 * greenish))
    col *= (1 - 0.38 * smooth(fbm(h, w, 3.0, rng), -0.2, 1.4) * (0.4 + 0.6 * np.clip(top_dirt, 0, 1)))[..., None]   # grime blotches
    # shadow band right under the cornice, grime near the ground line
    col *= (1 - 0.22 * np.exp(-(H - Z) / 0.10))[..., None]
    col *= (1 - 0.18 * np.exp(-Z / 0.07))[..., None]
    # painted details
    for (cx, z0, ww, hh) in windows:
        m = (np.abs(X - cx) < ww / 2) & (Z > z0) & (Z < z0 + hh)
        fr = (np.abs(X - cx) < ww / 2 + 0.05) & (Z > z0 - 0.04) & (Z < z0 + hh + 0.07)
        col[fr] *= 1.06
        col[m] = np.array([0.075, 0.07, 0.065], np.float32) * (1 + 0.3 * hi[m][:, None])
    if medal:
        cx, cz, r = medal
        d = np.hypot(X - cx, Z - cz)
        ring = np.exp(-((d - r) / 0.025) ** 2)
        col *= (1 - 0.35 * ring)[..., None]
        col = lerp(col, np.broadcast_to(np.array([0.5, 0.48, 0.44], np.float32), col.shape), 0.5 * (d < r - 0.03))
    if plaque:
        x0, x1, z0, z1 = plaque
        inn = (X > x0) & (X < x1) & (Z > z0) & (Z < z1)
        bd = inn & ((X < x0 + 0.04) | (X > x1 - 0.04) | (Z < z0 + 0.04) | (Z > z1 - 0.04))
        col[inn] = col[inn] * 0.75 + WASH * 0.25
        col[bd] *= 0.55
    col += (hi * 0.012)[..., None]
    return save(np.clip(col, 0, 1), name)


def plain_texture(name, seed, size=1024, tint=1.0, streak=0.6):
    """Tileable weathered plaster (cornices, parapet, plinth, interior), vertical grime streaks."""
    p = cached(name)
    if p:
        return p
    rng = np.random.default_rng(seed)
    h = w = size
    low, mid, hi = fbm(h, w, 3.0, rng), fbm(h, w, 2.1, rng), fbm(h, w, 1.1, rng)
    col = BASE[None, None, :] * tint * (1 + 0.07 * low + 0.045 * mid + 0.03 * hi)[..., None]
    col = lerp(col, OCHRE[None, None, :] * np.ones_like(col), 0.4 * smooth(fbm(h, w, 3.4, rng), -0.2, 1.2))
    vs = fbm(h, w, 2.2, rng, sx=5.0, sy=0.6)
    g = smooth(vs, 0.6, 1.9) * streak
    col = lerp(col, np.broadcast_to(DARK * 1.2, col.shape), 0.8 * g)
    col = lerp(col, np.broadcast_to(PEEL, col.shape), 0.5 * smooth(fbm(h, w, 2.8, rng), 1.2, 1.8))
    return save(np.clip(col, 0, 1), name)


def reed_texture(name, seed, tall=True):
    """RGBA card of grass/reed blades (yellow-green with dry tips); bottom row = ground."""
    p = cached(name, jpeg=False)
    if p:
        return p
    rng = np.random.default_rng(seed)
    n = 256
    img = np.zeros((n, n, 4), np.float32)
    for _ in range(46 if tall else 70):
        x0 = rng.uniform(0.08, 0.92) * n
        ht = rng.uniform(0.55, 0.98) * n if tall else rng.uniform(0.3, 0.7) * n
        lean = rng.uniform(-0.28, 0.28) * ht
        bend = rng.uniform(-0.2, 0.2) * ht
        wd = rng.uniform(2.2, 4.8)
        c0 = np.array([0.30, 0.42, 0.14]) * rng.uniform(0.8, 1.15)
        c1 = np.array([0.62, 0.58, 0.28]) if rng.random() < 0.7 else np.array([0.45, 0.6, 0.2])
        for t in np.linspace(0, 1, int(ht)):
            x = x0 + lean * t + bend * t * t
            y = t * ht
            r = wd * (1 - t) ** 0.8 + 0.35
            c = c0 * (1 - t) + c1 * t
            xi0, xi1 = int(max(0, x - r)), int(min(n, x + r + 1))
            yi = int(y)
            if yi >= n or xi1 <= xi0:
                continue
            img[yi, xi0:xi1, :3] = c
            img[yi, xi0:xi1, 3] = 1.0
            if yi + 1 < n:
                img[yi + 1, xi0:xi1, :3] = c
                img[yi + 1, xi0:xi1, 3] = 1.0
    return save(img, name, jpeg=False)
