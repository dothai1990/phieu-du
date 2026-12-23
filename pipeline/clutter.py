"""D31 "nhìn gần không giả": urban clutter on facades, as real geometry in the tile near layer.

lot_clutter(S, lot) -> per owned lot (called right after neardetail.lot_detail in tilebuild.step_cells), saved as Clut_<ix>_<iz>.npz (BH5-warped like Near_):
  fronts : PVC downpipe at a party-wall edge (parapet outlet, hopper, rusty clips, shoe), electricity meter clusters beside the door / shop opening
           (+ cables up to the floor line), sagging cable runs or a cable tray along the floor line, small junction boxes, orphan rusty brackets;
  sides  : where the neighbour is lower (or an alley): water pipes over the parapet with branches into each floor, overflow stubs with stains, damp band
           above the neighbour roof;
  (AC pipe pairs / drain hoses belong to the AC model itself: neardetail.ac_unit -> propmodels.ac_wall.)
Pole tangles / coils / extra cables: wires.build(near_out=...) -> ClutW_<cell>.npz (not warped, like Wire_). Both are merged into Near_<cell>_NoCol at
tile export (near_nodes / near_paths), so they get _AO/_GI like every Near_ mesh. Positions use the facade layout of wlayout.windows (the same as
neardetail and the shader): nothing crosses a window / door / shop opening. Deterministic: string-seeded streams per lot / edge. CLUTTER=0 = off.
"""
import math, os, random, re
import bldg as BG
import wlayout as WL
import neardetail as ND
from prim import Fr, wbox, obox, col4, shade

ON = os.environ.get("CLUTTER") != "0"

PVC = [(212, 210, 202), (190, 190, 184), (156, 158, 154), (128, 130, 126), (96, 98, 96)]        # white / light grey / grey / dirty grey PVC
RUST = [(104, 62, 40), (88, 58, 44), (72, 62, 56), (120, 78, 52)]
CABLE = [(22, 22, 24), (30, 30, 32), (44, 44, 46), (62, 62, 64)]
METER = [(206, 204, 196), (176, 178, 172), (150, 156, 150), (110, 116, 112), (196, 186, 160)]
PIPE_P = {BG.T_TUBE: 0.6, BG.T_OLD: 0.5, BG.T_TT: 0.55, BG.T_FR: 0.3}
METER_P = {BG.T_TUBE: 0.55, BG.T_OLD: 0.45, BG.T_TT: 0.8, BG.T_FR: 0.25}
RUN_P = {BG.T_TUBE: 0.45, BG.T_OLD: 0.35, BG.T_TT: 0.4, BG.T_FR: 0.15}

# ---------------------------------------------------------------- primitives
def tube(S, a, b, r, col, n=4, mat="paint"):
    """n-sided prism between 3D points a, b (pipe / cable), untextured vertex colour."""
    d = (b[0] - a[0], b[1] - a[1], b[2] - a[2]); L = math.sqrt(d[0] ** 2 + d[1] ** 2 + d[2] ** 2)
    if L < 1e-4:
        return
    d = (d[0] / L, d[1] / L, d[2] / L)
    up = (0, 0, 1) if abs(d[2]) < .9 else (1, 0, 0)
    s = (d[1] * up[2] - d[2] * up[1], d[2] * up[0] - d[0] * up[2], d[0] * up[1] - d[1] * up[0]); sl = math.sqrt(sum(x * x for x in s)) or 1
    s = (s[0] / sl, s[1] / sl, s[2] / sl)
    t = (d[1] * s[2] - d[2] * s[1], d[2] * s[0] - d[0] * s[2], d[0] * s[1] - d[1] * s[0])
    ring = []
    for i in range(n):
        ang = 2 * math.pi * (i + .5) / n; c, sn = math.cos(ang) * r, math.sin(ang) * r
        ring.append((s[0] * c + t[0] * sn, s[1] * c + t[1] * sn, s[2] * c + t[2] * sn))
    c4 = col4(col)
    for i in range(n):
        o0, o1 = ring[i], ring[(i + 1) % n]
        S.quad(mat, (a[0] + o0[0], a[1] + o0[1], a[2] + o0[2]), (b[0] + o0[0], b[1] + o0[1], b[2] + o0[2]),
               (b[0] + o1[0], b[1] + o1[1], b[2] + o1[2]), (a[0] + o1[0], a[1] + o1[1], a[2] + o1[2]), (o0[0] + o1[0], o0[1] + o1[1], o0[2] + o1[2]), None, c4)


def pline(S, pts, r, col, n=3, mat="paint"):
    for a, b in zip(pts, pts[1:]):
        tube(S, a, b, r, col, n, mat)


def sag_pts(p0, p1, sag, seg):
    return [(p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t, p0[2] + (p1[2] - p0[2]) * t - sag * 4 * t * (1 - t)) for t in (k / seg for k in range(seg + 1))]


def cable(S, p0, p1, sag, col, r=.01, seg=5, n=3):
    pline(S, sag_pts(p0, p1, sag, seg), r, col, n)


def mix(a, b, k):
    return tuple(int(a[i] + (b[i] - a[i]) * k) for i in range(3))


# ---------------------------------------------------------------- facade layout helpers
def _free(wins, u0, u1, v0, v1, pad=0.08):
    """True if the rect [u0,u1]x[v0,v1] on the wall touches no window / door / shop opening (+pad)."""
    for wn in wins:
        a, b = wn["u"] - wn["w"] / 2 - pad, wn["u"] + wn["w"] / 2 + pad
        c, d = wn["v0"] - pad, wn["v0"] + wn["h"] + pad
        if u0 < b and u1 > a and v0 < d and v1 > c:
            return False
    return True


def _exposed(e, u0, u1, v):
    """The wall is free (no neighbour against it) on [u0,u1] from height v up."""
    L = e["L"]
    return any(f0 * L - .05 <= u0 and u1 <= f1 * L + .05 and v0 <= v + .05 for f0, f1, v0 in e["segs"])


def _occ_ok(occ, u0, u1):
    return all(u1 < a or u0 > b for a, b in occ)


# ---------------------------------------------------------------- parts
def downpipe(S, f, u, vt, rs, col, fh):
    """Roof rain-water pipe: 45-degree outlet from the parapet, optional hopper head, straight run with rusty clips, shoe at the bottom."""
    r = rs.uniform(.04, .055); w = r + .03
    tube(S, f.P(u, 0.0, vt + .2), f.P(u, w, vt), r * .9, col, 6)
    if rs.random() < .45:
        wbox(S, f, "paint", u - .1, u + .1, 0.0, w + r + .03, vt - .3, vt - .04, shade(col, .9), bottom=True)
    vb = .3
    tube(S, f.P(u, w, vt), f.P(u, w, vb), r, col, 6)
    tube(S, f.P(u, w, vb), f.P(u, w + .15, .08), r, col, 6)
    rc = rs.choice(RUST); v = vb + rs.uniform(.4, .9)
    while v < vt - .35:
        wbox(S, f, "iron", u - r - .018, u + r + .018, 0.0, w + r + .012, v, v + .035, rc, bottom=False)
        v += fh * rs.uniform(.85, 1.1)
    if rs.random() < .4:                                          # dirt streak under the shoe
        _streak(S, f, u + .05, .32, .02, .25, .12, (70, 68, 60))


def _streak(S, f, u, vtop, vbot, wtop, wbot, col, w=.004):
    """Tapered dark stain on the wall (rust / algae / dirt run-off)."""
    if vtop - vbot < .05:
        return
    S.quad("paint", f.P(u - wbot / 2, w, vbot), f.P(u + wbot / 2, w, vbot), f.P(u + wtop / 2, w, vtop), f.P(u - wtop / 2, w, vtop), f.dir(0, 1), None, col4(col))


def meters(S, f, u0, v0, cols, rows, rs, up_to=None):
    """Cluster of electricity meter boxes (small dark sight glass each) + the cables going up to the floor-line run."""
    bw, bh = .24, .32
    for i in range(cols):
        for j in range(rows):
            if rows * cols > 2 and rs.random() < .12:
                continue
            c = rs.choice(METER); d = rs.uniform(.11, .16)
            ua, va = u0 + i * (bw + .03), v0 + j * (bh + .04)
            wbox(S, f, "paint", ua, ua + bw, 0.0, d, va, va + bh, c, bottom=True, cside=shade(c, .85))
            S.quad("iron", f.P(ua + .06, d + .003, va + .17), f.P(ua + bw - .06, d + .003, va + .17), f.P(ua + bw - .06, d + .003, va + .25),
                   f.P(ua + .06, d + .003, va + .25), f.dir(0, 1), None, col4((40, 44, 46)))
            if rs.random() < .2:
                _streak(S, f, ua + bw / 2, va - .01, va - rs.uniform(.3, .9), .12, .03, (78, 70, 60))
    if up_to is not None:
        top = v0 + rows * (bh + .04)
        for k in range(rs.randint(2, 4)):
            uc = u0 + (cols * (bw + .03)) * (k + .5) / 4
            wob = rs.uniform(-.06, .06)
            pline(S, [f.P(uc, .05, top - .04), f.P(uc + wob, .07, (top + up_to) / 2), f.P(uc + wob * .5, .06, up_to)], rs.choice((.008, .011)), rs.choice(CABLE), 3)


def cable_run(S, f, u0, u1, v, rs, tray=False):
    """Cables along a floor line: 1-3 loose cables sagging between hooks, or a grey cable tray."""
    if tray:
        c = rs.choice(PVC[1:4])
        wbox(S, f, "paint", u0, u1, 0.0, .075, v - .05, v + .05, c, bottom=True, cside=shade(c, .85))
        return
    hooks = [u0] + [u0 + (u1 - u0) * k / max(1, int((u1 - u0) / 2.4)) for k in range(1, max(1, int((u1 - u0) / 2.4)))] + [u1]
    rc = rs.choice(RUST)
    for h in hooks[1:-1]:
        wbox(S, f, "iron", h - .015, h + .015, 0.0, .1, v - .03, v + .01, rc, bottom=False)
    for k in range(rs.randint(1, 2)):
        w = .05 + .025 * k; dv = -.02 * k; r = rs.choice((.007, .009, .012)); col = rs.choice(CABLE)
        for a, b in zip(hooks, hooks[1:]):
            cable(S, f.P(a, w, v + dv), f.P(b, w, v + dv), rs.uniform(.03, .09) * (b - a) / 2.4, col, r, 3)


def bracket(S, f, u, v, rs):
    """Orphan rusty L-bracket (old AC / sign mount): arm + diagonal brace."""
    c = rs.choice(RUST); arm = rs.uniform(.3, .45)
    wbox(S, f, "iron", u - .02, u + .02, 0.0, arm, v - .04, v, c, bottom=True)
    tube(S, f.P(u, 0.0, v - .35), f.P(u, arm - .03, v - .04), .012, c, 3, "iron")


# ---------------------------------------------------------------- walls
def _front(S, lot, e, f, L, wins, rs, gh, fh, modded):
    typ, H = lot["typ"], lot["H"]
    occ = []
    pvc = PVC[int(lot["seed"] * 997) % len(PVC)]
    if L >= 2.4 and not modded and rs.random() < PIPE_P.get(typ, .3):
        us = [.13, L - .13]
        if rs.random() < .5:
            us.reverse()
        for u in us:
            if _exposed(e, u - .1, u + .1, 0.0) and _free(wins, u - .12, u + .12, 0.0, H):
                downpipe(S, f, u, H - rs.uniform(.15, .35), rs, pvc, fh); occ.append((u - .2, u + .2)); break
    run_v = gh + rs.uniform(.1, .32)
    do_run = rs.random() < RUN_P.get(typ, .2) and run_v < H - .6 and _free(wins, .05, L - .05, run_v - .08, run_v + .06, .02) and _exposed(e, 0.0, L, run_v)
    if typ in METER_P and rs.random() < METER_P[typ]:
        cols, rows = ((rs.randint(2, 4), rs.randint(2, 3)) if typ == BG.T_TT else (rs.randint(1, 2), rs.randint(1, 2)))
        cw, ch = cols * .27, rows * .36
        cands = []
        for g in sorted((g for g in wins if g["fi"] == -1 and g["t"] in ("door", "shop")), key=lambda g: g["u"]):
            cands += [g["u"] + g["w"] / 2 + .07, g["u"] - g["w"] / 2 - .07 - cw]
        rs.shuffle(cands)
        v0 = rs.uniform(1.45, 1.75)
        for u0 in cands:
            if .1 <= u0 and u0 + cw <= L - .1 and _occ_ok(occ, u0, u0 + cw) and _free(wins, u0, u0 + cw, v0, v0 + ch, .03) and v0 + ch < gh - .4 \
                    and _exposed(e, u0, u0 + cw, 0.0):
                meters(S, f, u0, v0, cols, rows, rs, run_v if do_run else None); occ.append((u0, u0 + cw)); break
    if do_run:
        cable_run(S, f, -.02 if _exposed(e, 0.0, .1, run_v) else .1, L + .02 if _exposed(e, L - .1, L, run_v) else L - .1, run_v, rs, tray=rs.random() < .15)
        if rs.random() < .3:                                       # junction box where the drop cables arrive
            ub = rs.choice((.35, L - .7))
            if 0 < ub < L - .35 and _free(wins, ub, ub + .32, run_v + .06, run_v + .46, .03) and _occ_ok(occ, ub, ub + .32):
                c = rs.choice(METER)
                wbox(S, f, "paint", ub, ub + .32, 0.0, .12, run_v + .06, run_v + .46, c, bottom=True, cside=shade(c, .85))
    up_v = gh + fh + rs.uniform(.05, .25)
    if not modded and rs.random() < .15 and up_v < H - .5 and _free(wins, .05, L - .05, up_v - .06, up_v + .04, .02) and _exposed(e, 0.0, L, up_v):
        cable_run(S, f, .05, L - .05, up_v, rs)
    if not modded and rs.random() < .14:
        for _ in range(3):
            u = rs.uniform(.4, L - .4); v = gh + fh * rs.randint(0, 2) + rs.uniform(.6, 1.6)
            if v < H - .3 and _free(wins, u - .1, u + .1, v - .4, v + .05, .05) and _occ_ok(occ, u - .1, u + .1) and _exposed(e, u - .1, u + .1, v - .4):
                bracket(S, f, u, v, rs)
                if _free(wins, u + .4, u + .7, v - .4, v + .05, .05) and u + .7 < L:
                    bracket(S, f, u + rs.uniform(.45, .6), v, rs)
                break


def _side(S, lot, e, f, L, wins, rs, gh, fh, ua, ub):
    """Side wall, only its part [ua, ub] (the 5 m next to the street front: what the street sees)."""
    H, col = lot["H"], lot["col"]
    stain = mix(shade(col, .62), (64, 62, 54), .4)
    for f0, f1, v0 in e["segs"]:
        u0, u1 = max(f0 * e["L"], .2, ua), min(f1 * e["L"], L - .2, ub)
        if u1 - u0 < .8 or H - v0 < 2.0:
            continue
        if rs.random() < .28:                                      # water pipe from the roof tank down the exposed wall, branches into each floor
            for _ in range(3):
                u = rs.uniform(u0 + .25, u1 - .25)
                if _free(wins, u - .1, u + .1, v0, H, .05):
                    break
            else:
                u = None
            if u is not None:
                pc = rs.choice(PVC[:3] + [(34, 34, 36), (120, 96, 76)])
                r = rs.uniform(.016, .024); w = r + .02; vb = v0 + .15 if v0 > .1 else .25
                pline(S, [f.P(u, -.35, H + .28), f.P(u, w, H + .28), f.P(u, w, vb)], r, pc, 4)
                v = gh + .35
                while v < H - .3:
                    if v > vb + .2 and rs.random() < .6:
                        du = rs.choice((-.3, .3))
                        if _free(wins, min(u, u + du) - .05, max(u, u + du) + .05, v - .05, v + .05, .03) and u0 < u + du < u1:
                            pline(S, [f.P(u, w, v), f.P(u + du, w, v), f.P(u + du, 0.0, v)], r * .8, pc, 4)
                    v += fh
                rc = rs.choice(RUST); v = vb + .5
                while v < H - .2:
                    wbox(S, f, "iron", u - r - .012, u + r + .012, 0.0, w + r + .008, v, v + .025, rc, bottom=False)
                    v += rs.uniform(1.4, 2.2)
        if rs.random() < .35:                                      # overflow stubs with run-off stains
            for _ in range(rs.randint(1, 2)):
                u = rs.uniform(u0, u1); v = rs.uniform(max(v0 + 1.0, gh), H - .4)
                if v > v0 + .5 and _free(wins, u - .1, u + .1, v - 1.5, v + .05, .03):
                    tube(S, f.P(u, 0.0, v), f.P(u, .13, v - .02), .018, rs.choice(PVC[:3]), 4)
                    _streak(S, f, u, v - .03, max(v0 + .05, v - rs.uniform(.8, 2.6)), rs.uniform(.12, .22), .04, stain)
        if v0 >= 2.0 and rs.random() < .3:                         # damp band where the lower neighbour's roof meets the wall (jagged top)
            n = max(2, int((u1 - u0) / 1.2)); dc = mix(col, stain, .45)
            for k in range(n):
                a, b = u0 + (u1 - u0) * k / n, u0 + (u1 - u0) * (k + 1) / n
                if _free(wins, a, b, v0, v0 + .6, .02):
                    S.quad("paint", f.P(a, .004, v0 + .02), f.P(b, .004, v0 + .02), f.P(b, .004, v0 + rs.uniform(.2, .55)), f.P(a, .004, v0 + rs.uniform(.2, .55)),
                           f.dir(0, 1), None, col4(dc))


# ---------------------------------------------------------------- lot entry
def lot_clutter(S, lot, grid=None):
    """Facade clutter of one lot into soup S (after neardetail.lot_detail: reuses the window layout it cached in edge["_w"])."""
    if not ON or lot.get("whole") or "edges" not in lot:
        return
    typ, H, seed = lot["typ"], lot["H"], lot["seed"]
    fh = max(lot["floorH"], 2.5)
    gh = ND.GH.get(typ, 3.6)
    mo = lot.get("_mod")
    key = "clut|%.5f|%.2f|%.2f" % (seed, lot["c"][0], lot["c"][1])
    n = len(lot["ring"]); kind = {e["i"]: e["kind"] for e in lot["edges"]}
    for e in lot["edges"]:
        if not e["segs"] or e["L"] < 1.5 or e["kind"] not in (BG.K_FRONT, BG.K_SIDE):
            continue
        L = min(e["L"], 63.0); f = Fr(e["a"], e["b"])
        front = e["kind"] == BG.K_FRONT
        wins = e.get("_w")
        if wins is None:
            wins = WL.windows(typ, seed, fh, L, H, 0 if front else 1) if typ in WL.GH else []
        rs = random.Random("%s|%d" % (key, e["i"]))
        if front and typ != BG.T_MOD:
            _front(S, lot, e, f, L, wins, rs, gh, fh, mo is not None and mo.get("i") == e["i"])
        elif not front:                                            # side wall: the 5 m next to an adjacent street front (back walls: rarely)
            if kind.get((e["i"] - 1) % n) == BG.K_FRONT:
                _side(S, lot, e, f, L, wins, rs, gh, fh, 0.0, 5.0)
            elif kind.get((e["i"] + 1) % n) == BG.K_FRONT:
                _side(S, lot, e, f, L, wins, rs, gh, fh, L - 5.0, L)
            elif rs.random() < .1:
                _side(S, lot, e, f, L, wins, rs, gh, fh, 0.0, L)


# ---------------------------------------------------------------- tile export (build_city.tile_export): Clut_/ClutW_ merged into Near_<cell>_NoCol
_NODE_RE = re.compile(r"^Near_(-?\d+)_(-?\d+)_(?:NoCol|Clut|ClutW)\.npz$")      # files start with Near_: tiles.export_names keeps them out of city.glb


def near_nodes(cdir):
    """Near_<ix>_<iz>_NoCol node names of every cell that has a Near_, Clut_ or ClutW_ file (sorted like tiles.split_near)."""
    out = set()
    for fn in os.listdir(cdir):
        m = _NODE_RE.match(fn)
        if m:
            out.add("Near_%s_%s_NoCol" % m.groups())
    return sorted(out)


def near_paths(cdir, nm):
    c = nm[5:-6]
    return [p for p in (os.path.join(cdir, nm + ".npz"), os.path.join(cdir, "Near_%s_Clut.npz" % c), os.path.join(cdir, "Near_%s_ClutW.npz" % c)) if os.path.exists(p)]
