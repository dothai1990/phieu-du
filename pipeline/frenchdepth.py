"""French colonial depth (2026-12-28, review_1228 issue #1: French buildings read as flat painted boxes).

Real relief + roofs for every French lot (typ T_FR, not `whole`), deterministic from the lot seed (own rng streams, bldg rng untouched):
  build(S, lot, expo, BG)   city layer, called once per lot from bldg.gen_lot (block `[frenchdepth]`) instead of lot_roof:
                            walls() relief, then mansard() + dormers(); returns True when it drew the roof (else bldg draws lot_roof).
  near_crowns(N, lot, e)    near layer: keystones / hoods with consoles / pediments over main-floor window units (neardetail `[frenchdepth]`).
Bay layout = the shader French layout (buildingmat.js facade0: bwid = max(L/max(2, round(L/3.5)), 2.6), nb = round(L/bwid), bw = L/nb),
so pilasters, ground piers and dormers sit on the painted window columns. FDEPTH=0 = no change at all. Design: data/work/french_1228/README.md.
"""
import math
import os
import random

import numpy as np

ON = os.environ.get("FDEPTH", "1") != "0"
T_FR = 2
K_FRONT, K_SIDE, K_TRIM = 0, 1, 2
RT_FLAT, RT_TILE = 0, 2
GH_FR = 4.5                                  # shader French ground-floor height
WHITE = (238, 232, 216)
SLATE = [(66, 70, 76), (80, 82, 86), (58, 64, 72), (72, 74, 78)]
TERRA = [(150, 84, 58), (160, 98, 66)]
ZINC = (118, 122, 124)
GLASS = (40, 46, 52)
STATS = {"lots": 0, "mansard": 0, "dormers": 0, "tris": 0, "crowns": 0}
MANSARD_AREA, MANSARD_H, MANSARD_P = 800.0, 12.0, 0.5   # mansard only on big French lots (m², m), half of them; others keep the tile roof (2026-12-28)


def frac32(seed, k):
    x = np.float32(np.float32(seed) * np.float32(k))
    return float(x - np.floor(x))


def is_french(lot):
    return ON and lot.get("typ") == T_FR and not lot.get("whole")


def _mix(c, d, k):
    return tuple(max(0, min(255, int(c[i] * (1 - k) + d[i] * k))) for i in range(3))


def _sh(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c[:3])


def _c4(c):
    return (int(c[0]), int(c[1]), int(c[2]), 255)


def layout(L):
    Ls = min(L, 63.0)
    bwid = max(Ls / max(2.0, math.floor(Ls / 3.5 + 0.5)), 2.6)
    nb = max(1, int(math.floor(Ls / bwid + 0.5)))
    return nb, Ls / nb


def _P(e, u, w, z):
    a, t, n = e["a"], e["t"], e["nrm"]
    return (a[0] + t[0] * u + n[0] * w, a[1] + t[1] * u + n[1] * w, z)


def box(S, e, u0, u1, w0, w1, z0, z1, col, ex, bottom=False, top=True, ends=True):
    """Box in the edge frame (u along, w out, z up): front, ends, top, optional soffit. Returns triangles."""
    t, n = e["t"], e["nrm"]
    c = _c4(col)
    P = lambda u, w, z: _P(e, u, w, z)
    S.quad("bfacade", P(u0, w1, z0), P(u1, w1, z0), P(u1, w1, z1), P(u0, w1, z1), (n[0], n[1], 0), [(u0, z0), (u1, z0), (u1, z1), (u0, z1)], c, ex=ex)
    tr = 2
    if ends:
        for u, sg in ((u0, -1), (u1, 1)):
            S.quad("bfacade", P(u, w0, z0), P(u, w1, z0), P(u, w1, z1), P(u, w0, z1), (t[0] * sg, t[1] * sg, 0), [(w0, z0), (w1, z0), (w1, z1), (w0, z1)], c, ex=ex)
        tr += 4
    if top:
        S.quad("bfacade", P(u0, w0, z1), P(u1, w0, z1), P(u1, w1, z1), P(u0, w1, z1), (0, 0, 1), [(u0, w0), (u1, w0), (u1, w1), (u0, w1)], c, ex=ex)
        tr += 2
    if bottom:
        S.quad("bfacade", P(u0, w0, z0), P(u1, w0, z0), P(u1, w1, z0), P(u0, w1, z0), (0, 0, -1), [(u0, w0), (u1, w0), (u1, w1), (u0, w1)], _c4(_sh(col, 0.72)), ex=ex)
        tr += 2
    return tr


def runs(e, z):
    """Merged free runs [(u0, u1)] of edge e at height z (segs = (f0, f1, v0): wall free above v0)."""
    L = e["L"]; out = []
    for f0, f1, v0 in e["segs"]:
        if v0 > z + 0.01:
            continue
        if out and abs(out[-1][1] - f0 * L) < 0.05:
            out[-1] = (out[-1][0], f1 * L)
        else:
            out.append((f0 * L, f1 * L))
    return out


def inside(rs, u0, u1):
    return any(a - 0.05 <= u0 and u1 <= b + 0.05 for a, b in rs)


def _ext(a, b, L, w):
    """Run ends at the edge ends reach past the corner by w (cornices of two fronts meet instead of leaving a notch)."""
    return (a - w if a < 0.05 else a), (b + w if b > L - 0.05 else b)


# ------------------------------------------------------------------ walls (city layer)
def walls(S, lot):
    H, seed = lot["H"], lot["seed"]
    fh = max(lot["floorH"], 2.5)
    if H < 5.0:
        return 0
    col = lot["col"][:3]
    tc = _mix(col, WHITE, 0.55)                                  # white-ish trim, tinted by the wall
    pcol = _mix(col, WHITE, 0.25)                                # pilasters a shade lighter than the wall
    base = _mix(_sh(col, 0.78), (150, 146, 138), 0.5)            # plinth: grey stone
    gh = GH_FR if H > GH_FR + 2.0 else None
    arcade = lot.get("fkit") == 1 and frac32(seed, 0.731) < 0.4  # = facadestyle.fit_seed / shader frGround arcade rule
    rec = lot.get("_rec")
    tris = 0
    for e in lot["edges"]:
        if e["kind"] != K_FRONT or e["L"] < 3.0 or not e["segs"]:
            continue
        L = e["L"]
        ex = (seed, T_FR + 8 * K_TRIM, lot["floorH"], min(L, 63.0))
        nb, bw = layout(L)
        r0 = runs(e, 0.0)
        for a, b in r0:                                          # plinth
            tris += box(S, e, a, b, 0.0, 0.07, 0.0, 0.5, base, ex)
        if gh:
            if not (rec and rec.get("i") == e["i"]):             # massing2 recessed shop front on this edge: no piers in front of it
                arc = arcade and L >= 14.0
                hw = bw * (0.36 if arc else 0.31)
                half = bw / 2 - hw - (0.0 if arc else 0.16)      # pier between two painted openings (+ their surround ring)
                pd, pz = (0.26, 0.0) if arc else (0.1, 0.5)
                if half > 0.1:
                    for k in range(nb + 1):
                        u0, u1 = max(0.0, k * bw - half), min(L, k * bw + half)
                        if u1 - u0 > 0.15 and inside(r0, u0, u1):
                            tris += box(S, e, u0, u1, 0.0, pd, pz, gh - 0.38, base if not arc else pcol, ex, top=False)
            for a, b in runs(e, gh - 0.4):                       # ground-floor cornice
                a, b = _ext(a, b, L, 0.24)
                tris += box(S, e, a, b, 0.0, 0.24, gh - 0.38, gh, tc, ex, bottom=True)
            fi = 1
            while gh + fi * fh < H - 1.0:                        # string course at every upper floor line
                z = gh + fi * fh
                for a, b in runs(e, z):
                    a, b = _ext(a, b, L, 0.12)
                    tris += box(S, e, a, b, 0.0, 0.12, z - 0.02, z + 0.16, tc, ex, bottom=True)
                fi += 1
        z0p, z1p = (gh if gh else 0.5), H - 0.95
        if z1p - z0p > 1.0:                                      # pilasters: ends + every 2nd bay line on long fronts (shader frUpper)
            cuts = [(0.0, 0.6), (L - 0.6, L)] + ([(k * bw - 0.2, k * bw + 0.2) for k in range(2, nb, 2)] if nb >= 4 else [])
            rp = runs(e, z0p)
            for u0, u1 in cuts:
                if inside(rp, u0, u1):
                    tris += box(S, e, u0, u1, 0.0, 0.13, z0p, z1p, pcol, ex, top=False)
                    tris += box(S, e, u0 - 0.06, u1 + 0.06, 0.0, 0.2, z1p, z1p + 0.22, tc, ex, bottom=True)
        for a, b in runs(e, H - 0.5):                            # heavy top cornice: bed moulding + corona (lot_cornice 28 cm sits between)
            a1, b1 = _ext(a, b, L, 0.18)
            tris += box(S, e, a1, b1, 0.0, 0.18, H - 0.52, H - 0.3, tc, ex, bottom=True, top=False)
            a2, b2 = _ext(a, b, L, 0.5)
            tris += box(S, e, a2, b2, 0.0, 0.5, H - 0.3, H, tc, ex, bottom=True)
    return tris


# ------------------------------------------------------------------ mansard roof (city layer)
def _area(r):
    return 0.5 * sum(r[i][0] * r[(i + 1) % len(r)][1] - r[(i + 1) % len(r)][0] * r[i][1] for i in range(len(r)))


def _seg_x(p1, p2, p3, p4):
    d = lambda a, b, c: (c[0] - a[0]) * (b[1] - a[1]) - (c[1] - a[1]) * (b[0] - a[0])
    d1, d2, d3, d4 = d(p3, p4, p1), d(p3, p4, p2), d(p1, p2, p3), d(p1, p2, p4)
    return d1 * d2 < 0 and d3 * d4 < 0


def offset_ring(ring, ds):
    """Ring with edge i moved inward by ds[i] (0 = stays). None when the result is degenerate (flipped edge, self-crossing, tiny)."""
    n = len(ring)
    sg = 1.0 if _area(ring) > 0 else -1.0
    T, N = [], []
    for i in range(n):
        a, b = ring[i], ring[(i + 1) % n]
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        t = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        T.append(t); N.append((-t[1] * sg, t[0] * sg))           # inward normal
    out = []
    for i in range(n):
        j = (i - 1) % n
        pj = (ring[i][0] + N[j][0] * ds[j], ring[i][1] + N[j][1] * ds[j])
        pi = (ring[i][0] + N[i][0] * ds[i], ring[i][1] + N[i][1] * ds[i])
        cr = T[j][0] * T[i][1] - T[j][1] * T[i][0]
        if abs(cr) < 0.05:
            p = pi if ds[i] >= ds[j] else pj
        else:
            s = ((pi[0] - pj[0]) * T[i][1] - (pi[1] - pj[1]) * T[i][0]) / cr
            p = (pj[0] + T[j][0] * s, pj[1] + T[j][1] * s)
        if math.hypot(p[0] - ring[i][0], p[1] - ring[i][1]) > 3.0 * max(ds[i], ds[j]) + 0.01:
            return None
        out.append(p)
    a0, a1 = _area(ring), _area(out)
    if a1 * a0 <= 0 or abs(a1) < 0.3 * abs(a0):
        return None
    for i in range(n):
        a, b = out[i], out[(i + 1) % n]
        if (b[0] - a[0]) * T[i][0] + (b[1] - a[1]) * T[i][1] < 0.2:
            return None
    if n <= 48:
        for i in range(n):
            for k in range(i + 2, n):
                if i == 0 and k == n - 1:
                    continue
                if _seg_x(out[i], out[(i + 1) % n], out[k], out[(k + 1) % n]):
                    return None
    return out


def _clean(ring, cut):
    pts, fl = [], []
    n = len(ring)
    for i in range(n):
        if pts and math.hypot(ring[i][0] - pts[-1][0], ring[i][1] - pts[-1][1]) < 0.2:
            continue
        pts.append(ring[i]); fl.append(bool(cut[i]) if cut else False)
    if len(pts) > 2 and math.hypot(pts[0][0] - pts[-1][0], pts[0][1] - pts[-1][1]) < 0.2:
        pts.pop(); fl.pop()
    return pts, fl


def mansard(S, lot, rr):
    """Steep lower slope (inset d over mh) on every non-cut edge, vertical fire wall on cut edges (siblings of one building), zinc deck."""
    H, seed = lot["H"], lot["seed"]
    fh = max(lot["floorH"], 2.5)
    ring, cut = _clean(lot["ring"], lot.get("cut"))
    if len(ring) < 3 or all(cut):
        return None
    d = rr.uniform(0.9, 1.2)
    mh = min(3.0, max(2.4, 0.72 * fh))
    off = None
    for k in (1.0, 0.6):
        ds = [0.0 if c else d * k for c in cut]
        off = offset_ring(ring, ds)
        if off is not None:
            d *= k
            break
    if off is None:
        return None
    rcol = SLATE[rr.randrange(len(SLATE))] if rr.random() < 0.8 else TERRA[rr.randrange(len(TERRA))]
    wx = lot.get("_wx", 0.3)
    exr = (seed, RT_TILE, wx, 0.0)
    exw = (seed, T_FR + 8 * K_TRIM, lot["floorH"], 8.0)
    Z = H + mh
    sl = math.hypot(d, mh)
    sg = 1.0 if _area(ring) > 0 else -1.0
    n = len(ring)
    tris = 0
    for i in range(n):
        p0, p1, q0, q1 = ring[i], ring[(i + 1) % n], off[i], off[(i + 1) % n]
        L = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        t = ((p1[0] - p0[0]) / L, (p1[1] - p0[1]) / L); no = (t[1] * sg, -t[0] * sg)
        uq = lambda q: (q[0] - p0[0]) * t[0] + (q[1] - p0[1]) * t[1]
        if ds[i] <= 0.0:
            S.quad("bfacade", (*p0, H), (*p1, H), (*q1, Z), (*q0, Z), (no[0], no[1], 0), [(0, H), (L, H), (uq(q1), Z), (uq(q0), Z)], _c4(_mix(lot["col"], (200, 196, 188), 0.3)), ex=exw)
        else:
            hn = (no[0] * mh / sl, no[1] * mh / sl, d / sl)
            S.quad("broof", (*p0, H), (*p1, H), (*q1, Z), (*q0, Z), hn, [(0, 0), (L, 0), (uq(q1), sl), (uq(q0), sl)], _c4(rcol), ex=exr)
        tris += 2
    ux, uy = lot["obb"][2], lot["obb"][3]
    verts, tl = S.tess(off, [])
    for a, b, c in tl:
        p = [(verts[q][0], verts[q][1], Z) for q in (a, b, c)]
        if (p[1][0] - p[0][0]) * (p[2][1] - p[0][1]) - (p[1][1] - p[0][1]) * (p[2][0] - p[0][0]) < 0:
            p = [p[0], p[2], p[1]]
        S.tri("broof", p, [(q[0] * ux + q[1] * uy, -q[0] * uy + q[1] * ux) for q in p], _c4(_sh(ZINC, 0.9 + 0.2 * rr.random())), ex=(seed, RT_FLAT, wx, 0.0))
        tris += 1
    lot["rtype"], lot["_rcol"], lot["_slope"] = RT_TILE, rcol, math.degrees(math.atan2(mh, d))
    lot["_mansard"] = {"d": d, "mh": mh, "ring": ring, "ds": ds, "rcol": rcol}
    return tris


def dormers(S, lot, rr):
    m = lot.get("_mansard")
    if not m:
        return 0
    H, seed, d, mh = lot["H"], lot["seed"], m["d"], m["mh"]
    col = lot["col"][:3]
    tc = _mix(col, WHITE, 0.6)
    exw = (seed, T_FR + 8 * K_TRIM, lot["floorH"], 8.0)
    exr = (seed, RT_TILE, lot.get("_wx", 0.3), 0.0)
    rc = _c4(_sh(m["rcol"], 0.92))
    keyd = {(round(p[0], 2), round(p[1], 2)): i for i, p in enumerate(m["ring"])}
    tris = 0
    z0 = H + 0.3
    hd = min(1.5, mh - 0.6)
    zt = z0 + hd; zr = zt + 0.42
    wf = -d * (z0 - H) / mh + 0.1                                # front plane just proud of the slope
    wb = -d * (zr - H) / mh - 0.25                               # back end buried in the slope
    for e in lot["edges"]:
        if e["kind"] != K_FRONT or e["L"] < 4.0 or not e["segs"]:
            continue
        i = keyd.get((round(e["a"][0], 2), round(e["a"][1], 2)))
        if i is None or m["ds"][i] <= 0.0:
            continue
        L = e["L"]
        nb, bw = layout(L)
        wd = min(1.1, bw * 0.42)
        hwid = wd / 2 + 0.12
        step = 1 if bw >= 3.0 else 2
        rtop = runs(e, H - 0.1)
        t, n = e["t"], e["nrm"]
        P = lambda u, w, z: _P(e, u, w, z)
        for k in range(0, nb, step):
            uc = (k + 0.5) * bw
            if uc - hwid - 0.1 < d + 0.6 or uc + hwid + 0.1 > L - d - 0.6 or not inside(rtop, uc - hwid, uc + hwid):
                continue
            S.quad("bfacade", P(uc - hwid, wf, z0), P(uc + hwid, wf, z0), P(uc + hwid, wf, zt), P(uc - hwid, wf, zt), (n[0], n[1], 0), [(0, 0), (1, 0), (1, 1), (0, 1)], _c4(tc), ex=exw)
            S.quad("bfacade", P(uc - wd / 2, wf + 0.012, z0 + 0.1), P(uc + wd / 2, wf + 0.012, z0 + 0.1), P(uc + wd / 2, wf + 0.012, zt - 0.12), P(uc - wd / 2, wf + 0.012, zt - 0.12),
                   (n[0], n[1], 0), [(0, 0), (1, 0), (1, 1), (0, 1)], _c4(GLASS), ex=exw)
            S.tri_hint("bfacade", [P(uc - hwid - 0.08, wf + 0.03, zt), P(uc + hwid + 0.08, wf + 0.03, zt), P(uc, wf + 0.03, zr)], [(0, 0), (1, 0), (0.5, 1)], _c4(tc), (n[0], n[1], 0), exw)
            for sgn in (-1, 1):
                u = uc + sgn * hwid
                S.quad("bfacade", P(u, wb, z0), P(u, wf, z0), P(u, wf, zt), P(u, wb, zt), (t[0] * sgn, t[1] * sgn, 0), [(0, 0), (1, 0), (1, 1), (0, 1)], _c4(_sh(tc, 0.85)), ex=exw)
                ue = uc + sgn * (hwid + 0.08)
                S.quad("broof", P(ue, wf + 0.03, zt), P(uc, wf + 0.03, zr), P(uc, wb, zr), P(ue, wb, zt), (t[0] * sgn * 0.7, t[1] * sgn * 0.7, 0.7),
                       [(0, 0), (0.5, 0.42), (0.5, 1.4), (0, 1.4)], rc, ex=exr)
            tris += 13
            STATS["dormers"] += 1
    return tris


def build(S, lot, expo, BG):
    """bldg.gen_lot hook: relief for French lots, then the mansard (True = roof drawn here, bldg skips lot_roof)."""
    if not is_french(lot) or "edges" not in lot or lot.get("_mod") is not None:
        return False
    t0 = S.n_tris()
    STATS["lots"] += 1
    walls(S, lot)
    rr = random.Random(int(lot["seed"] * 1000) + 8803)
    # 2026-12-28 (anh): Hanoi French houses are mostly red-tile roofed; slate mansards belong to big/public buildings (Opera...).
    # So the tile/hipped roof stays the default; only big French lots (MANSARD_AREA / MANSARD_H) get a mansard, half of them.
    draw = rr.random()                                     # drawn always: keeps the rr sequence (dormer seeds) unchanged
    want = lot["area"] >= MANSARD_AREA and lot["H"] >= MANSARD_H and draw < MANSARD_P
    done = False
    if want:
        lot["_wx"] = random.Random(int(lot["seed"] * 1000) + 77).random() ** 0.8     # = bldg.lot_roof weathering draw
        if mansard(S, lot, rr) is not None:
            dormers(S, lot, rr)
            STATS["mansard"] += 1
            done = True
    STATS["tris"] += S.n_tris() - t0
    return done


# ------------------------------------------------------------------ window crowns (near layer)
def near_crowns(N, lot, e):
    """Keystone (lots with painted arched heads, shader rule fract(seed*0.433) < 0.45), else floor 1: pediment or hood on consoles,
    floor 2: hood. Over the winunit surround (top = v0 + h + ~0.09, bevel skirt ~0.45*dep). Needs wn['_unit'] from neardetail.window_units."""
    if not is_french(lot):
        return 0
    from prim import Fr, wbox
    seed = lot["seed"]
    arched = frac32(seed, 0.433) < 0.45
    pedi = frac32(seed, 0.29) < 0.5
    pc = _mix(lot["col"][:3], WHITE, 0.62)
    f = Fr(e["a"], e["b"])
    t0 = N.n_tris()
    for wn in e.get("_w", []):
        un = wn.get("_unit")
        if not un or wn["fi"] < 0 or wn["fi"] > 1:
            continue
        u, v0, w, h, dep, lod = un
        if lod > 1:
            continue
        zt = v0 + h + 0.1 + max(0.05, dep * 0.45)
        hwid = w / 2 + 0.1 + max(0.05, dep * 0.45) + 0.05
        if arched:
            wbox(N, f, "paint", u - 0.12, u + 0.12, 0.0, dep + 0.05, v0 + h - 0.06, zt + 0.2, pc, bottom=True)
        else:
            wbox(N, f, "paint", u - hwid, u + hwid, 0.0, dep + 0.12, zt, zt + 0.16, pc, bottom=True)
            if wn["fi"] == 0:
                for sgn in (-1, 1):
                    uc = u + sgn * (hwid - 0.08)
                    wbox(N, f, "paint", uc - 0.06, uc + 0.06, 0.0, dep + 0.08, zt - 0.3, zt, pc, top=False)
                if pedi:
                    wd = dep + 0.1; zb = zt + 0.16
                    a, b, c = f.P(u - hwid, wd, zb), f.P(u + hwid, wd, zb), f.P(u, wd, zb + 0.38)
                    N.tri_hint("paint", [a, b, c], [(0, 0), (1, 0), (0.5, 1)], _c4(pc), f.dir(0, 1), None)
                    for sgn in (-1, 1):
                        p0, p1 = f.P(u + sgn * hwid, wd, zb), f.P(u + sgn * hwid, 0.0, zb)
                        N.quad("paint", p0, f.P(u, wd, zb + 0.38), f.P(u, 0.0, zb + 0.38), p1, (f.t[0] * sgn * 0.7, f.t[1] * sgn * 0.7, 0.7), None, _c4(_sh(pc, 0.95)))
        STATS["crowns"] += 1
    return N.n_tris() - t0
