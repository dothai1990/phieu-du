"""Street furniture for the detail zone (all NoCol): utility poles, sagging cable bundles (catenary), drop cables to facades,
transformer boxes, parked motorbikes. Returns {cell: Soup} merged into Detail_<cell>_NoCol by build_city.
Deterministic (seeded by OSM ids / positions); pure Python on citygen.Soup.
D18 P3b: tile independent. Every random draw is seeded by (road id, sample index along the whole way) or by the facade, never by a stream shared across poles, so a pole /
span looks the same in whatever window it is computed; `own` = scene rect of the tile: poles + drop cables are owned by their pole, spans by their START pole (and live in
the cell of that pole), parked bikes / sidewalks by position. Two tiles that both see a span therefore agree, and exactly one of them writes it.
"""
import math, random
import osmdata as O
import zone as Z
import groundgen as G
import kit
import clutter as CL
from citygen import Soup, Frame, shade

POLE_COL = (168, 166, 160, 255)
WIRE_COL = (22, 22, 24, 255)
CABLE_COL = (45, 45, 48, 255)
POLE_H = 7.8


LANE_HW = ("residential", "tertiary", "tertiary_link", "secondary", "secondary_link", "primary", "unclassified", "living_street")


def facades(buildings, every=False):
    """Detail facade edges (every=True: all ring edges, for the D31 lane poles): (mid, outward normal, a, b, building id)."""
    out = []
    for b in buildings:
        r = b["ring"]
        for i in (range(len(r)) if every else b.get("detail", ())):
            a, c = r[i], r[(i + 1) % len(r)]
            L = math.hypot(c[0] - a[0], c[1] - a[1])
            if L >= 3.0:
                out.append((((a[0] + c[0]) / 2, (a[1] + c[1]) / 2), ((c[1] - a[1]) / L, -(c[0] - a[0]) / L), a, c, b["id"]))
    return out


def _resample(pts, step):
    out = []; carry = 0.0
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        if L < 1e-6:
            continue
        d = carry
        while d < L:
            out.append((a[0] + (b[0] - a[0]) * d / L, a[1] + (b[1] - a[1]) * d / L, (b[0] - a[0]) / L, (b[1] - a[1]) / L))
            d += step
        carry = d - L
    return out


def cable(S, p0, p1, sag, col, r=.012, seg=6):
    pts = []
    for k in range(seg + 1):
        t = k / seg
        pts.append((p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t, p0[2] + (p1[2] - p0[2]) * t - sag * 4 * t * (1 - t)))
    for a, b in zip(pts, pts[1:]):
        kit.tube(S, a, b, r, col, 3)


SIDEWALK_H = .15             # D31: = groundgen.APRON_H (raised pavement behind the kerb)


def sidewalk(S, f, L, width, rng):
    """Raised pavement strip in front of a facade (collides: pigeon can land/walk on it) + kerb face."""
    col = rng.choice([(200, 190, 178, 255), (185, 180, 172, 255), (210, 200, 185, 255)])
    h = SIDEWALK_H; P = f.P; nn = (f.n[0], f.n[1], 0)
    S.quad("pavement", P(0, h, 0), P(L, h, 0), P(L, h, width), P(0, h, width), (0, 0, 1), [(0, 0), (L / 1.2, 0), (L / 1.2, width / 1.2), (0, width / 1.2)], col)
    S.quad("pavement", P(0, 0, width), P(L, 0, width), P(L, h, width), P(0, h, width), nn, [(0, 0), (L / 1.2, 0), (L / 1.2, .1), (0, .1)], shade(col, .75))


LANE_H = 7.2

# 1228: poles stand on the pavement, never on the carriageway or a zebra. KERB_FIX=False reproduces the old placement (used by data/work/poles_1228/poles.py "before").
KERB_FIX = True
POLE_MARGIN = .4             # pole axis keeps this far outside the kerb line (kerb outer edge = half width + KERB_W)
XING_CLEAR = 1.6             # pole axis keeps this far from a footway=crossing way (zebra half width ~1.5 + pole radius)
SHIFTS = (0.0, 2.0, -2.0, 4.0, -4.0, 6.0, -6.0)      # along-street slides tried (m) when the first spot is on a side street / zebra; none fits -> pole dropped


def road_grids(roads):
    """-> (carriageway grid, crossing grid): SegGrids of the kerbed roads (tag = half width + kerb) and of the footway=crossing ways, the same widths groundgen draws."""
    cg, xg = O.SegGrid(30.0), O.SegGrid(30.0)
    for r in roads:
        if G.is_crossing(r):
            xg.add_line(r["pts"], 0.0)
        elif r["hw"] in G.KERBED and r["hw"] in G.ROADS:
            cg.add_line(r["pts"], G.ROADS[r["hw"]][0] / 2 + G.KERB_W)
    return cg, xg


def pole_clear(cg, xg, x, y, margin=POLE_MARGIN):
    """True when (x, y) is outside every carriageway (+ kerb + margin) and off every zebra way."""
    if any(d < tag + margin for d, tag in cg.within((x, y), 8.0 + margin)):
        return False
    return not xg.within((x, y), XING_CLEAR)


def lane_pole(N, x, y, tx, ty, rs, fac, fgrid):
    """D31 near layer: concrete pole of an ordinary street (no cross-arm), 1-2 drop cables to the nearest facades, the tangle on most poles."""
    CL.tube(N, (x, y, 0.0), (x, y, LANE_H), .09, POLE_COL, 6)
    CL.tube(N, (x, y, LANE_H), (x, y, LANE_H + .12), .06, shade(POLE_COL, .8), 6)
    near = sorted(fgrid.within((x, y), 14.0))
    for d, tag in near[:rs.randint(1, 2)]:
        m, n, a, c, bid = fac[tag]
        t = rs.uniform(-.3, .3)
        tgt = (m[0] + n[0] * .1 + t * (c[0] - a[0]), m[1] + n[1] * .1 + t * (c[1] - a[1]), rs.uniform(3.6, 6.4))
        CL.cable(N, (x, y, LANE_H - rs.uniform(1.0, 2.2)), tgt, .2 + d * .02, CABLE_COL, .011, 4)
    if rs.random() < .6:
        pole_clutter(N, x, y, -ty, tx, tx, ty, rs, fac, fgrid, LANE_H, light=True)


def pole_clutter(N, x, y, ax, ay, tx, ty, rs, fac, fgrid, ph=POLE_H, light=False):
    """D31 near layer: the Hanoi tangle at one pole -> helix bundles hugging the pole, hanging loops, coils of spare cable, cables running down
    to a stack of strapped junction boxes, 2-4 extra drop cables to nearby facades. Own stream `rs` (the Detail-layer draws stay unchanged)."""
    cab = lambda: rs.choice(CL.CABLE)                                         # noqa: E731
    z_b = ph - rs.uniform(1.4, 2.0)                                       # centre of the knot
    for _ in range(rs.randint(1, 2 if light else 3)):                         # bundles wrapped around the pole
        a0 = rs.uniform(0, 2 * math.pi); turns = rs.uniform(.8, 1.8); rad = rs.uniform(.13, .17); z0 = z_b - rs.uniform(.3, .8); z1 = z_b + rs.uniform(.3, .9)
        CL.pline(N, [(x + rad * math.cos(a0 + 2 * math.pi * turns * t), y + rad * math.sin(a0 + 2 * math.pi * turns * t), z0 + (z1 - z0) * t)
                     for t in (k / 10 for k in range(11))], rs.choice((.014, .02, .028)), cab(), 3)
    for _ in range(rs.randint(1, 3) if light else rs.randint(2, 5)):          # slack loops hanging off the knot
        s0, s1 = rs.choice((-1, 1)), rs.uniform(-1, 1)
        p0 = (x + tx * .14 * s0, y + ty * .14 * s0, z_b + rs.uniform(-.4, .5))
        p1 = (x + tx * .14 * s1 + ax * rs.uniform(-.2, .2), y + ty * .14 * s1 + ay * rs.uniform(-.2, .2), z_b + rs.uniform(-.6, .3))
        CL.cable(N, p0, p1, rs.uniform(.25, .8), cab(), rs.choice((.008, .011, .015)), 5)
    for _ in range((rs.random() < .45) if light else rs.randint(0, 2) + (rs.random() < .55)):   # coil of spare cable on the pole
        sd = rs.choice((-1, 1)); rc = rs.uniform(.24, .4); zc = rs.uniform(4.3, 6.2) - rc
        cx, cy = x + ax * sd * (.13 + .03), y + ay * sd * (.13 + .03)
        col = cab(); tw = rs.uniform(-.15, .15)
        for ring in range(2):
            o = ring * .035
            pts = [(cx + (tx * math.sin(a) * rc + ax * sd * (o + tw * math.cos(a) * .2)), cy + (ty * math.sin(a) * rc + ay * sd * (o + tw * math.cos(a) * .2)),
                    zc + math.cos(a) * rc * 1.15) for a in (2 * math.pi * k / 10 for k in range(11))]
            CL.pline(N, pts, rs.uniform(.025, .04), col, 3)
        CL.tube(N, (x + ax * sd * .1, y + ay * sd * .1, zc + rc * 1.15 + .05), (cx, cy, zc + rc * 1.1), .02, (60, 60, 60), 3)
    zb = rs.uniform(3.0, 3.9)                                                 # strapped boxes + cables down the pole into them
    sd = rs.choice((-1, 1)); bx, by = (tx, ty) if rs.random() < .5 else (ax, ay)
    for k in range(rs.randint(0, 2) if light else rs.randint(1, 3)):
        sx, sy, sz = rs.uniform(.2, .34), rs.uniform(.1, .17), rs.uniform(.24, .42)
        c = rs.choice(CL.METER + [(36, 38, 40)])
        CL.obox(N, "paint", x + bx * sd * (.11 + sy / 2), y + by * sd * (.11 + sy / 2), zb, -by, bx, sx, sy, sz, c, bottom=True, cside=CL.shade(c, .85))
        zb += sz + rs.uniform(.04, .15)
    for _ in range(rs.randint(1, 2) if light else rs.randint(2, 4)):
        a = rs.uniform(0, 2 * math.pi); rr = rs.uniform(.12, .15); wob = rs.uniform(-.05, .05)
        CL.pline(N, [(x + rr * math.cos(a), y + rr * math.sin(a), z_b), (x + (rr + wob) * math.cos(a + .3), y + (rr + wob) * math.sin(a + .3), (z_b + zb) / 2),
                     (x + bx * sd * .14, y + by * sd * .14, zb)], rs.choice((.008, .011)), cab(), 3)
    near = sorted(fgrid.within((x, y), 16.0))
    for _ in range(min(len(near), rs.randint(1, 2) if light else rs.randint(2, 4))):                         # extra drop cables to facades (spread over the nearby fronts)
        d, tag = near[rs.randrange(len(near))]
        m, n, a, c, bid = fac[tag]
        t = rs.uniform(-.4, .4)
        tgt = (m[0] + n[0] * .1 + t * (c[0] - a[0]), m[1] + n[1] * .1 + t * (c[1] - a[1]), rs.uniform(3.4, 7.0))
        CL.cable(N, (x + rs.uniform(-.15, .15), y + rs.uniform(-.15, .15), z_b + rs.uniform(-.5, .5)), tgt, .2 + d * .025 * rs.uniform(.6, 1.4), cab(),
                 rs.choice((.008, .01, .013)), 5)


def build(roads, buildings, bounds, lake, own=None, spans_out=None, near_out=None, poles_out=None):
    """-> ({cell: Soup} NoCol detail, {cell: Soup} sidewalks): poles + cables along detail streets, drop cables, motorbikes.
    bounds = window (Blender x east / y north). own = scene rect [x0, z0, x1, z1] (half-open): poles and spans whose owner point lies outside it are not written
    (they stay in the pole list as span ends); None = write everything in the window. spans_out (list) receives (road id, k, x0, y0, x1, y1) of every written span.
    near_out (dict, D31 tiles): receives {cell: Soup} near-layer clutter (pole tangles / coils / boxes, extra drop and span cables), same owners as the
    poles / spans; None (v1 build) = no clutter, Detail output unchanged. poles_out (list, check only) receives (road id, k, x, y, lane) of every written pole."""
    xmin, ymin, xmax, ymax = bounds
    nget = lambda p: near_out.setdefault(G.cell_of(p[0], p[1]), Soup())       # noqa: E731
    clut = near_out is not None and CL.ON
    hw_of = {}
    for r in roads:
        hw_of.setdefault(r["name"], r["hw"])

    def mine(x, y):
        return own is None or (own[0] <= x < own[2] and own[1] <= -y < own[3])

    def fgrid_of(fl):
        g = O.SegGrid(30.0)            # facade midpoints as degenerate segments -> neighbourhood queries
        for k, (m, n, a, c, bid) in enumerate(fl):
            g.add_line([m, (m[0] + 1e-3, m[1])], k)
        return g
    fac = facades(buildings)
    fgrid = fgrid_of(fac)
    lfac = lgrid = None                                          # D31 lane poles (near layer only): every building edge counts as a facade
    buckets, sides = {}, {}
    get = lambda p: buckets.setdefault(G.cell_of(p[0], p[1]), Soup())
    sg = Z.street_grid(roads)
    cg, xg = road_grids(roads) if KERB_FIX else (None, None)
    npole = 0
    for ri, r in enumerate(roads):
        lane = False
        if not any(s in r["name"] for s in Z.STREETS) or r["hw"] in ("footway", "path", "steps", "pedestrian", "cycleway"):
            if not (clut and r["hw"] in LANE_HW):
                continue
            lane = True                                          # D31: ordinary street -> pole line drawn only in the near layer (city.glb unchanged)
            if lfac is None:
                lfac = facades(buildings, True); lgrid = fgrid_of(lfac)
        F, FG = (lfac, lgrid) if lane else (fac, fgrid)
        rng = random.Random(r["id"] * 31 + 5)
        poles = []
        for si, (x, y, tx, ty) in enumerate(_resample(r["pts"], rng.uniform(32, 40) if lane else rng.uniform(26, 34))):
            if not (xmin < x < xmax and ymin < y < ymax) or G.on_water((x, y), lake):
                continue
            px_, py_ = -ty, tx
            near = [F[tag] for d, tag in FG.within((x, y), 22.0)]
            if not near:
                continue
            side = {1: [], -1: []}
            for m, n, a, c, bid in near:
                lat = (m[0] - x) * px_ + (m[1] - y) * py_
                if n[0] * px_ + n[1] * py_ != 0 and (n[0] * px_ + n[1] * py_) * lat < 0:     # facade faces the road
                    side[1 if lat > 0 else -1].append(abs(lat))
            s = 1 if len(side[1]) >= len(side[-1]) else -1
            if not side[s]:
                continue
            lat = max(min(side[s]) - 1.25, 2.0)
            if KERB_FIX:
                lmin = G.ROADS.get(r["hw"], (6.0,))[0] / 2 + G.KERB_W + POLE_MARGIN      # first spot behind this street's own kerb
                if lat < lmin:
                    if min(side[s]) - .35 < lmin:                # no pavement between the kerb and the wall: no pole
                        continue
                    lat = lmin
                for sh in SHIFTS:                                # side street / zebra under the spot: slide along the street, else drop
                    qx, qy = x + tx * sh + s * px_ * lat, y + ty * sh + s * py_ * lat
                    if pole_clear(cg, xg, qx, qy):
                        break
                else:
                    continue
                poles.append((qx, qy, s, tx, ty, si))
                continue
            poles.append((x + s * px_ * lat, y + s * py_ * lat, s, tx, ty, si))
        for (x, y, s, tx, ty, k) in poles:
            if not mine(x, y):
                continue
            if poles_out is not None:
                poles_out.append((r["id"], k, round(x, 3), round(y, 3), lane))
            if lane:
                lane_pole(nget((x, y)), x, y, tx, ty, random.Random("lpole|%d|%d" % (r["id"], k)), F, FG)
                continue
            prng = random.Random("pole|%d|%d" % (r["id"], k))        # k = sample index along the whole way: the same in every window
            S = get((x, y))
            kit.tube(S, (x, y, 0), (x, y, POLE_H), .11, POLE_COL, 6)
            ax, ay = -ty, tx                                     # cross-arm axis (across the street)
            kit.tube(S, (x - ax * .8, y - ay * .8, POLE_H - .35), (x + ax * .8, y + ay * .8, POLE_H - .35), .035, (90, 90, 90, 255), 4)
            if k % 3 == 1:                                       # pole transformer
                _block(S, x + ax * .2, y + ay * .2, POLE_H - 2.4, .55, .8, (118, 122, 126, 255))
            if k % 2 == 0:                                       # meter / junction box
                _block(S, x + ax * .35, y + ay * .35, POLE_H - 3.2, .3, .5, (190, 190, 190, 255))
            # drop cables to the nearest 2 facades
            near = sorted(fgrid.within((x, y), 16.0))[:6]
            for d, tag in near[:2]:
                m, n, a, c, bid = fac[tag]
                tgt = (m[0] + n[0] * .12 + prng.uniform(-1, 1) * (c[0] - a[0]) * .1, m[1] + n[1] * .12 + prng.uniform(-1, 1) * (c[1] - a[1]) * .1, prng.uniform(4.2, 6.6))
                cable(S, (x, y, POLE_H - prng.uniform(1.2, 2.4)), tgt, .25 + d * .02, CABLE_COL, .013, 4)
            if clut:
                pole_clutter(nget((x, y)), x, y, ax, ay, tx, ty, random.Random("pclut|%d|%d" % (r["id"], k)), fac, fgrid)
        # spans: 3-4 power lines + 2 telecom bundles between neighbours; all follow the street
        for (x0, y0, s0, tx0, ty0, k0), (x1, y1, s1, tx1, ty1, k1) in zip(poles, poles[1:]):
            if math.hypot(x1 - x0, y1 - y0) > 48 or not mine(x0, y0):
                continue
            srng = random.Random("span|%d|%d" % (r["id"], k0))      # owner = START pole; seeded by it, not by the stream of the poles before it
            if spans_out is not None and not lane:              # D31 lane spans (near only) are not in the D18 seam reference (seam_check builds without near_out)
                spans_out.append((r["id"], k0, round(x0, 3), round(y0, 3), round(x1, 3), round(y1, 3)))
            span = math.hypot(x1 - x0, y1 - y0)
            ax0, ay0 = -ty0, tx0; ax1, ay1 = -ty1, tx1
            if lane:                                             # D31 lane span (near layer): 2 power wires + a loose bundle of 3-6 telecom cables
                NS = nget((x0, y0))
                for j in range(2 + srng.randint(3, 6)):
                    off = (-.25, .25)[j] if j < 2 else srng.uniform(-.35, .35)
                    dz = -.3 if j < 2 else srng.uniform(-2.2, -1.2)
                    CL.cable(NS, (x0 + ax0 * off, y0 + ay0 * off, LANE_H + dz), (x1 + ax1 * off, y1 + ay1 * off, LANE_H + dz + srng.uniform(-.15, .15)),
                             srng.uniform(.4, 1.1) * span / 30.0, WIRE_COL if j < 2 else srng.choice(CL.CABLE), .01 if j < 2 else srng.choice((.008, .011, .016)), 5)
                continue
            S = get((x0, y0))
            for off, dz, rad, col in ((-.7, -.35, .012, WIRE_COL), (0, -.2, .012, WIRE_COL), (.7, -.35, .012, WIRE_COL), (.3, -1.0, .015, WIRE_COL),
                                      (-.2, -1.8, .03, CABLE_COL), (.2, -2.1, .045, CABLE_COL), (0, -2.5, .03, CABLE_COL)):
                if srng.random() < .15 and dz < -1.5:
                    continue
                cable(S, (x0 + ax0 * off, y0 + ay0 * off, POLE_H + dz), (x1 + ax1 * off, y1 + ay1 * off, POLE_H + dz), srng.uniform(.35, .75) * span / 30.0, col, rad, 7)
            if clut:                                             # D31 near layer: the loose bundle of thin telecom cables, each with its own sag
                crng = random.Random("sclut|%d|%d" % (r["id"], k0)); NS = nget((x0, y0))
                for _ in range(crng.randint(3, 7)):
                    off, dz = crng.uniform(-.45, .45), crng.uniform(-2.9, -1.5)
                    CL.cable(NS, (x0 + ax0 * off, y0 + ay0 * off, POLE_H + dz), (x1 + ax1 * (off + crng.uniform(-.1, .1)), y1 + ay1 * (off + crng.uniform(-.1, .1)), POLE_H + dz + crng.uniform(-.2, .2)),
                             crng.uniform(.45, 1.15) * span / 30.0, crng.choice(CL.CABLE), crng.choice((.007, .009, .012, .018)), 7)
    # parked motorbikes along detail facades
    for m, n, a, c, bid in fac:
        rng = random.Random(bid * 13 + int(m[0] * 7) % 1000)
        L = math.hypot(c[0] - a[0], c[1] - a[1])
        if rng.random() < .35:
            continue
        f = Frame(a, c)
        d, q, tag = sg.nearest(m, 40.0)
        walk = 0.0
        if q is not None:      # sidewalk = space between facade and the road edge (road half-width from its class)
            walk = min(4.0, d - G.ROADS.get(hw_of.get(tag, "residential"), (6, 0, ""))[0] / 2 - G.KERB_W - G.APRON_W)   # D31: facade up to the groundgen apron
        if walk >= 0.25 and xmin < m[0] < xmax and ymin < m[1] < ymax and not G.on_water(m, lake):
            sidewalk(sides.setdefault(G.cell_of(*m), Soup()), f, L, walk, rng)
        else:
            walk = 0.0
        # old box bikes dropped in both modes (tile mode: bikes_place -> bikes.json), so v1 and tiles stay equal for check_tiles; rng is per facade, no draw shifts
    return buckets, sides


def _block(S, x, y, z0, w, h, col):
    """Small axis-aligned box (transformer / junction box)."""
    p = kit.probe()
    hw = w / 2
    for (a, b, hint) in (((x - hw, y - hw), (x + hw, y - hw), (0, -1)), ((x + hw, y - hw), (x + hw, y + hw), (1, 0)),
                         ((x + hw, y + hw), (x - hw, y + hw), (0, 1)), ((x - hw, y + hw), (x - hw, y - hw), (-1, 0))):
        S.quad("atlas", (a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z0 + h), (a[0], a[1], z0 + h), (hint[0], hint[1], 0), [p] * 4, col)
    S.quad("atlas", (x - hw, y - hw, z0 + h), (x + hw, y - hw, z0 + h), (x + hw, y + hw, z0 + h), (x - hw, y + hw, z0 + h), (0, 0, 1), [p] * 4, shade(col, 1.1))
