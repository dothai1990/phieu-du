"""D31 'phá khối hộp' (break the extruded-box look) for far-city lots, in the CITY mesh so it reads at 50-300 m, not only near the camera.

- lot_height: per-lot floor/height variation inside one data-driven building (satellite heights come per OSM footprint, which in the Old
  Quarter often spans many tube lots -> one flat skyline). +-1 floor around the datum, mean kept ~0, plus a small sub-floor jitter.
- tum: the stair/top room of a tube house at the back of the roof, terrace in front, own size; flat slab with an overhanging lip or a
  mono-pitch tôn lean-to with eaves; optional water tank on top.
- roof_pitched: tile/tôn gable/hip roofs with barge/eave overhangs (+ soffit) instead of a roof cut flush at the wall line.
- raised_ton: 'mái tôn chống nóng' = a tôn roof on posts above the concrete roof slab, open gables (see-through gap).

Own rng streams (seed*1000 + 31xx, id*131 + k*7919 + 3101) so the older streams (bldg / neardetail / roofedge / rooftop) keep their draws.
MASS=0 (env) turns everything off (the 'before' images); output is deterministic under PYTHONHASHSEED=0."""
import math, os, random
import osmdata as O
import roofobs as RO

ON = os.environ.get("MASS", "1") != "0"
SOFFIT = 0.55      # soffit colour = roof colour * this (underside in shade)


def lot_height(b, typ, k, npieces, at):
    """-> lot attrs with floors/H varied (tube + old houses only; French/modern/tập thể keep the datum)."""
    if not ON or typ not in (0, 1):
        return at
    rd = random.Random(b["id"] * 131 + k * 7919 + 3101)
    fl, fh, H = at["floors"], at["floorH"], at["H"]
    df = 0
    if typ == 0 and b.get("hsrc", "guess") != "guess" and npieces >= 2 and fl >= 2:
        df = rd.choices((-1, 0, 1, 2), (26, 44, 24, 6))[0]
        if fl + df < 2:
            df = 0
    jt = rd.uniform(-0.2, 0.3)
    return {**at, "floors": fl + df, "H": round(H + df * fh + jt, 3)}


def _dot(p, c, d):
    return (p[0] - c[0]) * d[0] + (p[1] - c[1]) * d[1]


def expand(ring, offs):
    """Convex ring with edge i pushed out by offs[i] (outward = right of a->b, as bldg.lot_walls). None if degenerate."""
    n = len(ring); lines = []
    for i in range(n):
        a, b = ring[i], ring[(i + 1) % n]
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        if L < 0.05:
            return None
        t = ((b[0] - a[0]) / L, (b[1] - a[1]) / L); nr = (t[1], -t[0])
        lines.append(((a[0] + nr[0] * offs[i], a[1] + nr[1] * offs[i]), t, nr))
    out, mx = [], max(offs) * 3.0 + 0.01
    for j in range(n):
        (p0, t0, n0), (p1, t1, n1) = lines[(j - 1) % n], lines[j]
        cr = t0[0] * t1[1] - t0[1] * t1[0]
        if abs(cr) < 1e-4:
            q = p1
        else:
            s = ((p1[0] - p0[0]) * t1[1] - (p1[1] - p0[1]) * t1[0]) / cr
            q = (p0[0] + t0[0] * s, p0[1] + t0[1] * s)
        if math.hypot(q[0] - ring[j][0], q[1] - ring[j][1]) > mx:
            return None
        out.append(q)
    return out


def roof_pitched(S, lot, rtype, col, slope, hip, H, rng, BG, raised=0.0):
    """Pitched roof with overhangs: gable ends get a barge overhang (gable wall stays on the wall line), long sides / hips an eave
    overhang only where no lot edge is a party wall (else the drop would open a slit at the party line). raised > 0: roof on posts."""
    ring = lot["ring"]; n = len(ring)
    cut = lot.get("cut") or [False] * n
    ux, uy = lot["obb"][2], lot["obb"][3]
    o = rng.uniform(0.3, 0.6) if raised else rng.uniform(0.22, 0.48)
    offs = [0.0] * n; end = []
    for i in range(n):
        a, b = ring[i], ring[(i + 1) % n]
        L = math.hypot(b[0] - a[0], b[1] - a[1]) or 1.0
        end.append(abs((b[0] - a[0]) / L * ux + (b[1] - a[1]) / L * uy) < 0.5)
    drop = 0.0
    if hip:
        if raised:
            offs = [0.0 if cut[i] else o for i in range(n)]
        elif not any(cut):
            offs = [o] * n; drop = o
    else:
        for i in range(n):
            if end[i] and not cut[i]:
                offs[i] = o
        longs = [i for i in range(n) if not end[i]]
        if raised or (longs and not any(cut[i] for i in longs)):
            for i in longs:
                if not cut[i]:
                    offs[i] = o
            drop = 0.0 if raised else o
    ring2 = expand(ring, offs) if max(offs) > 0 else None
    if ring2 is None:
        if raised:
            ring2, drop = list(ring), 0.0
        else:
            BG.pitched(S, lot, rtype, col, slope, hip, H)
            return
    fake = dict(lot, ring=ring2)                               # same obb: ridge axis / centre unchanged, gable peaks meet the ridge
    zb = H + raised - drop * math.tan(math.radians(slope))
    BG.pitched(S, fake, rtype, col, slope, hip, zb, gab=0)
    BG.pitched(S, fake, rtype, tuple(int(c * SOFFIT) for c in col[:3]), slope, hip, zb - 0.12, gab=0, down=True)   # 12 cm below: no z-fight at range, reads as roof thickness
    if not raised:
        BG.pitched(S, lot, rtype, col, slope, hip, H, gab=2)   # gable walls under the barge


def _wq(S, a, b, za0, zb0, za1, zb1, col, ex):
    """Wall quad a->b (outward = right side) with its own bottom/top height at each end (trapezoids under a lean-to)."""
    L = math.hypot(b[0] - a[0], b[1] - a[1])
    if L < 0.05:
        return
    nx, ny = (b[1] - a[1]) / L, -(b[0] - a[0]) / L
    S.quad("bfacade", (a[0], a[1], za0), (b[0], b[1], zb0), (b[0], b[1], zb1), (a[0], a[1], za1), (nx, ny, 0),
           [(0, za0), (L, zb0), (L, zb1), (0, za1)], col, ex=ex)


def _slab(S, P, s0, s1, l0, l1, z0, z1, col, rcol, seed, rt, wx, f, t, ex_trim):
    """Box slab (lid): top (broof), 4 edge faces (trim), soffit."""
    c = [P(s0, l1), P(s0, l0), P(s1, l0), P(s1, l1)]
    uv = [(_dot(q, (0, 0), t), _dot(q, (0, 0), f)) for q in c]
    S.quad("broof", *[(q[0], q[1], z1) for q in c], (0, 0, 1), uv, (*rcol, 255), ex=(seed, rt, wx, 0.0))
    S.quad("bfacade", *[(q[0], q[1], z0) for q in c], (0, 0, -1), uv, tuple(int(v * SOFFIT) for v in col[:3]) + (255,), ex=ex_trim)
    for i in range(4):
        _wq(S, c[i], c[(i + 1) % 4], z0, z0, z1, z1, col, ex_trim)


def tum(S, lot, H, rng, BG):
    """Tum floor at the back of a flat roof (terrace toward the street). -> dict or None. Sets lot['room'] / lot['occ'] like rooftop_room."""
    grid = lot.get("_grid")
    fr = [e for e in lot.get("edges", []) if e["kind"] == BG.K_FRONT and e["segs"]]
    if fr:
        f = max(fr, key=lambda e: e["L"])["nrm"]
    else:
        ux, uy = lot["obb"][2], lot["obb"][3]
        f = (ux, uy) if rng.random() < 0.5 else (-ux, -uy)
    t = (-f[1], f[0]); c = lot["c"]; ring = lot["ring"]
    ss = [_dot(p, c, f) for p in ring]; ls = [_dot(p, c, t) for p in ring]
    smin, smax, lmin, lmax = min(ss), max(ss), min(ls), max(ls)
    D, Wd = smax - smin, lmax - lmin
    if D < 5.5 or Wd < 2.6:
        return None
    P = lambda s, l: (c[0] + f[0] * s + t[0] * l, c[1] + f[1] * s + t[1] * l)
    h = rng.uniform(2.5, 3.1)
    for tr in range(4):
        sh = 1.0 - 0.13 * tr
        ib = rng.uniform(0.12, 0.7) * sh
        td = min(max(2.6, rng.uniform(0.38, 0.62) * D), 6.5, D - ib - 1.6) * sh
        if td < 2.2:
            return None
        il, ir = rng.uniform(0.12, 0.45), rng.uniform(0.12, 0.45)
        lm = (lmin + lmax) / 2; hw = (Wd - il - ir) / 2 * sh
        if hw < 1.1:
            return None
        l0, l1 = lm + (il - ir) / 2 - hw, lm + (il - ir) / 2 + hw
        s0, s1 = smin + ib, smin + ib + td
        cs = [P(s0, l1), P(s0, l0), P(s1, l0), P(s1, l1)]          # back, left, front, right edges (outward = right side)
        if not all(O.pip(q, ring) and O.ring_dist(q, ring) > 0.1 for q in cs):
            continue
        ctr = P((s0 + s1) / 2, (l0 + l1) / 2); rad = math.hypot(td, l1 - l0) / 2
        if any(math.hypot(ctr[0] - ox, ctr[1] - oy) < orr + rad * 0.6 for ox, oy, orr in lot.get("occ", [])):
            continue
        break
    else:
        return None
    seed, typ = lot["seed"], lot["typ"]
    base = lot["col"] if rng.random() < 0.7 else BG.jit(BG.wch(rng, BG.WALL_PAL[typ]), rng, 0.05)
    col = (*BG.jit(base, rng, 0.06), 255)
    lean = rng.random() < 0.55
    rise = td * math.tan(math.radians(rng.uniform(8, 14))) if lean else 0.0
    zt = [H + h + rise, H + h + rise, H + h, H + h]                # top at each corner: back high, front low (lean-to drains to the terrace)
    exf = (seed, typ + 8 * BG.K_FRONT, BG.ex_fh(lot), 0.0)
    for i in range(4):
        a, b = cs[i], cs[(i + 1) % 4]
        L = math.hypot(b[0] - a[0], b[1] - a[1]); nr = ((b[1] - a[1]) / L, -(b[0] - a[0]) / L)
        mid = ((a[0] + b[0]) / 2 + nr[0] * 0.3, (a[1] + b[1]) / 2 + nr[1] * 0.3)
        nb = grid.at(mid, lot) if grid is not None else None
        v0 = H if nb is None else max(H, nb["H"])
        if v0 >= min(zt[i], zt[(i + 1) % 4]) - 0.05:
            continue
        kind = BG.K_FRONT if i == 2 else BG.K_SIDE
        ex = (seed if i == 2 else (seed + 3.75) % 64.0, (typ if i == 2 else BG.STYLE_UTIL) + 8 * kind, exf[2] if i == 2 else 3.0, min(L, 63.0))
        _wq(S, a, b, v0, v0, zt[i], zt[(i + 1) % 4], col, ex)
    of, os_, ob = rng.uniform(0.25, 0.55), rng.uniform(0.08, 0.3), rng.uniform(0.05, 0.2)
    wx = lot.get("_wx", 0.4)
    ex_trim = (seed, typ + 8 * BG.K_TRIM, exf[2], 0.0)
    if lean:
        rc = RO.col(lot, BG.jit(BG.wch(rng, BG.TON_COLS), rng, 0.06))
        tn = rise / td
        sb, sf = s0 - ob, s1 + of
        zb, zf = H + h + rise + 0.06 + ob * tn, H + h + 0.06 - of * tn
        q = [P(sb, l1 + os_), P(sb, l0 - os_), P(sf, l0 - os_), P(sf, l1 + os_)]
        z = [zb, zb, zf, zf]
        pts = [(q[k][0], q[k][1], z[k]) for k in range(4)]
        uv = [(_dot(q[k], (0, 0), t), math.hypot(sf - sb, zb - zf) * (k in (2, 3))) for k in range(4)]
        S.quad("broof", *pts, (f[0] * tn, f[1] * tn, 1), uv, (*rc, 255), ex=(seed, BG.RT_TON, wx, 0.0))
        S.quad("broof", *[(p[0], p[1], p[2] - 0.08) for p in pts], (0, 0, -1), uv, tuple(int(v * SOFFIT) for v in rc) + (255,), ex=(seed, BG.RT_TON, wx, 0.0))
        top, flat = zf, False
    else:
        rc = RO.col(lot, BG.jit(BG.wch(rng, BG.FLAT_COLS), rng, 0.05))
        _slab(S, P, s0 - ob, s1 + of, l0 - os_, l1 + os_, H + h, H + h + 0.12, col, rc, seed, BG.RT_FLAT, wx, f, t, ex_trim)
        top, flat = H + h + 0.12, True
    lot["room"] = {"cs": cs, "h": h, "u": t}
    lot.setdefault("occ", []).append((ctr[0], ctr[1], rad + 0.3))
    return {"cs": cs, "h": h, "flat": flat, "top": top, "obb": (ctr[0], ctr[1], f[0], f[1], td, l1 - l0)}


def posts(S, pts, z0, z1, w=0.09, col=(84, 84, 82, 255)):
    """Thin steel posts as two crossed quads each (4 tris)."""
    for x, y in pts:
        for dx, dy in ((w, 0), (0, w)):
            S.quad("paint", (x - dx, y - dy, z0), (x + dx, y + dy, z0), (x + dx, y + dy, z1), (x - dx, y - dy, z1), None, None, col)


def raised_ton(S, lot, expo, rng, BG, col, slope, hip):
    """Mái tôn chống nóng: concrete slab + low parapet, tôn roof on posts 0.8-1.4 m above it, open gables. Sets lot['_raised']."""
    H = lot["H"]
    BG.parapet(S, lot, expo, rng.uniform(0.25, 0.45))
    BG.roof_poly(S, lot, H, BG.RT_FLAT, BG.jit(BG.wch(rng, BG.FLAT_COLS), rng, 0.05))
    g = rng.uniform(0.8, 1.4)
    roof_pitched(S, lot, BG.RT_TON, col, slope, hip, H, rng, BG, raised=g)
    c = lot["c"]; pp = []
    for p in lot["ring"]:
        d = math.hypot(c[0] - p[0], c[1] - p[1]) or 1.0
        pp.append((p[0] + (c[0] - p[0]) / d * 0.22, p[1] + (c[1] - p[1]) / d * 0.22))
    posts(S, pp, H, H + g + 0.05)
    lot["_raised"] = g
