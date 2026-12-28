"""BH5 roof-edge realism for near_detail.glb (<= ~150 m from the camera; far city.glb gets none of it): real small geometry on the top line of far-city lots.
Called from neardetail.lot_detail for every non-modern lot (BH5=0 -> nothing). Own rng stream (seed*1000 + 6101): no other near part moves.
  flat roofs (concrete / garden): damp / moss streaks under the coping (1 triangle each), chips in the render cornice (brick showing), some corner column
    stubs with rebar ("sat cho") sticking out
  tin roofs: eave sheets that stick out 8-20 cm and curl up at the end, in short runs of uneven height with gaps; a few gutters
  tile roofs: half-round gutter along the front eave (outer face + underside)
Materials: paint (opaque, vertex colour) for render / streaks / stubs, iron (double sided) for sheets, gutters, rods. Budget: ~6-10 triangles per lot on average.
"""
import math, random
import bldg as BG
import bh5 as BH5
from prim import Fr, col4, shade


def _mix(a, b, t):
    return tuple(int(a[i] * (1 - t) + b[i] * t) for i in range(3))


def _front_runs(e):
    L = e["L"]
    return [(f0 * L, f1 * L) for f0, f1, v0 in e["segs"] if v0 < 0.01]


def streaks(N, f, runs, H, wallcol, rs, count):
    """Dark damp / moss tapering streaks hanging from the top line (1 triangle: wide at the top, a point at the bottom)."""
    moss = _mix(wallcol, (48, 70, 44), 0.55)
    damp = shade(wallcol, 0.62)
    if not runs:
        return
    for _ in range(count):
        ua, ub = rs.choice(runs)
        if ub - ua < 1.0:
            continue
        u = rs.uniform(ua + 0.3, ub - 0.3)
        w = rs.uniform(0.10, 0.34); ln = rs.uniform(0.5, 1.9)
        c = moss if rs.random() < 0.55 else damp
        wd = 0.03
        N.tri("paint", [f.P(u - w / 2, wd, H - 0.02), f.P(u + w / 2, wd, H - 0.02), f.P(u + rs.uniform(-0.05, 0.05), wd, H - ln)],
              [(0, 0)] * 3, col4(c))


def chips(N, f, runs, H, wallcol, cw, rs, count):
    """Chipped render on the cornice: small patches of brick / dark core on the coping front (2 triangles each)."""
    brick = (146, 84, 62); core = shade(wallcol, 0.5)
    if not runs:
        return
    for _ in range(count):
        ua, ub = rs.choice(runs)
        if ub - ua < 0.8:
            continue
        u = rs.uniform(ua + 0.2, ub - 0.2); w = rs.uniform(0.07, 0.2); h = rs.uniform(0.05, 0.11)
        z0 = H - 0.04 + rs.uniform(-0.01, 0.03)
        c = brick if rs.random() < 0.6 else core
        N.quad("paint", f.P(u, cw + 0.012, z0), f.P(u + w, cw + 0.012, z0), f.P(u + w, cw + 0.012, z0 + h), f.P(u, cw + 0.012, z0 + h), f.dir(0, 1), None, col4(c))


def rebar_stub(N, lot, rs):
    """Unfinished column head at one roof corner: concrete box with 2-3 rods sticking out (flat roofs of tube houses)."""
    ring = lot["ring"]; n = len(ring); cut = lot["cut"]
    ed = {e["i"]: e for e in lot["edges"]}
    cand = []
    for j in range(n):
        e0, e1 = ed.get((j - 1) % n), ed.get(j)
        if not e0 or not e1 or not e0["segs"] or not e1["segs"] or cut[(j - 1) % n] or cut[j] or e0["L"] < 2.5 or e1["L"] < 2.5:
            continue
        cr = e0["t"][0] * e1["t"][1] - e0["t"][1] * e1["t"][0]
        if 0.5 < cr < 0.99 and e0["kind"] == BG.K_FRONT:
            cand.append((j, e0, e1))
    if not cand:
        return
    j, e0, e1 = cand[rs.randrange(len(cand))]
    px, py = ring[j]
    ix = -(e0["nrm"][0] + e1["nrm"][0]); iy = -(e0["nrm"][1] + e1["nrm"][1]); il = math.hypot(ix, iy) or 1.0
    cx, cy = px + ix / il * 0.28, py + iy / il * 0.28
    H = lot["H"]; s = rs.uniform(0.2, 0.26); h = rs.uniform(0.35, 0.6)
    conc = _mix(lot["col"], (150, 148, 142), 0.6)
    ux, uy = e0["t"]
    vx, vy = -uy, ux
    def P(a, b, z):
        return (cx + ux * a + vx * b, cy + uy * a + vy * b, z)
    z0, z1 = H, H + h
    for (a0, b0, a1, b1, hint) in ((s / 2, -s / 2, s / 2, s / 2, (ux, uy, 0)), (-s / 2, s / 2, -s / 2, -s / 2, (-ux, -uy, 0)),
                                   (s / 2, s / 2, -s / 2, s / 2, (vx, vy, 0)), (-s / 2, -s / 2, s / 2, -s / 2, (-vx, -vy, 0))):
        N.quad("paint", P(a0, b0, z0), P(a1, b1, z0), P(a1, b1, z1), P(a0, b0, z1), hint, None, col4(conc))
    N.quad("paint", P(-s / 2, -s / 2, z1), P(s / 2, -s / 2, z1), P(s / 2, s / 2, z1), P(-s / 2, s / 2, z1), (0, 0, 1), None, col4(shade(conc, 1.05)))
    rod = (92, 58, 40)
    for k in range(rs.choice((2, 3))):
        a = -s / 2 + 0.04 + (s - 0.08) * (k % 2); b = -s / 2 + 0.04 + (s - 0.08) * (k // 2 if k < 2 else 0.5)
        rh = rs.uniform(0.35, 0.75); tilt = rs.uniform(-0.05, 0.05)
        for ang in (0.0, math.pi / 2):
            ca, sa = math.cos(ang), math.sin(ang)
            ra, rb = 0.012 * ca, 0.012 * sa
            N.quad("iron", P(a - ra, b - rb, z1 - 0.02), P(a + ra, b + rb, z1 - 0.02), P(a + ra + tilt, b + rb, z1 + rh), P(a - ra + tilt, b - rb, z1 + rh), None, None, col4(rod))


def eave_runs(N, lot, e, f, rs, tin):
    """Tin eave sheets sticking out of the front eave, curling up at the free end; short runs, uneven heights, some gaps."""
    L = e["L"]; H = lot["H"]
    slope = math.tan(math.radians(lot.get("_slope", 15)))
    col = shade(lot["_rcol"], rs.uniform(0.75, 0.95))
    runs = _front_runs(e)
    if not runs:
        return
    ua, ub = max(runs[0][0], 0.05), min(runs[-1][1], L - 0.05)
    nr = max(1, min(3, int(round((ub - ua) / 3.2))))
    ln = (ub - ua) / nr
    for k in range(nr):
        if nr > 1 and rs.random() < 0.18:
            continue
        u0 = ua + k * ln + rs.uniform(0.0, 0.15); u1 = ua + (k + 1) * ln - rs.uniform(0.0, 0.2)
        o = rs.uniform(0.08, 0.2); dz = rs.uniform(-0.04, 0.04)
        zt = H - o * slope + dz
        N.quad("iron", f.P(u0, 0.0, H), f.P(u1, 0.0, H), f.P(u1, o, zt), f.P(u0, o, zt), None, None, col4(col))
        up = rs.uniform(0.04, 0.1)
        N.quad("iron", f.P(u0, o, zt), f.P(u1, o, zt), f.P(u1, o + 0.04, zt + up), f.P(u0, o + 0.04, zt + up), None, None, col4(shade(col, 0.8)))


def gutter(N, lot, e, f, rs):
    """Half-round gutter along the front eave: outer face + underside (4 triangles), zinc / grey / white PVC."""
    L = e["L"]; H = lot["H"]
    runs = _front_runs(e)
    if not runs:
        return
    ua, ub = max(runs[0][0], 0.05), min(runs[-1][1], L - 0.05)
    if ub - ua < 1.5:
        return
    c = rs.choice(((150, 154, 152), (196, 198, 194), (118, 122, 120), (96, 82, 70)))
    o = 0.1 if lot["rtype"] == BG.RT_TILE else 0.14
    N.quad("iron", f.P(ua, o + 0.09, H - 0.13), f.P(ub, o + 0.09, H - 0.13), f.P(ub, o + 0.09, H + 0.02), f.P(ua, o + 0.09, H + 0.02), None, None, col4(c))
    N.quad("iron", f.P(ua, o, H - 0.13), f.P(ub, o, H - 0.13), f.P(ub, o + 0.09, H - 0.13), f.P(ua, o + 0.09, H - 0.13), None, None, col4(shade(c, 0.7)))


def lot_roof_edges(N, lot):
    if not BH5.ON or lot.get("whole") or "edges" not in lot or lot.get("_mod") is not None:
        return
    if lot.get("_raised"):                                   # D31 mái tôn chống nóng: roof floats on posts, no eave/gutter at the wall top
        return
    typ, H, seed = lot["typ"], lot["H"], lot["seed"]
    if typ == BG.T_MOD:
        return
    if lot.get("_mansard"):          # frenchdepth mansard: the gutter hides behind the 50 cm corona; no tin eave / wall-top gutter
        return
    rs = random.Random(int(seed * 1000) + 6101)
    rt = lot["rtype"]
    fronts = [e for e in lot["edges"] if e["kind"] == BG.K_FRONT and e["segs"] and e["L"] >= 2.4]
    if not fronts:
        return
    wallcol = lot["col"]
    if rt in (BG.RT_FLAT, BG.RT_GARDEN):
        cw = 0.1
        for e in fronts:
            f = Fr(e["a"], e["b"]); runs = _front_runs(e)
            if not runs:
                continue
            streaks(N, f, runs, H, wallcol, rs, 1 + (rs.random() < 0.6) + (rs.random() < 0.3))
            chips(N, f, runs, H, wallcol, cw, rs, 2 if rs.random() < 0.5 else 1)
        if typ in (BG.T_TUBE, BG.T_TT) and lot["floors"] >= 3 and rs.random() < 0.13:
            rebar_stub(N, lot, rs)
        return
    if "_rcol" not in lot:
        return
    cx, cy, ux, uy, L0, W0 = lot["obb"]
    for e in fronts:
        t = e["t"]
        if abs(t[0] * ux + t[1] * uy) < 0.9:          # gable end: no eave
            continue
        f = Fr(e["a"], e["b"])
        if rt == BG.RT_TON:
            if rs.random() < 0.55:
                eave_runs(N, lot, e, f, rs, True)
            if rs.random() < 0.22:
                gutter(N, lot, e, f, rs)
        else:
            gutter(N, lot, e, f, rs)
        streaks(N, f, _front_runs(e), H, wallcol, rs, 1 if rs.random() < 0.5 else 0)
