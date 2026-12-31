"""Street-level depth for the near layer (t1231 "depth"): frames around the painted openings that had none, so they read as recessed.

Added to Near_<cell> (materials "paint" / "iron" only, no new node / draw call), for tube houses, old houses and tap the:
  shop bays   jamb piers, a lintel beam, a threshold step; some open shops get a folding gate bunched against one pier
  doors       T_OLD front doors and side / back wall doors: jambs, head slab, two leaves set back, step
  upper wins  concrete sunshade slab ("o vang") per window or one continuous band per floor, above the real window units
Modern fronts (modernfacade.py) and French fronts (frenchdepth.py) already have depth and are not touched here.

Gate: NDEPTH=1 (default off: Near_* stays byte-identical). Own rng stream seed*1000+9901; no existing stream is consumed.
Called at the end of neardetail.lot_detail (needs edge["_w"] = wlayout.windows and wn["_built"] / wn["_unit"] from window_units)."""
import os
import random

import bldg as BG
import wlayout as WL
from prim import Fr, wquad, squad, hquad, shade

ON = os.environ.get("NDEPTH") == "1"

STATS = {}                                                    # element -> [count, triangles] (printed by the build when NDEPTH=1)
GRANITE = (98, 94, 90)                                        # dark stone cladding on shop piers
TILE = (190, 182, 166)                                        # cream ceramic cladding
STEP = (128, 122, 114)
GATE = ((112, 114, 112), (86, 96, 104), (120, 96, 74))        # folding gate: dull galvanised / blue-grey / rust
LEAF = ((92, 66, 48), (66, 92, 84), (70, 88, 110), (108, 106, 100), (120, 84, 56))


def _count(name, tris):
    s = STATS.setdefault(name, [0, 0])
    s[0] += 1; s[1] += tris


def _pier(N, f, u0, u1, z1, d, col):
    """Jamb: front and both sides (the top is under the lintel)."""
    wquad(N, f, "paint", u0, 0.0, u1, z1, d, col)
    squad(N, f, "paint", 0.0, d, 0.0, z1, u0, shade(col, 0.74), -1.0)
    squad(N, f, "paint", 0.0, d, 0.0, z1, u1, shade(col, 0.74), 1.0)


def _slab(N, f, u0, u1, z0, z1, d, col):
    """Projecting slab: front, top, dark underside and both ends."""
    wquad(N, f, "paint", u0, z0, u1, z1, d, col)
    hquad(N, f, "paint", u0, u1, 0.0, d, z1, shade(col, 1.1), True)
    hquad(N, f, "paint", u0, u1, 0.0, d, z0, shade(col, 0.5), False)
    squad(N, f, "paint", 0.0, d, z0, z1, u0, shade(col, 0.78), -1.0)
    squad(N, f, "paint", 0.0, d, z0, z1, u1, shade(col, 0.78), 1.0)


def _step(N, f, u0, u1, d, h):
    hquad(N, f, "paint", u0, u1, 0.0, d, h, STEP, True)
    wquad(N, f, "paint", u0, 0.0, u1, h, d, shade(STEP, 0.8))


def _gate(N, f, u0, side, top, rs):
    """Folding steel gate bunched against a pier: n upright bars (front + one side) and two thin rails. side = +1 bars run towards +u."""
    col = GATE[rs.randrange(len(GATE))]
    n = rs.choice((4, 5, 6))
    for k in range(n):
        a = u0 + side * (0.02 + 0.065 * k)
        lo, hi = sorted((a, a + side * 0.022))
        wquad(N, f, "iron", lo, 0.12, hi, top - 0.04, 0.12, col)
        squad(N, f, "iron", 0.08, 0.12, 0.12, top - 0.04, hi if side > 0 else lo, shade(col, 0.7), float(side))
    lo, hi = sorted((u0, u0 + side * (0.065 * n)))
    for z in (0.45, top - 0.35):
        wquad(N, f, "iron", lo, z, hi, z + 0.04, 0.1, shade(col, 0.82))
    _count("gate", 4 * n + 4)


def shop_bay(N, lot, e, f, L, runs, rs, wallcol, clamp):
    """Piers + lintel + step around the ground-floor shop of front edge e (tube / tap the)."""
    pc = lot.get("poi", 0)
    if pc == 6 or L < 2.2:
        return
    rec = lot.get("_rec")
    if rec and rec["i"] == e["i"]:
        return                                                # massing2 already sets this ground floor back
    shop = next((w for w in e.get("_w", []) if w["t"] == "shop"), None)
    ground = [(max(a, 0.0), min(b, L)) for a, b, v0 in runs if v0 < 1.0 and min(b, L) - max(a, 0.0) >= 1.6]
    if shop is None or not ground:
        return
    gh = BG.GHT[lot["typ"]]
    main = max(ground, key=lambda r: r[1] - r[0])             # signage.edge_life dresses this run
    kind = (lot.get("_fs") or {}).get("shop")
    dressed = L >= 2.6 and main[1] - main[0] >= 2.2 and (bool(pc) or kind in ("cafe", "office") or (kind in ("open-goods", "closed-shutter") and clamp is None))
    margin = shop["u"] - shop["w"] / 2
    pw = rs.uniform(0.15, 0.22)
    d = rs.uniform(0.15, 0.22)
    r = rs.random()
    col = GRANITE if r < 0.22 else TILE if r < 0.4 else shade(wallcol, rs.uniform(0.82, 0.96))
    gate = rs.random() < 0.3
    for a, b in ground:
        real = dressed and (a, b) == main
        if real:                                              # near goods / shutter fill the run: opening top gh-0.95, hood up to gh-0.65
            ua, ub, top, lz = a, b, gh - 0.95, gh - 0.65
        else:                                                 # painted shop: follow the shader's margin and shutter top
            ua, ub, top, lz = max(a, margin - pw), min(b, L - margin + pw), shop["h"], shop["h"]
        if ub - ua < 1.4:
            continue
        _pier(N, f, ua, ua + pw, lz, d, col)
        _pier(N, f, ub - pw, ub, lz, d, col)
        _slab(N, f, ua, ub, lz, lz + 0.16, d * 0.7, shade(wallcol, 0.93))
        _step(N, f, ua + pw, ub - pw, rs.uniform(0.18, 0.26), rs.uniform(0.1, 0.15))
        _count("shopbay", 26)
        rr = WL.bh2(lot["seed"], 9.1)
        is_open = (rr >= 0.5 if pc == 0 else rr >= 0.8 if pc == 2 else True) if not real else (pc == 0 and kind == "open-goods")
        if gate and is_open:
            side = rs.choice((-1, 1))
            _gate(N, f, ua + pw if side > 0 else ub - pw, side, top, rs)


def door(N, f, u, w, h, rs, wallcol):
    """Door with depth over the painted one: jambs + head slab stand proud, the two leaves sit just off the wall."""
    d = rs.uniform(0.13, 0.19)
    col = LEAF[rs.randrange(len(LEAF))]
    trim = shade(wallcol, 1.06)
    a, b = u - w / 2, u + w / 2
    _pier(N, f, a - 0.11, a, h, d, trim)
    _pier(N, f, b, b + 0.11, h, d, trim)
    _slab(N, f, a - 0.17, b + 0.17, h, h + 0.13, d + rs.uniform(0.03, 0.12), trim)
    wquad(N, f, "paint", a, 0.0, b, h, 0.015, shade(col, 0.62))                       # reveal / gap colour
    th = h - rs.uniform(0.3, 0.42) if h > 2.0 else h
    wquad(N, f, "paint", a + 0.03, 0.12, u - 0.01, th, 0.035, col)
    wquad(N, f, "paint", u + 0.01, 0.12, b - 0.03, th, 0.035, shade(col, 0.9))
    if th < h - 0.05:
        wquad(N, f, "glass", a + 0.05, th + 0.06, b - 0.05, h - 0.05, 0.03, (90, 108, 118))
    _step(N, f, a - 0.11, b + 0.11, d + 0.1, rs.uniform(0.08, 0.13))
    _count("door", 34)


def hoods(N, lot, e, f_at, wins, runs, rs, wallcol, style, skip_fi, off_of, run_ok):
    """Sunshade slabs over the real window units of one front edge. style 1 = one per window, 2 = one band per floor. f_at(off) -> wall frame."""
    H = lot["H"]
    dep = rs.uniform(0.24, 0.42)
    col = shade(wallcol, rs.choice((0.86, 0.92, 1.05)))
    floors = {}
    for wn in wins:
        if wn["t"] != "win" or wn["side"] or wn["fi"] < 0 or not wn.get("_built") or "_unit" not in wn or skip_fi(wn["fi"]):
            continue
        floors.setdefault(wn["fi"], []).append(wn)
    for fi in sorted(floors):
        ww = floors[fi]
        boxes = [(wn["_unit"][0] - wn["_unit"][2] / 2, wn["_unit"][0] + wn["_unit"][2] / 2, wn["_unit"][1] + wn["_unit"][3], off_of(lot, e, wn)) for wn in ww]
        if style == 2 and len(boxes) > 1 and len({round(x[3], 3) for x in boxes}) == 1:
            u0 = min(x[0] for x in boxes) - 0.22; u1 = max(x[1] for x in boxes) + 0.22; z = max(x[2] for x in boxes) + 0.07; off = boxes[0][3]
            if z + 0.08 <= H - 0.05 and run_ok(runs, max(0.02, u0), min(e["L"] - 0.02, u1), z - 0.3):
                _slab(N, f_at(off), max(0.02, u0), min(e["L"] - 0.02, u1), z, z + 0.08, dep, col)
                _count("eyebrow", 10)
                continue
        for a, b, top, off in boxes:
            u0, u1, z = max(0.02, a - 0.14), min(e["L"] - 0.02, b + 0.14), top + 0.07
            if z + 0.08 <= H - 0.05 and run_ok(runs, u0, u1, z - 0.3):
                _slab(N, f_at(off), u0, u1, z, z + 0.07, dep, col)
                _count("hood", 10)


def lot_depth(N, lot, grid, slab_on, caged):
    """Everything above for one lot (tube / old / tap the); slab_on = slab balconies on this lot, caged = window cages."""
    import neardetail as ND                                   # late: neardetail imports this module
    typ = lot["typ"]
    if typ not in (BG.T_TUBE, BG.T_OLD, BG.T_TT):
        return
    rs = random.Random(int(lot["seed"] * 1000) + 9901)
    wallcol = tuple(int(0.85 * c + 0.15 * 235) for c in lot["col"])
    fh = max(lot["floorH"], 2.5)
    gh = ND.GH[typ]
    style = rs.choices((0, 1, 2), (30, 45, 25))[0]
    mo = lot.get("_mod")
    for e in lot["edges"]:
        wins = e.get("_w")
        if not wins or not e["segs"] or e["L"] < 1.5:
            continue
        runs = ND.runs_of(e)
        L = min(e["L"], 63.0)
        frames = {}

        def f_at(off, e=e, frames=frames):
            k = round(off, 3)
            if k not in frames:
                frames[k] = Fr((e["a"][0] + e["nrm"][0] * off, e["a"][1] + e["nrm"][1] * off), (e["b"][0] + e["nrm"][0] * off, e["b"][1] + e["nrm"][1] * off))
            return frames[k]

        front = e["kind"] == BG.K_FRONT
        if front and typ in (BG.T_TUBE, BG.T_TT):
            clamp = True if mo and mo["i"] == e["i"] and mo["k"] in ("cant", "encl") else None
            shop_bay(N, lot, e, f_at(0.0), L, runs, rs, wallcol, clamp)
        for wn in wins:
            if wn["t"] != "door" or wn["hole"]:
                continue
            u, w, h = wn["u"], wn["w"], wn["h"]
            if u - w / 2 < 0.25 or u + w / 2 > L - 0.25 or h + 0.4 > lot["H"] or not ND.run_ok(runs, u - w / 2 - 0.2, u + w / 2 + 0.2, 0.1):
                continue
            if not front and not ND.open_out(lot, grid, e, u, 0.05):
                continue
            off = ND.mod_offset(lot, e, wn)
            door(N, f_at(off), u, w, h, rs, wallcol)
        if front and style and not caged:
            top_fi = max((w["fi"] for w in wins if w["t"] == "win"), default=-1)
            skip = (lambda fi, t=top_fi: fi != t) if slab_on else (lambda fi: False)      # under a slab balcony the next floor already shades the window
            hoods(N, lot, e, f_at, wins, runs, rs, wallcol, style, skip, ND.mod_offset, ND.run_ok)
