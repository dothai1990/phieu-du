"""Far-city buildings: typology by zone, lot subdivision, per-lot height/colour/roof, and lot geometry (docs/research/buildings.md).

Pure Python (tessellation comes from citygen.Soup.tess). Everything is seeded by OSM id + lot index, so reruns are identical.
Walls go to material `bfacade`, roofs to `broof`; both are drawn by a web shader from the per-vertex extra attribute `ex`:
  bfacade: ex = (seed 0..64, style + 8*kind, floorH m [+ 8*poi on lot_walls], wall length m), uv = (u along wall m, v height above ground m)
           poi = ground-floor class code from data/raw/poi/<region>.json (pipeline/poi_facade.py): 0 none, 1 glass, 2 shutter, 3 eatery,
           4 office, 5 hotel, 6 civic. floorH is kept < 8 (FH_MAX) so the shader decodes floorH = mod(z, 8), poi = floor(z / 8).
  broof:   ex = (seed 0..64, roof type, 0, 0),                          uv = roof-local metres
"""
import math, random
import numpy as np
import osmdata as O
import citygen as C
import styles
import bh5 as BH5
import poi_facade as PF
import massing as M
import massing2 as M2
import facadestyle as FS   # [facades] reference styles per building (data/raw/facades/<region>.json)
import roofobs as RO       # observed roof class/colour (env ROOFCOL, default off)

T_TUBE, T_OLD, T_FR, T_MOD, T_TT = 0, 1, 2, 3, 4
STYLE_UTIL = 5  # rooftop rooms, plain walls


# ---- region style (D18 P3b): look tables live in pipeline/styles/<name>.py; use_style() rebinds them (default hanoi = the v1 constants)
ST = None
GHT = FRENCH_STREETS = WALL_PAL = TON_COLS = TILE_COLS = FLAT_COLS = FLOORS = MOD_BIG = MOD_SMALL = None


def use_style(name):
    global ST, GHT, FRENCH_STREETS, WALL_PAL, TON_COLS, TILE_COLS, FLAT_COLS, FLOORS, MOD_BIG, MOD_SMALL
    ST = styles.load(name)
    GHT, FRENCH_STREETS, WALL_PAL = ST.GHT, ST.FRENCH_STREETS, ST.WALL_PAL
    TON_COLS, TILE_COLS, FLAT_COLS = ST.TON_COLS, ST.TILE_COLS, ST.FLAT_COLS
    FLOORS, MOD_BIG, MOD_SMALL = ST.FLOORS, ST.MOD_BIG, ST.MOD_SMALL


use_style("hanoi")

# ---- POI ground-floor class (D25-safe generic feel; SPEC D29 round 2)
POI_REGION = "ha-noi"
FH_MAX = 2047.0 / 256.0          # floorH stored in _BA.z must stay < 8: the 8s carry the POI class (grid value, Draco-exact)


def use_poi(region):
    """Region whose data/raw/poi/<region>.json gives lot classes (missing file = every lot typical)."""
    global POI_REGION
    POI_REGION = region


def ex_fh(lot):
    """_BA.z of the lot walls: floorH + 8 * POI class (class only on tube / tập thể lots: the shader shop band exists there)."""
    pc = lot.get("poi", 0) if lot["typ"] in (T_TUBE, T_TT) else 0
    return min(lot["floorH"], FH_MAX) + 8.0 * pc


def fvar_of(seed):
    """Per-lot variant the shader derives from the seed (fract(seed*0.137), float32): >0.7 balcony slab, 0.45..0.7 cages, <0.45 free for 3D bits."""
    return float(np.float32(seed) * np.float32(0.137)) % 1.0
RT_FLAT, RT_TON, RT_TILE, RT_GARDEN = 0, 1, 2, 3
K_FRONT, K_SIDE, K_TRIM, K_PARAPET = 0, 1, 2, 3
ROAD_OK = {"motorway", "trunk", "primary", "secondary", "tertiary", "residential", "unclassified", "living_street", "pedestrian", "service",
           "primary_link", "secondary_link", "tertiary_link"}
CIVIC = {"hotel", "office", "commercial", "retail", "hospital", "government", "school", "university", "kindergarten", "public", "bank", "civic", "college"}



def road_grid(roads):
    g = O.SegGrid(25.0)
    for r in roads:
        if r["hw"] in ROAD_OK:
            g.add_line(r["pts"], r["name"])
    return g


def wch(rng, items):
    return C.wchoice(rng, items)


def vnoise(x, y):
    """Cheap smooth 2D value noise (deterministic) for soft zone borders."""
    def h(i, j):
        return (math.sin(i * 127.1 + j * 311.7) * 43758.5453) % 1.0
    xi, yi = math.floor(x), math.floor(y); fx, fy = x - xi, y - yi
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    return (h(xi, yi) * (1 - fx) + h(xi + 1, yi) * fx) * (1 - fy) + (h(xi, yi + 1) * (1 - fx) + h(xi + 1, yi + 1) * fx) * fy


# ------------------------------------------------------------------ polygon helpers
def obb(ring):
    """Min-area oriented box: (cx, cy, ux, uy, length(long), width(short)); u = long axis."""
    best = None
    for i in range(len(ring)):
        a, b = ring[i], ring[(i + 1) % len(ring)]
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        if L < 0.3:
            continue
        tx, ty = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        us = [(p[0] - a[0]) * tx + (p[1] - a[1]) * ty for p in ring]
        vs = [-(p[0] - a[0]) * ty + (p[1] - a[1]) * tx for p in ring]
        u0, u1, v0, v1 = min(us), max(us), min(vs), max(vs)
        ar = (u1 - u0) * (v1 - v0)
        if best is None or ar < best[0]:
            um, vm = (u0 + u1) / 2, (v0 + v1) / 2
            c = (a[0] + tx * um - ty * vm, a[1] + ty * um + tx * vm)
            if u1 - u0 >= v1 - v0:
                best = (ar, c[0], c[1], tx, ty, u1 - u0, v1 - v0)
            else:
                best = (ar, c[0], c[1], -ty, tx, v1 - v0, u1 - u0)
    if best is None:
        c = O.centroid(ring)
        return c[0], c[1], 1.0, 0.0, 1.0, 1.0
    return best[1:]


def split_once(pts, fl, nx, ny, c):
    """Cut a simple polygon with the line n.p = c along its first interior chord -> two (pts, flags) or None. fl[i] = edge i->i+1 is a cut edge."""
    n = len(pts)
    s = [nx * p[0] + ny * p[1] - c for p in pts]
    s = [x if abs(x) > 1e-7 else 1e-7 for x in s]
    cr = []
    for i in range(n):
        j = (i + 1) % n
        if s[i] * s[j] < 0:
            t = s[i] / (s[i] - s[j])
            px = pts[i][0] + t * (pts[j][0] - pts[i][0]); py = pts[i][1] + t * (pts[j][1] - pts[i][1])
            cr.append((-ny * px + nx * py, i, (px, py)))
    if len(cr) < 2:
        return None
    cr.sort()
    (_, i1, p1), (_, i2, p2) = cr[0], cr[1]

    def walk(pa, ia, pb, ib):
        vs, fs = [pa], [fl[ia]]
        for k in range((ib - ia) % n):
            m = (ia + 1 + k) % n
            vs.append(pts[m]); fs.append(fl[m])
        vs.append(pb); fs.append(True)
        return vs, fs
    return walk(p1, i1, p2, i2), walk(p2, i2, p1, i1)


def cut_line(pieces, nx, ny, c):
    out, stack = [], list(pieces)
    guard = 0
    while stack and guard < 400:
        guard += 1
        pts, fl = stack.pop()
        r = split_once(pts, fl, nx, ny, c)
        if r is None:
            out.append((pts, fl))
        else:
            stack.extend(r)
    return out + stack


def front_dir(ring, rg):
    """Unit direction t of the edge that faces a street (longest such edge); fallback = longest edge."""
    best, bestL = None, 0.0
    longest, lL = None, 0.0
    for i in range(len(ring)):
        a, b = ring[i], ring[(i + 1) % len(ring)]
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        if L < 1.0:
            continue
        t = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        if L > lL:
            longest, lL = t, L
        d, q, _ = rg.nearest(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), 22.0)
        if q is not None and (q[0] - (a[0] + b[0]) / 2) * t[1] - (q[1] - (a[1] + b[1]) / 2) * t[0] > 0.3 * d and L > bestL:
            best, bestL = t, L
    return best or longest or (1.0, 0.0)


# ------------------------------------------------------------------ typology
def mix_at(x, y):
    """Base typology weights (tube, old, french, modern, tập thể) by position; soft borders (docs/research/buildings.md)."""
    x += (vnoise(x / 90.0, y / 90.0) - 0.5) * 140; y += (vnoise(y / 90.0 + 7, x / 90.0) - 0.5) * 140
    return ST.mix(x, y)


def typology(b, a_m2, rg, rng):
    t = b["tags"]; bt = t.get("building", "yes")
    w = mix_at(*b["c"])
    nm = rg.nearest(b["c"], 26.0)[2] or ""
    if any(s in nm for s in FRENCH_STREETS):
        w[2] *= 3.0; w[0] *= 0.45
    elif "Hàng" in nm or "Phố cổ" in nm:
        w[0] *= 1.4; w[2] *= 0.5
    if a_m2 > 900:
        w[0] *= 0.1; w[1] *= 0.1; w[3] *= 2.5; w[4] *= 2.0
    elif a_m2 > 350:
        w[0] *= 0.4; w[1] *= 0.3; w[3] *= 1.5; w[4] *= 1.6; w[2] *= 1.3
    elif a_m2 < 90:
        w[0] *= 1.3; w[1] *= 1.6; w[2] *= 0.5; w[3] *= 0.3; w[4] *= 0.2
    if bt in CIVIC or "office" in t or t.get("amenity") in ("hospital", "school", "university", "college", "townhall", "courthouse", "bank", "theatre", "museum"):
        w = [0, 0, 5, 3, 0] if a_m2 < 3000 and b["levels"] <= 5 else [0, 0, 1, 6, 0]
    elif bt in ("apartments", "dormitory", "residential") and a_m2 > 300:
        w = [0, 0, 1, 2, 6]
    elif bt in ("temple", "church", "pagoda", "shrine", "monument", "chapel"):
        w = [0, 8, 2, 0, 0]
    elif bt in ("house", "detached"):
        w[3] *= 0.2; w[4] *= 0.1
    if t.get("heritage") or t.get("historic"):
        w[2] += 20; w[0] *= 0.5
    sd = str(t.get("start_date", ""))[:4]
    if sd.isdigit() and int(sd) < 1955:
        w[2] += 30
    if b["hsrc"] != "guess":
        lv = b["levels"]
        if lv >= 9:
            w = [0, 0, 0, 8, 1]
        elif lv >= 6 and a_m2 > 300:
            w[3] += 6; w[4] += 4; w[0] *= 0.2
        elif lv <= 2:
            w[1] += 6; w[3] *= 0.1; w[4] *= 0.1
    if sum(w) <= 0:
        w = [1, 0, 0, 0, 0]
    return wch(rng, [(i, v) for i, v in enumerate(w)])


# ------------------------------------------------------------------ subdivision
def old_quarter(x, y):
    box = getattr(ST, "OLD_QUARTER", None)
    return bool(box) and box[0] <= x < box[2] and box[1] <= y < box[3]


def lot_cuts(typ, ext, rng, oq=False):
    """Relative cut positions (metres from the start) splitting `ext` of frontage into lots."""
    if typ in (T_TUBE, T_OLD):
        wavg = 4.6 if typ == T_TUBE else 5.2
        if oq:
            wavg -= 0.6                               # 2026-12-30: Old Quarter frontages are 3-5 m
        n = max(1, round(ext / wavg)) if ext > (6.4 if oq else 7.5) else 1
    elif typ == T_FR:
        n = max(1, round(ext / 11.0)) if ext > 17 else 1
    elif typ == T_MOD:
        n = max(1, round(ext / 26.0)) if ext > 46 else 1
    else:
        n = max(1, round(ext / 50.0)) if ext > 95 else 1
    n = min(n, 40)
    if n <= 1:
        return []
    ws = [rng.uniform(0.72, 1.32) for _ in range(n)]
    tot = sum(ws); acc = 0.0; cuts = []
    for w in ws[:-1]:
        acc += w / tot * ext; cuts.append(acc)
    return cuts


def subdivide(b, typ, rng, rg):
    ring = b["ring"]
    n = len(ring)
    pieces = [(list(ring), [False] * n)]
    oq = old_quarter(*b["c"])
    if obb(ring)[4] < (6.4 if oq else 7.4):      # too small to split by any rule: skip the street search
        return pieces
    tx, ty = front_dir(ring, rg)
    nx, ny = -ty, tx
    ss = [p[0] * tx + p[1] * ty for p in ring]; dd = [p[0] * nx + p[1] * ny for p in ring]
    smin, smax, dmin, dmax = min(ss), max(ss), min(dd), max(dd)
    for c in lot_cuts(typ, smax - smin, rng, oq):
        pieces = cut_line(pieces, tx, ty, smin + c)
    depth_max = 34.0 if typ in (T_TUBE, T_OLD) else 46.0
    if dmax - dmin > depth_max * 1.15:
        pieces = cut_line(pieces, nx, ny, (dmin + dmax) / 2 + rng.uniform(-0.08, 0.08) * (dmax - dmin))
    out = [(p, f) for p, f in pieces if len(p) >= 3 and abs(O.area(p)) >= 4.0]
    return out or [(list(ring), [False] * n)]


# ------------------------------------------------------------------ lot attributes


def lot_attrs(b, typ, area, rng):
    """-> dict(floors, floorH, gh, H). OSM heights (levels/height tags) win over the typology guess."""
    gh = {T_TUBE: 3.9, T_OLD: 3.2, T_FR: 4.5, T_MOD: 4.4, T_TT: 3.4}[typ]
    fh = {T_TUBE: rng.uniform(3.0, 3.95), T_OLD: rng.uniform(2.8, 3.3), T_FR: rng.uniform(3.9, 4.6), T_MOD: 3.6, T_TT: rng.uniform(3.0, 3.3)}[typ]
    if b["hsrc"] != "guess":
        fl = max(1, b["levels"]); H = b["height"]
        gh = min(gh, H * 0.6)
        fh = max(2.8, min(5.0, (H - gh) / max(fl - 1, 1))) if fl > 1 else H
        return {"floors": fl, "floorH": fh, "gh": gh, "H": H}
    if typ == T_MOD:
        fl = wch(rng, MOD_BIG if area > 500 else MOD_SMALL)
    else:
        fl = wch(rng, FLOORS[typ])
        if typ == T_TUBE and fl >= 4 and rng.random() < 0.13:
            fl -= 2                                    # an older, lower house between taller ones
    return {"floors": fl, "floorH": fh, "gh": gh, "H": gh + (fl - 1) * fh + 0.35}


def hex_col(s):
    try:
        s = str(s).lstrip("#")
        if len(s) == 6:
            return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))
    except ValueError:
        pass
    return None


def jit(c, rng, k=0.07):
    f = 1 + rng.uniform(-k, k)
    return tuple(max(0, min(255, int(v * f))) for v in c)


def roof_choice(typ, convex, width, rng):
    if not convex or width < 2.6:
        return RT_FLAT
    if typ == T_TUBE:
        return wch(rng, [(RT_FLAT, 34), (RT_TON, 46), (RT_TILE, 8), (RT_GARDEN, 12)])
    if typ == T_OLD:
        return wch(rng, [(RT_TILE, 82), (RT_TON, 18)])
    if typ == T_FR:
        return wch(rng, [(RT_TILE, 74), (RT_FLAT, 14), (RT_TON, 8), (RT_GARDEN, 4)])
    if typ == T_MOD:
        return wch(rng, [(RT_FLAT, 86), (RT_GARDEN, 6), (RT_TILE, 8)])
    return wch(rng, [(RT_TON, 52), (RT_FLAT, 40), (RT_TILE, 8)])


def jitter_front(ring, fl, rg, rr):
    """Shift the single street-facing edge of a lot by +-0.3 m along its normal so fronts do not sit on one line."""
    n = len(ring); fronts = []
    for i in range(n):
        if fl[i]:
            continue
        a, b = ring[i], ring[(i + 1) % n]
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        if L < 3.0:
            continue
        t = ((b[0] - a[0]) / L, (b[1] - a[1]) / L); nrm = (t[1], -t[0])
        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        d, q, _ = rg.nearest(mid, 18.0)
        if q is not None and (q[0] - mid[0]) * nrm[0] + (q[1] - mid[1]) * nrm[1] > 0.3 * d:
            fronts.append((i, nrm))
    if len(fronts) != 1:
        return ring
    i, nrm = fronts[0]; dl = rr.uniform(-0.3, 0.3)
    out = list(ring)
    for j in (i, (i + 1) % n):
        out[j] = (ring[j][0] + nrm[0] * dl, ring[j][1] + nrm[1] * dl)
    return out


def make_lots(buildings, rg):
    """All lots of all buildings. Lot = dict(ring, cut, H, ... ). Detail-zone buildings stay whole (`whole`=True, drawn by citygen.gen_building)."""
    lots = []
    ptab = PF.table(POI_REGION)
    roofs = RO.load(POI_REGION)
    for b in buildings:
        b["_poi"] = ptab.get(b["id"])                 # citygen.gen_building (detail kit) reads it per bay
        FS.honour_levels(b)                           # [shopfront] photo / survey levels replace a guessed height (all styles, whole too)
        rng = random.Random(b["id"] * 7 + 3)
        a_m2 = abs(O.area(b["ring"]))
        whole = bool(b.get("detail")) and FS.keep_detail(b)   # [facades] French / modern reference buildings leave the v1 tube bay kit
        typ = T_TUBE if whole else FS.style_typ(b, typology(b, a_m2, rg, rng))     # [facades] typology rng draws unchanged
        pieces = [(list(b["ring"]), [False] * len(b["ring"]))] if whole else subdivide(b, typ, rng, rg)
        cmap = FS.lot_colour(b) or hex_col(b["tags"].get("building:colour"))   # [facades] [shopfront] whole (v1 kit) lots honour the data colour too: citygen.gen_building reads lot["dcol"]
        oq = typ in (T_TUBE, T_OLD) and old_quarter(*b["c"])
        pal = ST.OQ_PAL[typ] if oq else WALL_PAL[typ]          # 2026-12-30 older Old Quarter paint; same rng draws
        if oq and cmap:
            cmap = FS.oq_age(cmap)
        for k, (ring, fl) in enumerate(pieces):
            if not whole and typ in (T_TUBE, T_OLD) and len(ring) >= 4:
                ring = jitter_front(ring, fl, rg, random.Random(b["id"] * 131 + k * 7919 + 99))
            r = random.Random(b["id"] * 131 + k * 7919 + 17)
            ar = abs(O.area(ring))
            at = lot_attrs(b, typ, ar, r)
            at["floorH"] = min(round(at["floorH"] * 256.0) / 256.0, FH_MAX)     # grid value: survives 14-bit Draco exactly (the shader reads it); < 8 (POI bits)
            if not whole:
                at = M.lot_height(b, typ, k, len(pieces), at)                    # D31: ragged skyline inside one data-driven footprint (own rng)
            if whole:
                at = {"floors": b["levels"], "floorH": FLOOR_H, "gh": 3.9, "H": b["height"]}
            cx, cy, ux, uy, L, W = obb(ring)
            convex = O.is_convex(ring)
            lots.append({"b": b, "ring": ring, "cut": fl, "typ": typ, "area": ar, "whole": whole, "c": (cx, cy), "obb": (cx, cy, ux, uy, L, W),
                         "seed": math.floor(r.random() * 16384.0) / 256.0, "rng": r, "col": jit(cmap or wch(r, pal), r), "dcol": cmap, "oq": oq, "rtype": roof_choice(typ, convex, W, r),
                         "convex": convex, "poi": PF.code_at(b["_poi"], ring=ring) if b["_poi"] else 0, **at})
            FS.finish_lot(lots[-1])          # [facades] lot["fkit"]; arcade lots get a seed with fract(seed*0.731) < 0.4 (no rng)
            if roofs:
                RO.apply(lots[-1], roofs)     # after all draws: may change rtype, sets lot["_obs"]
    return lots


FLOOR_H = 3.3


class LotGrid:
    """Bounding-box grid over lots for 'which lot is at this point' (party-wall visibility)."""
    def __init__(self, lots, cell=30.0):
        self.cell, self.g = cell, {}
        for i, l in enumerate(lots):
            xs = [p[0] for p in l["ring"]]; ys = [p[1] for p in l["ring"]]
            l["bb"] = (min(xs), min(ys), max(xs), max(ys))
            for cx in range(int(l["bb"][0] // cell), int(l["bb"][2] // cell) + 1):
                for cy in range(int(l["bb"][1] // cell), int(l["bb"][3] // cell) + 1):
                    self.g.setdefault((cx, cy), []).append(i)
        self.lots = lots

    def at(self, p, skip):
        for i in self.g.get((int(p[0] // self.cell), int(p[1] // self.cell)), ()):
            l = self.lots[i]
            if l is skip:
                continue
            bb = l["bb"]
            if bb[0] <= p[0] <= bb[2] and bb[1] <= p[1] <= bb[3] and O.pip(p, l["ring"]):
                return l
        return None


# ------------------------------------------------------------------ geometry
def wall_quad(S, a, b, v0, v1, u0, L, col, ex, extra_u=0.0):
    ln = math.hypot(b[0] - a[0], b[1] - a[1])
    nx, ny = (b[1] - a[1]) / ln, -(b[0] - a[0]) / ln
    S.quad("bfacade", (a[0], a[1], v0), (b[0], b[1], v0), (b[0], b[1], v1), (a[0], a[1], v1), (nx, ny, 0),
           [(u0, v0), (u0 + ln, v0), (u0 + ln, v1), (u0, v1)], col, ex=ex)


AO_SPLITS = (3.5, 9.0)


OQ_BASE, OQ_EAVE = 1.5, 1.2      # m: dirt at the base (vertices below BASE) / under the wall top (vertex colour, Old Quarter lots)


def wall_rows(S, pa, pb, v0, v1, u0, L, col, ex, top=None):
    """Wall quad v0..v1 with extra vertex rows (AO_SPLITS) so baked per-vertex AO can fall off with height."""
    vs = [v0] + [h for h in AO_SPLITS if v0 + 0.8 < h < v1 - 0.8] + [v1]
    if top is not None:                                   # 2026-12-30 Old Quarter: dirt at the base and under the eaves (top = wall top of the lot)
        if v0 + 0.3 < top - OQ_EAVE < v1 - 0.3:           # one extra row only: the base dirt fades up to the first AO row
            vs = sorted(set(vs) | {top - OQ_EAVE})

        def c_at(z):
            k = 1.0 - 0.3 * max(0.0, 1.0 - z / OQ_BASE) - 0.2 * max(0.0, 1.0 - (top - z) / OQ_EAVE)
            return (int(col[0] * k), int(col[1] * k), int(col[2] * k), 255)
    for q in range(len(vs) - 1):
        z0, z1 = vs[q], vs[q + 1]
        wall_quad(S, pa, pb, z0, z1, u0, L, col if top is None else [c_at(z0), c_at(z0), c_at(z1), c_at(z1)], ex)


def _at(P, nrm, a, t, u, w):
    return (a[0] + t[0] * u + nrm[0] * w, a[1] + t[1] * u + nrm[1] * w)


def box_out(S, lot, a, t, nrm, L, u0, u1, vb, vt, dep, col, grid):
    """Structural bay pushed out of a front wall (cantilevered floors, enclosed balcony): facade-painted front, slab on top, soffit, cheeks."""
    typ, seed, fh = lot["typ"], lot["seed"], lot["floorH"]
    ex = lambda k: (seed, typ + 8 * k, fh, min(L, 63.0))
    P = lambda u, w: _at(None, nrm, a, t, u, w)
    p0, p1 = P(u0, dep), P(u1, dep)
    wall_quad(S, p0, p1, vb, vt, u0, L, col, ex(K_FRONT))
    c2 = tuple(int(c * 0.6) for c in col[:3]) + (255,)
    for (q0, q1, z, hint, cc, uvw) in ((P(u0, 0), P(u1, 0), vt, (0, 0, 1), col, dep), (P(u0, 0), P(u1, 0), vb, (0, 0, -1), c2, dep)):
        r0, r1 = (q0[0] + nrm[0] * dep, q0[1] + nrm[1] * dep), (q1[0] + nrm[0] * dep, q1[1] + nrm[1] * dep)
        S.quad("bfacade", (q0[0], q0[1], z), (q1[0], q1[1], z), (r1[0], r1[1], z), (r0[0], r0[1], z), hint, [(u0, 0), (u1, 0), (u1, dep), (u0, dep)], cc, ex=ex(K_TRIM))
    for u, sg in ((u0, -1), (u1, 1)):
        side = (a[0] + t[0] * (u + sg * 0.15) + nrm[0] * dep * 0.5, a[1] + t[1] * (u + sg * 0.15) + nrm[1] * dep * 0.5)
        nb = grid.at(side, lot)
        if nb is not None and nb["H"] >= vt:
            continue
        q = P(u, 0); r = P(u, dep)
        S.quad("bfacade", (q[0], q[1], vb), (r[0], r[1], vb), (r[0], r[1], vt), (q[0], q[1], vt), (t[0] * sg, t[1] * sg, 0), [(0, vb), (dep, vb), (dep, vt), (0, vt)], col, ex=ex(K_SIDE))
    M2.cant_trim(S, lot, a, t, nrm, u0, u1, vb, vt, dep, col)          # round 2: edge beam + slab lines (MASS2=0: nothing)


def plan_mod(lot, feat, a, t, nrm, L, mid, d, nseg, grid, rr):
    """Pick the structural irregularity for this front edge (or None): cant = floors above the shop overhang the street,
    step = top floors set back with a terrace, encl = one floor gets an enclosed balcony box."""
    typ, H, fh, fl = lot["typ"], lot["H"], lot["floorH"], lot["floors"]
    gh = GHT[typ]
    if feat in ("cant", "encl"):
        out = (mid[0] + nrm[0] * 2.0, mid[1] + nrm[1] * 2.0)
        if d < 2.6 or grid.at(out, lot) is not None:
            return None
    if feat == "cant":
        for k in range(nseg):
            f = (k + 0.5) / nseg
            nb = grid.at((a[0] + t[0] * L * f + nrm[0] * 0.15, a[1] + t[1] * L * f + nrm[1] * 0.15), lot)
            if nb is not None and nb["H"] >= gh:
                return None
        return {"k": "cant", "dep": rr.uniform(*(M2.CANT_DEP if M2.ON else (0.5, 1.0)))}
    if feat == "step":
        k = rr.choice([1, 2]) if fl >= 5 else 1
        return {"k": "step", "sb": rr.uniform(0.8, 1.5), "vs": H - 0.35 - k * fh}
    if feat == "encl":
        w = rr.uniform(0.4, 0.75) * L
        u0 = rr.uniform(0.0, L - w)
        fi = rr.randrange(max(1, fl - 1))
        nb = grid.at((a[0] + t[0] * (u0 + w / 2) + nrm[0] * 0.15, a[1] + t[1] * (u0 + w / 2) + nrm[1] * 0.15), lot)
        base = gh + fi * fh
        if nb is not None and nb["H"] >= base:
            return None
        return {"k": "encl", "u0": u0, "u1": u0 + w, "vb": base - 0.05, "vt": base + fh - 0.12, "dep": rr.uniform(0.5, 1.1)}
    return None


def lot_walls(S, lot, grid, rg):
    """Lot walls; shared walls only where a lower neighbour leaves them exposed. -> (exposed edge flags for parapets).
    Outer vertical corners of the building outline get a 3-8 cm chamfer (walls are trimmed by d, one narrow quad bridges them)."""
    ring, H = lot["ring"], lot["H"]
    n = len(ring)
    col = (*lot["col"], 255)
    top = H if lot.get("oq") else None
    expo = []
    lot["edges"] = []                     # exposed wall pieces for pipeline/neardetail.py
    feat = lot.get("_feat"); rr = random.Random(int(lot["seed"] * 1000) + 4243); lot["_mod"] = None
    cut = lot.get("cut") or [False] * n
    M2.plan_balconies(lot, BG_SELF)      # round 2: decided before the walls (their _BA.y carries M2.CB_BIT)
    info = []
    for i in range(n):
        a, b = ring[i], ring[(i + 1) % n]
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        if L < 0.15:
            info.append(None); continue
        t = ((b[0] - a[0]) / L, (b[1] - a[1]) / L); nrm = (t[1], -t[0])
        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        kind = K_SIDE
        d, q, _ = rg.nearest(mid, 18.0)
        if q is not None and (q[0] - mid[0]) * nrm[0] + (q[1] - mid[1]) * nrm[1] > 0.3 * d and (L > 2.2 or lot["typ"] != T_TUBE):
            kind = K_FRONT
        info.append({"a": a, "b": b, "L": L, "t": t, "nrm": nrm, "mid": mid, "kind": kind, "d": d, "ex": (lot["seed"], FS.shader_typ(lot, kind) + 8 * kind + M2.cb_bit(lot, kind, L), ex_fh(lot), min(L, 63.0))})   # [facades] 6/7 = kits
    bd = random.Random(int(lot["seed"] * 1000) + 31).uniform(0.03, 0.08)
    bevel = [False] * n                  # bevel[j]: outer corner at vertex j (between edge j-1 and j)
    if not lot.get("whole"):
        for j in range(n):
            e0, e1 = info[(j - 1) % n], info[j]
            if e0 is None or e1 is None or cut[(j - 1) % n] or cut[j] or e0["L"] < 6 * bd or e1["L"] < 6 * bd:
                continue
            cr = e0["t"][0] * e1["t"][1] - e0["t"][1] * e1["t"][0]
            if 0.5 < cr < 0.99:
                bevel[j] = True
    rec = M2.pick_recess(lot, info, grid)  # round 2: shop front set back / arcade / colonnade on one front edge (lot["_rec"], neardetail reads it)
    for i in range(n):
        e = info[i]
        if e is None:
            expo.append(False); continue
        a, b, L, t, nrm, mid, kind, d, ex = e["a"], e["b"], e["L"], e["t"], e["nrm"], e["mid"], e["kind"], e["d"], e["ex"]
        ta = bd if bevel[i] else 0.0; tb = bd if bevel[(i + 1) % n] else 0.0
        nseg = 1 if L <= 10 else int(math.ceil(L / 7.0))
        mod = None
        if feat and lot["_mod"] is None and kind == K_FRONT and 3.2 <= L <= 9.5:
            mod = plan_mod(lot, feat, a, t, nrm, L, mid, d, nseg, grid, rr)
            if mod:
                mod.update(i=i); lot["_mod"] = mod
        any_exp = False
        segs = []
        for k in range(nseg):
            ua = ta + (L - ta - tb) * k / nseg; ub = ta + (L - ta - tb) * (k + 1) / nseg
            f0, f1 = ua / L, ub / L
            pa = (a[0] + t[0] * ua, a[1] + t[1] * ua); pb = (a[0] + t[0] * ub, a[1] + t[1] * ub)
            pm = ((pa[0] + pb[0]) / 2 + nrm[0] * 0.15, (pa[1] + pb[1]) / 2 + nrm[1] * 0.15)
            nb = grid.at(pm, lot)
            v0 = 0.0
            if nb is not None:
                if nb["H"] >= H - 0.05:
                    continue
                v0 = nb["H"]
            any_exp = True
            segs.append((f0, f1, v0))
            vlo = v0
            if rec and rec["i"] == i and v0 < 0.01:
                M2.recess_wall(S, BG_SELF, a, t, nrm, ua, ub, L, col, ex, rec)
                vlo = rec["hr"]
            if mod and mod["k"] == "step" and vlo < mod["vs"]:
                sb = mod["sb"]
                wall_rows(S, pa, pb, vlo, mod["vs"], ua, L, col, ex, top)
                pa2 = (pa[0] - nrm[0] * sb, pa[1] - nrm[1] * sb); pb2 = (pb[0] - nrm[0] * sb, pb[1] - nrm[1] * sb)
                wall_rows(S, pa2, pb2, mod["vs"], H, ua, L, col, ex, top)
            else:
                wall_rows(S, pa, pb, vlo, H, ua, L, col, ex, top)
        lot["edges"].append({"i": i, "a": a, "b": b, "L": L, "t": t, "nrm": nrm, "kind": kind, "segs": segs})
        if rec and rec["i"] == i and segs:
            M2.recess_extras(S, lot, lot["edges"][-1], rec, col)
        if mod and segs:
            if mod["k"] == "cant":
                box_out(S, lot, a, t, nrm, L, 0.0, L, GHT[lot["typ"]], H, mod["dep"], col, grid)
            elif mod["k"] == "encl":
                box_out(S, lot, a, t, nrm, L, mod["u0"], mod["u1"], mod["vb"], mod["vt"], mod["dep"], col, grid)
            else:
                step_extras(S, lot, a, b, t, nrm, L, mod, col, grid)
        expo.append(any_exp and kind == K_FRONT)
    for j in range(n):                    # chamfer quads (belong to the previous edge: u runs L-d .. L)
        if not bevel[j]:
            continue
        e0, e1 = info[(j - 1) % n], info[j]
        p0 = (ring[j][0] - e0["t"][0] * bd, ring[j][1] - e0["t"][1] * bd); p1 = (ring[j][0] + e1["t"][0] * bd, ring[j][1] + e1["t"][1] * bd)
        bis = (e0["nrm"][0] + e1["nrm"][0], e0["nrm"][1] + e1["nrm"][1]); bl = math.hypot(*bis) or 1.0
        nb = grid.at((ring[j][0] + bis[0] / bl * 0.25, ring[j][1] + bis[1] / bl * 0.25), lot)
        v0 = 0.0
        if nb is not None:
            if nb["H"] >= H - 0.05:
                continue
            v0 = nb["H"]
        wall_rows(S, p0, p1, v0, H, e0["L"] - bd, e0["L"], col, e0["ex"], top)
    coping(S, lot, col)
    floor_ledges(S, lot, col)
    tower_bands(S, lot, col, [e for e in lot["edges"] if e["segs"]], 0.0, H)
    apartment_balconies(S, lot, col)
    M2.city_balconies(S, lot, BG_SELF)    # round 2: cast slabs + rail frame on balcony-variant tube lots (lot["_cbal"], neardetail reads it)
    M2.modern_depth(S, lot, [e for e in lot["edges"] if e["segs"]], 0.0, H)
    FS.french_trim(S, lot, [e for e in lot["edges"] if e["segs"]], 0.0, H)   # [facades] ground cornice, string courses, pilasters
    return expo


def coping(S, lot, col):
    """Slightly protruding lip with a bevelled top on the wall top of flat roofs (instead of a knife edge)."""
    if lot["rtype"] not in (RT_FLAT, RT_GARDEN) or lot["typ"] == T_FR or lot.get("whole"):
        return
    H = lot["H"]; seed = lot["seed"]; c2 = tuple(int(c * 0.8) for c in col[:3]) + (255,)
    cw = random.Random(int(seed * 1000) + 55).uniform(0.07, 0.12)
    for e in lot["edges"]:
        if e["kind"] != K_FRONT:
            continue
        a, t, nrm, L = e["a"], e["t"], e["nrm"], e["L"]
        ex = (seed, lot["typ"] + 8 * K_TRIM, lot["floorH"], min(L, 63.0))
        mod = lot.get("_mod")
        for f0, f1, v0 in e["segs"]:
            u0, u1 = f0 * L, f1 * L
            P = lambda u, w, v: (a[0] + t[0] * u + nrm[0] * w, a[1] + t[1] * u + nrm[1] * w, v)
            if mod and mod["k"] == "step" and mod["i"] == e["i"]:
                continue
            uv = lambda ww: [(u0, 0), (u1, 0), (u1, ww), (u0, ww)]
            S.quad("bfacade", P(u0, cw, H - 0.05), P(u1, cw, H - 0.05), P(u1, cw, H + 0.08), P(u0, cw, H + 0.08), (nrm[0], nrm[1], 0), [(u0, 0), (u1, 0), (u1, .13), (u0, .13)], col, ex=ex)
            S.quad("bfacade", P(u0, cw, H + 0.08), P(u1, cw, H + 0.08), P(u1, cw * 0.4, H + 0.14), P(u0, cw * 0.4, H + 0.14), (nrm[0], nrm[1], 1), [(u0, 0), (u1, 0), (u1, .07), (u0, .07)], col, ex=ex)
            S.quad("bfacade", P(u0, cw * 0.4, H + 0.14), P(u1, cw * 0.4, H + 0.14), P(u1, -0.05, H + 0.14), P(u0, -0.05, H + 0.14), (0, 0, 1), uv(cw), col, ex=ex)


def floor_ledges(S, lot, col):
    """Thin (4 cm) plaster ledges at floor lines on some fronts, so facades are not one flat plane; French lots always (matches the painted band)."""
    typ, H, seed, fh = lot["typ"], lot["H"], lot["seed"], lot["floorH"]
    if typ == T_MOD or lot.get("whole"):
        return
    rr = random.Random(int(seed * 1000) + 66)
    fv = fvar_of(seed)
    if not (typ == T_FR or (typ in (T_TUBE, T_OLD, T_TT) and fv < 0.7 and rr.random() < 0.4)):
        return
    gh = GHT[typ]; mod = lot.get("_mod")
    w = rr.uniform(0.03, 0.05)
    c2 = tuple(int(c * 0.7) for c in col[:3]) + (255,)
    for e in lot["edges"]:
        if e["kind"] != K_FRONT or (mod and mod["i"] == e["i"]):
            continue
        a, t, nrm, L = e["a"], e["t"], e["nrm"], e["L"]
        ex = (seed, typ + 8 * K_TRIM, fh, min(L, 63.0))
        P = lambda u, ww, v: (a[0] + t[0] * u + nrm[0] * ww, a[1] + t[1] * u + nrm[1] * ww, v)
        base = gh
        while base < H - 0.9:
            for f0, f1, v0 in e["segs"]:
                if v0 > base:
                    continue
                u0, u1 = f0 * L, f1 * L
                S.quad("bfacade", P(u0, w, base - 0.02), P(u1, w, base - 0.02), P(u1, w, base + 0.12), P(u0, w, base + 0.12), (nrm[0], nrm[1], 0), [(u0, 0), (u1, 0), (u1, .14), (u0, .14)], col, ex=ex)
                S.quad("bfacade", P(u0, w, base + 0.12), P(u1, w, base + 0.12), P(u1, 0, base + 0.16), P(u0, 0, base + 0.16), (nrm[0], nrm[1], 1), [(u0, 0), (u1, 0), (u1, w), (u0, w)], col, ex=ex)
            base += fh


def step_extras(S, lot, a, b, t, nrm, L, mod, col, grid):
    """Terrace at the set-back level: floor slab, low parapet on the old front line, cheeks beside the receded floors."""
    sb, vs, H, typ = mod["sb"], mod["vs"], lot["H"], lot["typ"]
    seed, fh = lot["seed"], lot["floorH"]
    P = lambda u, w: (a[0] + t[0] * u + nrm[0] * w, a[1] + t[1] * u + nrm[1] * w)
    q0, q1, r1, r0 = P(0, 0), P(L, 0), P(L, -sb), P(0, -sb)
    S.quad("bfacade", (q0[0], q0[1], vs), (q1[0], q1[1], vs), (r1[0], r1[1], vs), (r0[0], r0[1], vs), (0, 0, 1), [(0, 0), (L, 0), (L, sb), (0, sb)],
           (150, 146, 138, 255), ex=(seed, typ + 8 * K_TRIM, fh, min(L, 63.0)))      # trim, not roof: no camo blotches in alleys
    exP = (seed, typ + 8 * K_PARAPET, fh, min(L, 63.0)); ph = 0.9
    wall_quad(S, a, b, vs, vs + ph, 0, L, col, exP); wall_quad(S, b, a, vs, vs + ph, 0, L, col, exP)
    w = 0.14
    S.quad("bfacade", (a[0], a[1], vs + ph), (b[0], b[1], vs + ph), (b[0] - nrm[0] * w, b[1] - nrm[1] * w, vs + ph), (a[0] - nrm[0] * w, a[1] - nrm[1] * w, vs + ph),
           (0, 0, 1), [(0, 0), (L, 0), (L, w), (0, w)], col, ex=exP)
    for u, sg in ((0.0, -1), (L, 1)):
        nb = grid.at((a[0] + t[0] * (u + sg * 0.15) - nrm[0] * sb * 0.5, a[1] + t[1] * (u + sg * 0.15) - nrm[1] * sb * 0.5), lot)
        if nb is not None and nb["H"] >= H - 0.05:
            continue
        v0 = vs if nb is None else max(vs, nb["H"])
        q, r = P(u, 0), P(u, -sb)
        S.quad("bfacade", (q[0], q[1], v0), (r[0], r[1], v0), (r[0], r[1], H), (q[0], q[1], H), (t[0] * sg, t[1] * sg, 0), [(0, v0), (sb, v0), (sb, H), (0, H)], col,
               ex=(seed, typ + 8 * K_SIDE, fh, min(L, 63.0)))


def parapet(S, lot, expo, ph):
    """Parapet on exposed front edges with uneven heights per 2-3 m run (outer face continues the wall, inner face + cap are plain trim)."""
    ring, H = lot["ring"], lot["H"]
    col = (*lot["col"], 255)
    n = len(ring)
    rr = random.Random(int(lot["seed"] * 1000) + 9)
    for i in range(n):
        if not expo[i]:
            continue
        a, b = ring[i], ring[(i + 1) % n]
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        ex = (lot["seed"], lot["typ"] + 8 * K_PARAPET, lot["floorH"], min(L, 63.0))
        nx, ny = (b[1] - a[1]) / L, -(b[0] - a[0]) / L
        t = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        nrun = max(1, int(L / 2.4))
        hs = [max(0.25, ph * rr.uniform(0.55, 1.45)) for _ in range(nrun)]
        w = 0.14
        for k in range(nrun):
            f0, f1 = k / nrun, (k + 1) / nrun
            pa = (a[0] + (b[0] - a[0]) * f0, a[1] + (b[1] - a[1]) * f0); pb = (a[0] + (b[0] - a[0]) * f1, a[1] + (b[1] - a[1]) * f1)
            hh = hs[k]
            ta, tb = (rr.uniform(-0.04, 0.04), rr.uniform(-0.04, 0.04)) if BH5.ON else (0.0, 0.0)      # BH5: cap tilted per run (uneven top)
            ha, hb = max(0.15, hh + ta), max(0.15, hh + tb)
            S.quad("bfacade", (pa[0], pa[1], H), (pb[0], pb[1], H), (pb[0], pb[1], H + hb), (pa[0], pa[1], H + ha), (nx, ny, 0),
                   [(f0 * L, H), (f1 * L, H), (f1 * L, H + hb), (f0 * L, H + ha)], col, ex=ex)
            S.quad("bfacade", (pb[0], pb[1], H), (pa[0], pa[1], H), (pa[0], pa[1], H + ha), (pb[0], pb[1], H + hb), (-nx, -ny, 0),
                   [(f0 * L, H), (f1 * L, H), (f1 * L, H + ha), (f0 * L, H + hb)], col, ex=ex)
            S.quad("bfacade", (pa[0], pa[1], H + ha), (pb[0], pb[1], H + hb), (pb[0] - nx * w, pb[1] - ny * w, H + hb), (pa[0] - nx * w, pa[1] - ny * w, H + ha),
                   (0, 0, 1), [(0, 0), (L / nrun, 0), (L / nrun, w), (0, w)], col, ex=ex)
            if k + 1 < nrun and abs(hs[k + 1] - hh) > 0.02:
                lo, hi = H + min(hh, hs[k + 1]), H + max(hh, hs[k + 1])
                S.quad("bfacade", (pb[0], pb[1], lo), (pb[0] - nx * w, pb[1] - ny * w, lo), (pb[0] - nx * w, pb[1] - ny * w, hi), (pb[0], pb[1], hi),
                       (t[0] * (1 if hh > hs[k + 1] else -1), t[1] * (1 if hh > hs[k + 1] else -1), 0), [(0, 0), (w, 0), (w, hi - lo), (0, hi - lo)], col, ex=ex)


def roof_poly(S, lot, z, rtype, col, ofs=0.0):
    ring = lot["ring"]
    ux, uy = lot["obb"][2], lot["obb"][3]
    verts, tris = S.tess(ring, [])
    for i, j, k in tris:
        p = [(verts[q][0], verts[q][1], z) for q in (i, j, k)]
        ax, ay = p[1][0] - p[0][0], p[1][1] - p[0][1]; bx, by = p[2][0] - p[0][0], p[2][1] - p[0][1]
        if ax * by - ay * bx < 0:
            p = [p[0], p[2], p[1]]
        uv = [(q[0] * ux + q[1] * uy, -q[0] * uy + q[1] * ux) for q in p]
        S.tri("broof", p, uv, (*col, 255), ex=(lot["seed"], rtype, lot.get("_wx", 0.3), 0.0))


def pitched(S, lot, rtype, col, slope_deg, hip, H, gab=1, down=False):
    """Gable/hip roof over a convex lot: ridge along the long axis of its oriented box. Real geometry, one quad per facet.
    gab: 1 all facets, 0 skip vertical gable triangles, 2 only them (D31 massing.roof_pitched). down: facets face down (soffit)."""
    ring = lot["ring"]
    cx, cy, ux, uy, L, W = lot["obb"]
    vx, vy = -uy, ux
    ts = [(p[0] - cx) * ux + (p[1] - cy) * uy for p in ring]; vs = [(p[0] - cx) * vx + (p[1] - cy) * vy for p in ring]
    half = (max(vs) - min(vs)) / 2; vm = (max(vs) + min(vs)) / 2
    peak = math.tan(math.radians(slope_deg)) * half
    t0, t1 = min(ts), max(ts)
    r0, r1 = (t0 + half, t1 - half) if hip else (t0, t1)
    if r0 > r1:
        r0 = r1 = (t0 + t1) / 2
    ex = (lot["seed"], rtype, lot.get("_wx", 0.3), 0.0)
    cl = (*col, 255)

    def R(t):
        t = max(r0, min(r1, t))
        return (cx + ux * t + vx * vm, cy + uy * t + vy * vm, H + peak)
    n = len(ring)

    def uvs(pts, a, b):
        e = (b[0] - a[0], b[1] - a[1], b[2] - a[2]); el = math.sqrt(e[0] ** 2 + e[1] ** 2 + e[2] ** 2) or 1.0
        e = (e[0] / el, e[1] / el, e[2] / el); out = []
        for p in pts:
            d = (p[0] - a[0], p[1] - a[1], p[2] - a[2]); u = d[0] * e[0] + d[1] * e[1] + d[2] * e[2]
            pr = (d[0] - e[0] * u, d[1] - e[1] * u, d[2] - e[2] * u)
            out.append((u, math.sqrt(pr[0] ** 2 + pr[1] ** 2 + pr[2] ** 2)))
        return out
    for i in range(n):
        a, b = ring[i], ring[(i + 1) % n]
        el = math.hypot(b[0] - a[0], b[1] - a[1])
        if el < 0.05:
            continue
        pa, pb = (a[0], a[1], H), (b[0], b[1], H)
        ra, rb = R(ts[i]), R(ts[(i + 1) % n])
        hint = ((b[1] - a[1]) / el, -(b[0] - a[0]) / el, 0.4)
        if down:
            hint = (-hint[0], -hint[1], -0.4)
        tri = math.dist(ra, rb) < 0.02
        if gab != 1:
            vert = tri and abs((ra[0] - a[0]) * hint[0] + (ra[1] - a[1]) * hint[1]) < 0.05
            if (gab == 0) == vert:
                continue
        if tri:
            S.tri_hint("broof", [pa, pb, ra], uvs([pa, pb, ra], pa, pb), cl, hint, ex)
        else:
            S.quad("broof", pa, pb, rb, ra, hint, uvs([pa, pb, rb, ra], pa, pb), cl, ex=ex)


def rooftop_room(S, lot, H, rng, rt_col, k=1.0):
    """k scales the room (BH5: lift / plant rooms of towers are 1.4-2x)."""
    cx, cy, ux, uy, L, W = lot["obb"]
    if W < 3.2 or L < 5.5:
        return 0.0
    rw = min(W - 1.0, rng.uniform(2.2, 3.2) * k); rl = min(L - 1.5, rng.uniform(2.4, 3.6) * k)
    t = rng.choice([-1, 1]) * (L / 2 - rl / 2 - 0.4)
    vx, vy = -uy, ux
    px, py = cx + ux * t, cy + uy * t
    cs = [(px + ux * a + vx * b, py + uy * a + vy * b) for a, b in ((-rl / 2, -rw / 2), (rl / 2, -rw / 2), (rl / 2, rw / 2), (-rl / 2, rw / 2))]
    if not all(O.pip(c, lot["ring"]) for c in cs):
        return 0.0
    h = rng.uniform(2.3, 2.7) * (1.0 + 0.3 * (k - 1.0))
    lot["room"] = {"cs": cs, "h": h, "u": (ux, uy)}
    lot.setdefault("occ", []).append((px, py, math.hypot(rl, rw) / 2 + 0.3))
    col = (*lot["col"], 255)
    for i in range(4):
        a, b = cs[i], cs[(i + 1) % 4]
        L2 = math.hypot(b[0] - a[0], b[1] - a[1])
        wall_quad(S, a, b, H, H + h, 0, L2, col, ((lot["seed"] + 3.75) % 64.0, STYLE_UTIL + 8 * K_SIDE, 3.0, min(L2, 63.0)))
    ring = [(c[0], c[1]) for c in cs]
    fake = {"ring": ring, "obb": (px, py, ux, uy, rl, rw), "seed": lot["seed"], "_wx": lot.get("_wx", 0.3)}
    if rng.random() < 0.6:
        pitched(S, fake, RT_TON, rt_col, 10, False, H + h)
    else:
        roof_poly(S, fake, H + h, RT_FLAT, (186, 184, 178))
    return h


def addon_room(S, lot, H, rng):
    """Cơi nới: an extra, differently coloured box on part of a flat roof (offset to one side, own width/height, tôn or flat lid)."""
    cx, cy, ux, uy, L, W = lot["obb"]
    if W < 3.6 or L < 6.0 or lot["area"] < 50:
        return False
    vx, vy = -uy, ux
    for _ in range(10):
        aw = rng.uniform(0.5, 0.85) * (W - 0.8); al = rng.uniform(2.6, max(2.7, min(5.5, L * 0.6)))
        t = rng.uniform(-1, 1) * max(0.0, L / 2 - al / 2 - 0.3); s_ = rng.uniform(-1, 1) * max(0.0, W / 2 - aw / 2 - 0.3)
        px, py = cx + ux * t + vx * s_, cy + uy * t + vy * s_
        cs = [(px + ux * p + vx * q, py + uy * p + vy * q) for p, q in ((-al / 2, -aw / 2), (al / 2, -aw / 2), (al / 2, aw / 2), (-al / 2, aw / 2))]
        if not all(O.pip(c, lot["ring"]) and O.ring_dist(c, lot["ring"]) > 0.3 for c in cs):
            continue
        if any(math.hypot(px - ox, py - oy) < orr + math.hypot(al, aw) / 2 for ox, oy, orr in lot.get("occ", [])):
            continue
        h = rng.uniform(2.5, 3.1)
        wc = (*(jit(wch(rng, WALL_PAL[lot["typ"]]), rng, 0.05) if rng.random() < 0.7 else lot["col"]), 255)
        for i in range(4):
            p, q = cs[i], cs[(i + 1) % 4]
            L2 = math.hypot(q[0] - p[0], q[1] - p[1])
            wall_quad(S, p, q, H, H + h, 0, L2, wc, ((lot["seed"] + 5.25) % 64.0, STYLE_UTIL + 8 * K_SIDE, 3.0, min(L2, 63.0)))
        fake = {"ring": cs, "obb": (px, py, ux, uy, al, aw), "seed": lot["seed"], "_wx": lot.get("_wx", 0.5)}
        if rng.random() < 0.65:
            pitched(S, fake, RT_TON, jit(wch(rng, TON_COLS), rng, 0.06), rng.uniform(6, 14), False, H + h)
        else:
            roof_poly(S, fake, H + h, RT_FLAT, (150, 148, 142))
        lot["room"] = {"cs": cs, "h": h, "u": (ux, uy)}
        lot.setdefault("occ", []).append((px, py, math.hypot(al, aw) / 2 + 0.3))
        return True
    return False


def tank(S, lot, H, rng, k=1.0, stand=0.5):
    cx, cy, ux, uy, L, W = lot["obb"]
    for _ in range(6):
        t = rng.uniform(-L / 2 + 1, L / 2 - 1); s = rng.uniform(-W / 2 + 0.8, W / 2 - 0.8)
        p = (cx + ux * t - uy * s, cy + uy * t + ux * s)
        if O.pip(p, lot["ring"]) and all(O.pip((p[0] + dx, p[1] + dy), lot["ring"]) for dx, dy in ((0.7, 0), (-0.7, 0), (0, 0.7), (0, -0.7))):
            break
    else:
        return
    col = rng.choice([(200, 205, 210, 255), (70, 110, 175, 255), (190, 195, 198, 255), (235, 235, 230, 255)])
    r, h = rng.uniform(0.45, 0.62) * k, rng.uniform(0.9, 1.3) * k
    lot.setdefault("occ", []).append((p[0], p[1], 1.0 * k))
    nseg = 6 if k <= 1.0 else 8
    ang = [2 * math.pi * k / nseg for k in range(nseg)]
    top = [(p[0] + r * math.cos(a), p[1] + r * math.sin(a), H + stand + h) for a in ang]
    bot = [(q[0], q[1], H + stand) for q in top]
    for k in range(nseg):
        j = (k + 1) % nseg
        am = (ang[k] + ang[j]) / 2
        S.quad("paint", bot[k], bot[j], top[j], top[k], (math.cos(am), math.sin(am), 0), None, col)
    for k in range(1, nseg - 1):
        S.tri("paint", [top[0], top[k], top[k + 1]], [(0, 0)] * 3, [tuple(int(c * 0.9) for c in col[:3]) + (255,)] * 3)
    for dx in (-0.35, 0.35):   # two stand legs (flat boxes: cheap)
        S.quad("paint", (p[0] + dx, p[1] - 0.3, H), (p[0] + dx, p[1] + 0.3, H), (p[0] + dx, p[1] + 0.3, H + stand), (p[0] + dx, p[1] - 0.3, H + stand), None, None, (90, 90, 90, 255))
    if stand > 0.9:                                            # D31: tall steel stand -> cross brace + platform plate (reads at distance)
        S.quad("paint", (p[0] - 0.35, p[1], H + 0.2), (p[0] + 0.35, p[1], H + stand * 0.8), (p[0] + 0.35, p[1], H + stand * 0.8 + 0.06), (p[0] - 0.35, p[1], H + 0.26), None, None, (90, 90, 90, 255))
        S.quad("paint", (p[0] - 0.5, p[1] - 0.45, H + stand), (p[0] + 0.5, p[1] - 0.45, H + stand), (p[0] + 0.5, p[1] + 0.45, H + stand), (p[0] - 0.5, p[1] + 0.45, H + stand), (0, 0, 1), None, (80, 80, 78, 255))


def lot_roof(S, lot, expo):
    rng = random.Random(int(lot["seed"] * 1000) + 5)
    lot["_wx"] = random.Random(int(lot["seed"] * 1000) + 77).random() ** 0.8      # weathering 0..1 -> broof _BA.z
    typ, H, rt = lot["typ"], lot["H"], lot["rtype"]
    ring = lot["ring"]
    if rt == RT_TILE:
        col = RO.col(lot, jit(wch(rng, TILE_COLS), rng, 0.05))
        slope = rng.uniform(28, 34) if typ in (T_FR, T_OLD) else rng.uniform(24, 30)
        lot["_rcol"], lot["_slope"] = col, slope
        hip = typ == T_FR or rng.random() < 0.4
        if M.ON and typ != T_MOD:
            M.roof_pitched(S, lot, RT_TILE, col, slope, hip, H, random.Random(int(lot["seed"] * 1000) + 3103), BG_SELF)
        else:
            pitched(S, lot, RT_TILE, col, slope, hip, H)
        return
    if rt == RT_TON:
        col = RO.col(lot, jit(wch(rng, TON_COLS), rng, 0.06))
        slope = rng.uniform(10, 22)
        lot["_rcol"], lot["_slope"] = col, slope
        hip = rng.random() < 0.3
        if M.ON and typ != T_MOD:
            rd = random.Random(int(lot["seed"] * 1000) + 3107)
            if typ == T_TUBE and rd.random() < 0.5:
                M.raised_ton(S, lot, expo, rd, BG_SELF, col, slope, hip)      # mái tôn chống nóng on posts
            else:
                M.roof_pitched(S, lot, RT_TON, col, slope, hip, H, rd, BG_SELF)
        else:
            pitched(S, lot, RT_TON, col, slope, hip, H)
        return
    if M.ON and typ == T_TUBE:
        tube_flat_roof(S, lot, expo)
        return
    # flat roof (concrete / garden): parapet on exposed fronts, clutter
    ph = 0.0
    if (rng.random() < 0.55 or (BH5.ON and typ == T_MOD and lot["floors"] >= 8)) and typ != T_OLD:
        ph = rng.uniform(0.4, 1.3) if typ != T_MOD else 1.1
        parapet(S, lot, expo, ph)
    roof_poly(S, lot, H, rt, RO.col(lot, jit(wch(rng, FLAT_COLS), rng, 0.05)))
    if lot["area"] < 40:
        return
    if typ == T_MOD:
        if BH5.ON and lot["floors"] >= 5 and lot["area"] > 110:      # BH5: lift/plant room + water tank(s) on every tower roof
            big = 1.0 + min(0.9, max(0.0, (lot["floors"] - 6) / 14.0)) + min(0.3, lot["area"] / 3000.0)
            if rng.random() < 0.8:
                rooftop_room(S, lot, H, rng, (170, 168, 162), big)
            for _ in range(1 + (lot["area"] > 400)):
                if rng.random() < 0.65:
                    tank(S, lot, H, rng, 1.0 + 0.6 * (big - 1.0))
            return
        if lot["area"] > 120:
            for _ in range(rng.randint(1, 2)):
                tank(S, lot, H, rng) if rng.random() < 0.3 else None
        return
    if typ in (T_TUBE, T_TT, T_OLD) and rng.random() < 0.4 and addon_room(S, lot, H, rng):
        pass
    elif rng.random() < 0.3 and typ in (T_TUBE, T_TT):
        rooftop_room(S, lot, H, rng, jit(wch(rng, TON_COLS), rng, 0.06))
    if rng.random() < 0.45:
        tank(S, lot, H, rng)
    if typ == T_TT and rng.random() < 0.4:
        tank(S, lot, H, rng)


def tube_flat_roof(S, lot, expo):
    """D31 flat roof of a tube lot: terrace parapet (mostly), tum floor at the back (78 %), else the old cơi nới / room; tanks, some on tall stands."""
    rd = random.Random(int(lot["seed"] * 1000) + 3105)
    H = lot["H"]
    if rd.random() < 0.8:
        parapet(S, lot, expo, rd.uniform(0.5, 1.2))
    roof_poly(S, lot, H, lot["rtype"], RO.col(lot, jit(wch(rd, FLAT_COLS), rd, 0.05)))
    if lot["area"] < 40:
        return
    t = M.tum(S, lot, H, rd, BG_SELF) if rd.random() < 0.78 else None
    if t is None:
        if not (rd.random() < 0.45 and addon_room(S, lot, H, rd)) and rd.random() < 0.35:
            rooftop_room(S, lot, H, rd, jit(wch(rd, TON_COLS), rd, 0.06))
    if t is not None and t["flat"] and rd.random() < 0.55:
        tank(S, {"obb": t["obb"], "ring": t["cs"]}, t["top"], rd)        # tank on the tum lid: lifts the skyline
    elif rd.random() < 0.5:
        tank(S, lot, H, rd, stand=rd.uniform(1.4, 2.6) if rd.random() < 0.45 else 0.5)


def lot_cornice(S, lot):
    """French cornice: a thin projecting band along the top of exposed front walls."""
    ring, H = lot["ring"], lot["H"]
    col = (*lot["col"], 255)
    n = len(ring)
    for i in range(n):
        a, b = ring[i], ring[(i + 1) % n]
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        if L < 3.0:
            continue
        nx, ny = (b[1] - a[1]) / L, -(b[0] - a[0]) / L
        mid = ((a[0] + b[0]) / 2 + nx * 0.2, (a[1] + b[1]) / 2 + ny * 0.2)
        if lot.get("_grid") is not None and lot["_grid"].at(mid, lot) is not None:
            continue
        ex = (lot["seed"], T_FR + 8 * K_TRIM, lot["floorH"], min(L, 63.0))
        w = 0.28; h0, h1 = H - 0.45, H
        pa, pb = (a[0] + nx * w, a[1] + ny * w), (b[0] + nx * w, b[1] + ny * w)
        S.quad("bfacade", (pa[0], pa[1], h0), (pb[0], pb[1], h0), (pb[0], pb[1], h1), (pa[0], pa[1], h1), (nx, ny, 0), [(0, 0), (L, 0), (L, .45), (0, .45)], col, ex=ex)
        S.quad("bfacade", (a[0], a[1], h1), (b[0], b[1], h1), (pb[0], pb[1], h1), (pa[0], pa[1], h1), (0, 0, 1), [(0, 0), (L, 0), (L, w), (0, w)], col, ex=ex)
        S.quad("bfacade", (a[0], a[1], h0), (b[0], b[1], h0), (pb[0], pb[1], h0), (pa[0], pa[1], h0), (0, 0, -1), [(0, 0), (L, 0), (L, w), (0, w)], col, ex=ex)


# ------------------------------------------------------------------ BH5: structure for modern towers and apartment blocks (cheap far geometry)
def _pseudo_edges(ring, v0):
    n = len(ring); out = []
    for i in range(n):
        a, b = ring[i], ring[(i + 1) % n]
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        if L < 0.5:
            continue
        t = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        out.append({"i": i, "a": a, "b": b, "L": L, "t": t, "nrm": (t[1], -t[0]), "kind": K_FRONT, "segs": [(0.0, 1.0, v0)]})
    return out


def tower_bands(S, lot, col, edges, zlo, zhi):
    """Slab-edge bands at the floor lines of a modern block (6-14 cm proud, 0.4-0.7 m high, own tint) between zlo and zhi: the window strips read as
    recessed between them. 4 triangles per band and wall run; every 2nd floor on very tall blocks."""
    typ, seed, fh = lot["typ"], lot["seed"], lot["floorH"]
    if not BH5.ON or typ != T_MOD or lot.get("whole") or lot["floors"] < 5:
        return
    rr = random.Random(int(seed * 1000) + 88)
    step = 1 if lot["floors"] <= 14 else 2
    dep = rr.uniform(0.07, 0.14); bh = rr.uniform(0.38, 0.62)
    tone = rr.choice((1.10, 0.62, 1.22, 0.85, 1.0))
    bc = tuple(max(0, min(255, int(c * tone))) for c in col[:3]) + (255,)
    gh = GHT[typ]
    k0 = rr.randrange(step)
    for e in edges:
        a, t, nrm, L = e["a"], e["t"], e["nrm"], e["L"]
        if L < 2.0:
            continue
        ex = (seed, typ + 8 * K_TRIM, fh, min(L, 63.0))
        P = lambda u, ww, v: (a[0] + t[0] * u + nrm[0] * ww, a[1] + t[1] * u + nrm[1] * ww, v)
        i = k0
        while True:
            z = gh + i * fh
            i += step
            if z + 0.1 > zhi - 0.3:
                break
            if z < max(zlo, gh * 0.9):
                continue
            for f0, f1, v0 in e["segs"]:
                if v0 > z - bh:
                    continue
                u0, u1 = f0 * L, f1 * L
                S.quad("bfacade", P(u0, dep, z - bh), P(u1, dep, z - bh), P(u1, dep, z + 0.08), P(u0, dep, z + 0.08), (nrm[0], nrm[1], 0),
                       [(u0, 0), (u1, 0), (u1, bh + .08), (u0, bh + .08)], bc, ex=ex)
                S.quad("bfacade", P(u0, 0, z + 0.08), P(u1, 0, z + 0.08), P(u1, dep, z + 0.08), P(u0, dep, z + 0.08), (0, 0, 1),
                       [(u0, 0), (u1, 0), (u1, dep), (u0, dep)], bc, ex=ex)


def apartment_balconies(S, lot, col):
    """Balcony slabs with a solid front rail on apartment blocks (collective housing; modern blocks of 5-14 floors with the balcony variant): one slab per
    chosen bay and floor, 1.0-1.3 m deep. 6 triangles per balcony."""
    typ, H, seed, fh = lot["typ"], lot["H"], lot["seed"], lot["floorH"]
    if not BH5.ON or lot.get("whole") or lot["floors"] < 4:
        return
    if not (typ == T_TT or (typ == T_MOD and 5 <= lot["floors"] <= 14 and fvar_of(seed) > 0.5)):
        return
    rr = random.Random(int(seed * 1000) + 99)
    gh = GHT[typ]; dep = rr.uniform(1.0, 1.3)
    sc = tuple(max(0, min(255, int(c * 0.9))) for c in col[:3]) + (255,)
    rc = tuple(max(0, min(255, int(c * rr.choice((0.7, 1.12, 0.5))))) for c in col[:3]) + (255,)
    nfl = 0
    for e in lot["edges"]:
        if e["kind"] != K_FRONT or e["L"] < 5.0:
            continue
        a, t, nrm, L = e["a"], e["t"], e["nrm"], e["L"]
        ex = (seed, typ + 8 * K_TRIM, fh, min(L, 63.0))
        P = lambda u, ww, v: (a[0] + t[0] * u + nrm[0] * ww, a[1] + t[1] * u + nrm[1] * ww, v)
        nb = max(2, int(L / 3.3)); bw = L / nb
        pick = [rr.random() < 0.55 for _ in range(nb)]
        k = 0
        z = gh
        while z + fh * 0.6 < H:
            for j in range(nb):
                if not pick[(j + k) % nb] or (j + k) % 2:
                    continue
                u0, u1 = j * bw + bw * 0.14, (j + 1) * bw - bw * 0.14
                if not any(f0 * L <= u0 and u1 <= f1 * L and v0 <= z for f0, f1, v0 in e["segs"]):
                    continue
                S.quad("bfacade", P(u0, 0, z), P(u1, 0, z), P(u1, dep, z), P(u0, dep, z), (0, 0, -1), [(u0, 0), (u1, 0), (u1, dep), (u0, dep)], sc, ex=ex)
                S.quad("bfacade", P(u0, dep, z - 0.16), P(u1, dep, z - 0.16), P(u1, dep, z + 0.04), P(u0, dep, z + 0.04), (nrm[0], nrm[1], 0),
                       [(u0, 0), (u1, 0), (u1, .2), (u0, .2)], sc, ex=ex)
                S.quad("bfacade", P(u0, dep - 0.03, z + 0.04), P(u1, dep - 0.03, z + 0.04), P(u1, dep - 0.03, z + 0.95), P(u0, dep - 0.03, z + 0.95), (nrm[0], nrm[1], 0),
                       [(u0, 0), (u1, 0), (u1, .9), (u0, .9)], rc, ex=ex)
                nfl += 1
            z += fh; k += 1


def tower_setback(lot):
    """Crown of a tall convex modern block: the top 2-3 floors are set back 1.5-3 m. -> (ring2, H1) or None."""
    if not BH5.ON or lot["typ"] != T_MOD or lot.get("whole") or lot["floors"] < 10 or not lot["convex"] or lot["rtype"] != RT_FLAT or lot["area"] < 160:
        return None
    rr = random.Random(int(lot["seed"] * 1000) + 123)
    if rr.random() > 0.6:
        return None
    cx, cy, ux, uy, L, W = lot["obb"]
    if min(L, W) < 11.0:
        return None
    nup = 3 if lot["floors"] >= 18 else 2
    inset = rr.uniform(1.5, min(3.0, min(L, W) * 0.2))
    sl, sw = 1.0 - 2 * inset / L, 1.0 - 2 * inset / W
    vx, vy = -uy, ux
    ring2 = []
    for p in lot["ring"]:
        a = (p[0] - cx) * ux + (p[1] - cy) * uy; b = (p[0] - cx) * vx + (p[1] - cy) * vy
        a *= sl; b *= sw
        ring2.append((cx + ux * a + vx * b, cy + uy * a + vy * b))
    return ring2, lot["H"] - nup * lot["floorH"]


def crown(S, lot, ring2, H1, Htop, expo):
    """Upper block of a set-back tower on ring2 from H1 to Htop: walls (same facade shader attributes, continuing floors), bands, roof."""
    col = (*lot["col"], 255); seed, typ, fh = lot["seed"], lot["typ"], lot["floorH"]
    n = len(ring2)
    for i in range(n):
        a, b = ring2[i], ring2[(i + 1) % n]
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        if L < 0.3:
            continue
        wall_rows(S, a, b, H1, Htop, 0.0, L, col, (seed, typ + 8 * K_FRONT, fh, min(L, 63.0)))
    ed = _pseudo_edges(ring2, H1)
    tower_bands(S, lot, col, ed, H1, Htop)
    M2.modern_depth(S, lot, ed, H1, Htop)
    r0, o0, h0 = lot["ring"], lot["obb"], lot["H"]
    lot["ring"], lot["obb"], lot["H"] = ring2, obb(ring2), Htop
    lot["_sbring"], lot["_sbobb"] = ring2, lot["obb"]
    lot_roof(S, lot, [True] * n)
    lot["ring"], lot["obb"], lot["H"] = r0, o0, h0



def gen_lot(S, lot, grid, rg):
    lot["_grid"] = grid
    if lot["typ"] == T_TUBE and not lot.get("whole") and lot["floors"] >= (2 if M2.ON else 3) and fvar_of(lot["seed"]) < 0.45:
        lot["_feat"] = random.Random(int(lot["seed"] * 1000) + 4242).choices(["cant", "step", "encl", None], M2.FEAT_W if M2.ON else [30, 18, 34, 18])[0]
        if lot["_feat"] == "step" and lot["floors"] < 4:
            lot["_feat"] = "encl"
    sb = tower_setback(lot)
    if sb:                                   # BH5: crown set back; the lower block is lot_walls up to H1, the crown follows
        ring2, H1 = sb
        Htop = lot["H"]; lot["H"] = H1
        lot["_sbH"] = Htop                       # [glass] modernfacade.roof_screen: podium roof gets no screen
        expo = lot_walls(S, lot, grid, rg)
        rr = random.Random(int(lot["seed"] * 1000) + 5)
        parapet(S, lot, expo, 0.9)
        roof_poly(S, lot, H1, RT_FLAT, RO.col(lot, jit(wch(rr, FLAT_COLS), rr, 0.05)))
        lot["H"] = Htop
        crown(S, lot, ring2, H1, Htop, expo)
        return
    expo = lot_walls(S, lot, grid, rg)
    mod = lot.get("_mod")
    if mod and mod["k"] == "step":     # roof + roof parts sit on the set-back plan
        ring0, obb0 = lot["ring"], lot["obb"]
        i = mod["i"]; n = len(ring0)
        e = next(e for e in lot["edges"] if abs(e["a"][0] - ring0[i][0]) < 1e-6 and abs(e["a"][1] - ring0[i][1]) < 1e-6)
        nrm = e["nrm"]
        r2 = list(ring0)
        for j in (i, (i + 1) % n):
            r2[j] = (ring0[j][0] - nrm[0] * mod["sb"], ring0[j][1] - nrm[1] * mod["sb"])
        lot["ring"], lot["obb"] = r2, obb(r2)
        lot_roof(S, lot, expo)
        lot["ring"], lot["obb"] = ring0, obb0
    else:
        import frenchdepth as FD                  # [frenchdepth] French lots: real pilasters / cornices / piers + mansard with dormers
        if not FD.build(S, lot, expo, BG_SELF):   # [frenchdepth] True = roof drawn there (pipeline/frenchdepth.py)
            lot_roof(S, lot, expo)
    if lot["typ"] == T_FR:
        lot_cornice(S, lot)


def pin_range(S, x, y):
    """Two zero-area triangles (underground) whose seed (ex.x) is 0 and 16383/256: every Draco primitive then quantises ex over exactly
    0..16383/256 with step 1/256, so grid seeds / floor heights reach the shader bit-exact (windows port in wlayout.py relies on it)."""
    hi = 16383.0 / 256.0
    for mat in ("bfacade", "broof"):
        S.tri(mat, [(x, y, -9.0), (x + 0.001, y, -9.0), (x, y + 0.001, -9.0)], [(0, 0), (0, 0), (0, 0)], [(128, 128, 128, 255)] * 3,
              ex=None)
        S.ex[-3:] = [(0.0, 0.0, 0.0, 1.0), (hi, 0.0, 0.0, 1.0), (0.0, 0.0, 0.0, 1.0)]


import sys as _sys  # noqa: E402
BG_SELF = _sys.modules[__name__]      # massing.py takes this module (no import cycle at load time)
