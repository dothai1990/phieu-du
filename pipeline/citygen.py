"""Triangle-soup mesh builder + building / tube-house facade generators. Pure Python (tessellation is injected, see Soup.tess).

Soup = flat per-corner lists (pos, uv, rgba) + one material index per triangle; saved to .npz per output object and
turned into Blender meshes by build_city.py. Coordinates are Blender space (x east, y north, z up), metres.
"""
import math, random
import numpy as np
import roofobs as RO          # observed roof colour of whole buildings (env ROOFCOL, default off)

MATS = ["wall_a", "wall_b", "wall_c", "wall_d", "roof_flat", "roof_tile", "roof_tin", "asphalt", "pavement", "grass",
        "stone", "shutter", "paint", "glass", "water", "leaf", "bark", "wallwin_a", "wallwin_b", "wallbay", "roofcl", "atlas", "bfacade", "broof", "iron", "cloth", "facadeAtlas"]
MI = {m: i for i, m in enumerate(MATS)}
WALLS = ["wall_a", "wall_b", "wall_c", "wall_d"]

# sRGB tints multiplied onto the (light grey) wall tiles: ochre, faded cream, pastel, grey concrete, as on real Hanoi houses
WALL_TINTS = [((236, 200, 120), 5), ((250, 238, 175), 3), ((246, 234, 205), 4), ((190, 190, 186), 3), ((240, 205, 200), 2),
              ((205, 225, 210), 1), ((200, 215, 232), 1), ((218, 152, 120), 1), ((252, 252, 248), 2), ((225, 190, 140), 2)]
SIGN_COLS = [(205, 45, 45), (45, 95, 185), (235, 195, 40), (45, 140, 75), (240, 240, 235), (230, 120, 40), (30, 30, 35)]
FAR_WALLS = ["wallwin_a", "wallwin_b"]


def wchoice(rng, items):
    tot = sum(w for _, w in items); r = rng.random() * tot
    for v, w in items:
        r -= w
        if r <= 0:
            return v
    return items[-1][0]


def shade(c, f):
    return (min(255, int(c[0] * f)), min(255, int(c[1] * f)), min(255, int(c[2] * f)), 255)


class Soup:
    tess = None  # set by build_city: tess(ring_xy, holes=[]) -> (verts[(x,y)], tris[(i,j,k)])

    def __init__(self):
        self.pos, self.uv, self.col, self.mat, self.ex = [], [], [], [], []

    def tri(self, mat, p, uv, col, ex=None):
        """ex = optional 4-float per-vertex extra attribute (bfacade/broof shader data, see bldg.py)."""
        mi = MI[mat]
        self.pos.extend(p); self.uv.extend(uv)
        self.col.extend(col if isinstance(col, list) else [col] * 3)
        self.ex.extend([ex or (0.0, 0.0, 0.0, 0.0)] * 3)
        self.mat.append(mi)

    def tri_hint(self, mat, p, uv, col, hint, ex=None):
        n = ((p[1][1] - p[0][1]) * (p[2][2] - p[0][2]) - (p[1][2] - p[0][2]) * (p[2][1] - p[0][1]),
             (p[1][2] - p[0][2]) * (p[2][0] - p[0][0]) - (p[1][0] - p[0][0]) * (p[2][2] - p[0][2]),
             (p[1][0] - p[0][0]) * (p[2][1] - p[0][1]) - (p[1][1] - p[0][1]) * (p[2][0] - p[0][0]))
        if n[0] * hint[0] + n[1] * hint[1] + n[2] * hint[2] < 0:
            p, uv = [p[0], p[2], p[1]], [uv[0], uv[2], uv[1]]
        self.tri(mat, p, uv, col, ex)

    def quad(self, mat, a, b, c, d, hint=None, uv=None, col=(255, 255, 255, 255), ex=None):
        """Quad a-b-c-d (any winding); flipped so the normal agrees with hint (dx,dy,dz) when given."""
        if hint is not None:
            u = (b[0] - a[0], b[1] - a[1], b[2] - a[2]); v = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
            n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
            if n[0] * hint[0] + n[1] * hint[1] + n[2] * hint[2] < 0:
                a, b, c, d = d, c, b, a
                if uv:
                    uv = [uv[3], uv[2], uv[1], uv[0]]
                if isinstance(col, list):
                    col = [col[3], col[2], col[1], col[0]]
        uv = uv or [(0, 0)] * 4
        cl = col if isinstance(col, list) else [col] * 4
        if len(cl[0]) == 3:
            cl = [(c_[0], c_[1], c_[2], 255) for c_ in cl]
        self.tri(mat, [a, b, c], [uv[0], uv[1], uv[2]], [cl[0], cl[1], cl[2]], ex)
        self.tri(mat, [a, c, d], [uv[0], uv[2], uv[3]], [cl[0], cl[2], cl[3]], ex)

    def polygon(self, mat, ring, z, hint_up=True, uvscale=4.0, col=(255, 255, 255, 255), holes=(), uvoff=(0, 0)):
        verts, tris = Soup.tess(ring, list(holes))
        for i, j, k in tris:
            p = [(verts[q][0], verts[q][1], z) for q in (i, j, k)]
            ax, ay = p[1][0] - p[0][0], p[1][1] - p[0][1]; bx, by = p[2][0] - p[0][0], p[2][1] - p[0][1]
            if (ax * by - ay * bx > 0) != hint_up:
                p = [p[0], p[2], p[1]]
            self.tri(mat, p, [((q[0] / uvscale) + uvoff[0], (q[1] / uvscale) + uvoff[1]) for q in p], col)

    def n_tris(self):
        return len(self.mat)

    def save(self, path, warp=False):
        """warp=True (Bldg/Near/Detail cells): BH5 world warp (lean / ripple / top-line undulation), see bh5.py."""
        tmp = path + ".tmp.npz"
        pos = np.asarray(self.pos, np.float32).reshape(-1, 3)
        if warp:
            import bh5
            pos = bh5.warp(pos)
        np.savez_compressed(tmp, pos=pos, uv=np.asarray(self.uv, np.float32).reshape(-1, 2),
                            col=np.asarray(self.col, np.uint8).reshape(-1, 4), mat=np.asarray(self.mat, np.int16),
                            ex=np.asarray(self.ex, np.float32).reshape(-1, 4))
        import os
        os.replace(tmp, path)


class Frame:
    """Local facade frame: u along the edge, v up, w outward."""
    def __init__(self, a, b):
        self.o = a
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        self.L = L
        self.t = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        self.n = (self.t[1], -self.t[0])  # outward for CCW rings

    def P(self, u, v, w):
        return (self.o[0] + self.t[0] * u + self.n[0] * w, self.o[1] + self.t[1] * u + self.n[1] * w, v)


def box(S, f, mat, u0, u1, v0, v1, w0, w1, col, uvs=2.0, bottom=False, top=True):
    """Axis box in facade frame; the back face (towards the wall) is never emitted."""
    P = f.P
    tu = (f.t[0], f.t[1], 0); nn = (f.n[0], f.n[1], 0)
    uvf = lambda ua, ub, va, vb: [(ua / uvs, va / uvs), (ub / uvs, va / uvs), (ub / uvs, vb / uvs), (ua / uvs, vb / uvs)]
    flat = [(.065, .5)] * 4 if mat == "wallbay" else None     # wallbay: one clean plaster texel -> uniform ledge/pier colour
    S.quad(mat, P(u0, v0, w1), P(u1, v0, w1), P(u1, v1, w1), P(u0, v1, w1), nn, flat or uvf(u0, u1, v0, v1), col)
    if top:
        S.quad(mat, P(u0, v1, w0), P(u1, v1, w0), P(u1, v1, w1), P(u0, v1, w1), (0, 0, 1), flat, col)
    if bottom:
        S.quad(mat, P(u0, v0, w0), P(u1, v0, w0), P(u1, v0, w1), P(u0, v0, w1), (0, 0, -1), flat, col)
    S.quad(mat, P(u0, v0, w0), P(u0, v1, w0), P(u0, v1, w1), P(u0, v0, w1), (-tu[0], -tu[1], 0), flat, col)
    S.quad(mat, P(u1, v0, w0), P(u1, v1, w0), P(u1, v1, w1), P(u1, v0, w1), tu, flat, col)


def wall_quad(S, f, mat, u0, u1, v0, v1, col_top, col_bot, uvoff=(0.0, 0.0), scale=3.0):
    P = f.P
    S.quad(mat, P(u0, v0, 0), P(u1, v0, 0), P(u1, v1, 0), P(u0, v1, 0), (f.n[0], f.n[1], 0),
           [(u0 / scale + uvoff[0], v0 / scale + uvoff[1]), (u1 / scale + uvoff[0], v0 / scale + uvoff[1]),
            (u1 / scale + uvoff[0], v1 / scale + uvoff[1]), (u0 / scale + uvoff[0], v1 / scale + uvoff[1])],
           [col_bot, col_bot, col_top, col_top])


def pick_tint(rng):
    return wchoice(rng, WALL_TINTS)


def far_wall(S, f, mat, L, H, col_top, col_bot, cum, voff):
    """One 2-triangle wall: window tile (6.0 m x 6.6 m) in metres, random shift per building so neighbours differ."""
    P = f.P
    u0, u1 = cum / 6.0, (cum + L) / 6.0; v0, v1 = (0 - 0.6) / 6.6 + voff, (H - 0.6) / 6.6 + voff
    S.quad(mat, P(0, 0, 0), P(L, 0, 0), P(L, H, 0), P(0, H, 0), (f.n[0], f.n[1], 0), [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], [col_bot, col_bot, col_top, col_top])


def parapet(S, ring, H, h=0.6, col=(215, 210, 200, 255)):
    n = len(ring)
    for i in range(n):
        a, b = ring[i], ring[(i + 1) % n]
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        if L < 0.05:
            continue
        nx, ny = (b[1] - a[1]) / L, -(b[0] - a[0]) / L
        pa, pb = (a[0], a[1], H), (b[0], b[1], H)
        qa, qb = (a[0], a[1], H + h), (b[0], b[1], H + h)
        S.quad("wallbay", pa, pb, qb, qa, (nx, ny, 0), [(.065, .5)] * 4, col)
        S.quad("wallbay", pa, pb, qb, qa, (-nx, -ny, 0), [(.065, .5)] * 4, shade(col, 0.85))


def _poi_ctx(b, f, u):
    """POI ground-floor class of the bay centred at u (bldg.make_lots sets b["_poi"] from data/raw/poi/<region>.json; big blocks: POIs <= 6 m)."""
    if not b.get("_poi"):
        return None
    import poi_facade as PF
    p = f.P(u, 0, 0)
    return {"poi": PF.code_at(b["_poi"], pt=(p[0], p[1]), near=6.0)}


def gen_building(S, b, D=None, lot=None):
    """All geometry of one building: body into soup S, non-colliding detail into D (None = skip detail kit).
    lot = the bldg lot of a whole (detail-zone) building: its data colour (lot["dcol"]) and shopfront spec (facadestyle.shop_spec) drive the kit [shopfront]."""
    import kit
    from osmdata import area as _area, is_convex, centroid
    rng = random.Random(b["id"] * 7 + 3)
    ring, H, lv = b["ring"], b["height"], b["levels"]
    n = len(ring)
    a_m2 = abs(_area(ring))
    tint = pick_tint(rng)
    dcol, spec = None, None
    if lot is not None:                                   # [shopfront] bug fix 2026-12-28: whole lots dropped the facade data colour
        import facadestyle as FS
        dcol = lot.get("dcol")
        spec = FS.shop_spec(lot, None, 1.0 if lot["c"][1] > 250 else 0.55)
        if dcol:
            tint = tuple(min(255, int(v * 1.1)) for v in dcol)
    age = FS.oq_age if lot is not None and lot.get("oq") and not dcol else (lambda c: c)    # 2026-12-30 Old Quarter: older paint
    tint = age(tint)
    trng = random.Random(b["id"] * 13 + 7)
    far_mat = rng.choice(FAR_WALLS)
    voff = rng.choice([0.0, 0.5]); uoff = rng.random() * 6.0
    detail = set(b.get("detail", ())) if D is not None else set()
    cum = uoff
    main = None
    for i in range(n):
        p0, p1 = ring[i], ring[(i + 1) % n]
        L = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        if L < 0.15:
            continue
        f = Frame(p0, p1)
        if i in detail and L >= 3.0:
            nm = max(1, int(round(L / 4.0)))
            mwid = L / nm
            for m in range(nm):
                tt = age(pick_tint(rng)) if (m > 0 and rng.random() < 0.7) else tint
                if dcol:                                      # one painted house: the data colour with a little per-bay fade
                    tt = tuple(min(255, int(v * trng.uniform(0.93, 1.05))) for v in tint)
                kit.bay(S, D, f, m * mwid, (m + 1) * mwid, H, max(1, lv), tt, rng, ctx=_poi_ctx(b, f, (m + 0.5) * mwid), spec=spec)
            if main is None or L > main[1]:
                main = (f, L, lv)
        else:
            dirt = rng.uniform(0.85, 1.0)
            far_wall(S, f, far_mat, L, H, shade(tint, dirt), shade(tint, dirt * 0.8), cum, voff)
        cum += L
    c = b.get("c") or centroid(ring)
    ofs = (rng.random(), rng.random())
    if detail:
        parapet(S, ring, H, 0.6, shade(tint, 1.0))
        S.polygon("roofcl", ring, H, True, 16.0, RO.tint(lot, (215, 212, 205, 255)), uvoff=ofs)
        kit.roof_kit(S, D, ring, c, H, rng, a_m2, tint, main)
    else:
        r = rng.random()
        obs = RO.cls(lot)                                       # None when off / unobserved
        if a_m2 < 140 and n <= 8 and H < 14 and r < 0.3 and is_convex(ring) and obs in (None, "tile_red", "ton_red"):   # red keeps the tile texture
            peak = 1.6 + rng.random() * 0.8
            col = shade(rng.choice([(255, 235, 220), (235, 215, 200), (215, 200, 190)]), 1)
            for i in range(n):
                p0, p1 = ring[i], ring[(i + 1) % n]
                S.tri("roof_tile", [(p0[0], p0[1], H), (p1[0], p1[1], H), (c[0], c[1], H + peak)],
                      [(p0[0] / 3, p0[1] / 3), (p1[0] / 3, p1[1] / 3), (c[0] / 3, c[1] / 3)], col)
        elif r < 0.45 and a_m2 < 300 and obs not in ("concrete", "white"):
            S.polygon("roof_tin", ring, H, True, 3.0, RO.tint(lot, rng.choice([(235, 160, 130, 255), (190, 195, 200, 255), (150, 165, 180, 255)])), uvoff=ofs)
        else:
            S.polygon("roofcl", ring, H, True, 16.0, RO.tint(lot, rng.choice([(215, 212, 205, 255), (190, 190, 188, 255), (205, 195, 180, 255)])), uvoff=ofs)
