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
from citygen import Soup, Frame, shade

POLE_COL = (168, 166, 160, 255)
WIRE_COL = (22, 22, 24, 255)
CABLE_COL = (45, 45, 48, 255)
POLE_H = 7.8


def facades(buildings):
    """Detail facade edges: (mid, outward normal, a, b, building id)."""
    out = []
    for b in buildings:
        r = b["ring"]
        for i in b.get("detail", ()):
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


def build(roads, buildings, bounds, lake, own=None, spans_out=None):
    """-> ({cell: Soup} NoCol detail, {cell: Soup} sidewalks): poles + cables along detail streets, drop cables, motorbikes.
    bounds = window (Blender x east / y north). own = scene rect [x0, z0, x1, z1] (half-open): poles and spans whose owner point lies outside it are not written
    (they stay in the pole list as span ends); None = write everything in the window. spans_out (list) receives (road id, k, x0, y0, x1, y1) of every written span."""
    xmin, ymin, xmax, ymax = bounds
    hw_of = {}
    for r in roads:
        hw_of.setdefault(r["name"], r["hw"])

    def mine(x, y):
        return own is None or (own[0] <= x < own[2] and own[1] <= -y < own[3])

    fac = facades(buildings)
    fgrid = O.SegGrid(30.0)            # facade midpoints as degenerate segments -> neighbourhood queries
    for k, (m, n, a, c, bid) in enumerate(fac):
        fgrid.add_line([m, (m[0] + 1e-3, m[1])], k)
    buckets, sides = {}, {}
    get = lambda p: buckets.setdefault(G.cell_of(p[0], p[1]), Soup())
    sg = Z.street_grid(roads)
    npole = 0
    for ri, r in enumerate(roads):
        if not any(s in r["name"] for s in Z.STREETS) or r["hw"] in ("footway", "path", "steps", "pedestrian", "cycleway"):
            continue
        rng = random.Random(r["id"] * 31 + 5)
        poles = []
        for si, (x, y, tx, ty) in enumerate(_resample(r["pts"], rng.uniform(26, 34))):
            if not (xmin < x < xmax and ymin < y < ymax) or G.on_water((x, y), lake):
                continue
            px_, py_ = -ty, tx
            near = [fac[tag] for d, tag in fgrid.within((x, y), 22.0)]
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
            poles.append((x + s * px_ * lat, y + s * py_ * lat, s, tx, ty, si))
        for (x, y, s, tx, ty, k) in poles:
            if not mine(x, y):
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
        # spans: 3-4 power lines + 2 telecom bundles between neighbours; all follow the street
        for (x0, y0, s0, tx0, ty0, k0), (x1, y1, s1, tx1, ty1, k1) in zip(poles, poles[1:]):
            if math.hypot(x1 - x0, y1 - y0) > 48 or not mine(x0, y0):
                continue
            srng = random.Random("span|%d|%d" % (r["id"], k0))      # owner = START pole; seeded by it, not by the stream of the poles before it
            S = get((x0, y0))
            if spans_out is not None:
                spans_out.append((r["id"], k0, round(x0, 3), round(y0, 3), round(x1, 3), round(y1, 3)))
            span = math.hypot(x1 - x0, y1 - y0)
            ax0, ay0 = -ty0, tx0; ax1, ay1 = -ty1, tx1
            for off, dz, rad, col in ((-.7, -.35, .012, WIRE_COL), (0, -.2, .012, WIRE_COL), (.7, -.35, .012, WIRE_COL), (.3, -1.0, .015, WIRE_COL),
                                      (-.2, -1.8, .03, CABLE_COL), (.2, -2.1, .045, CABLE_COL), (0, -2.5, .03, CABLE_COL)):
                if srng.random() < .15 and dz < -1.5:
                    continue
                cable(S, (x0 + ax0 * off, y0 + ay0 * off, POLE_H + dz), (x1 + ax1 * off, y1 + ay1 * off, POLE_H + dz), srng.uniform(.35, .75) * span / 30.0, col, rad, 7)
    # parked motorbikes along detail facades
    for m, n, a, c, bid in fac:
        rng = random.Random(bid * 13 + int(m[0] * 7) % 1000)
        L = math.hypot(c[0] - a[0], c[1] - a[1])
        if rng.random() < .35:
            continue
        f = Frame(a, c)
        ang = math.atan2(f.t[1], f.t[0])
        d, q, tag = sg.nearest(m, 40.0)
        walk = 0.0
        if q is not None:      # sidewalk = space between facade and the road edge (road half-width from its class)
            walk = min(4.0, d - G.ROADS.get(hw_of.get(tag, "residential"), (6, 0, ""))[0] / 2 - G.KERB_W - G.APRON_W)   # D31: facade up to the groundgen apron
        if walk >= 0.25 and xmin < m[0] < xmax and ymin < m[1] < ymax and not G.on_water(m, lake):
            sidewalk(sides.setdefault(G.cell_of(*m), Soup()), f, L, walk, rng)
        else:
            walk = 0.0
        for _ in range(rng.randint(1, max(1, int(L / 3.0)))):
            u = rng.uniform(.8, L - .8); w = rng.uniform(.75, 1.2)
            p = f.P(u, 0, w)
            if not (xmin < p[0] < xmax and ymin < p[1] < ymax) or (walk and w > walk - .3):
                continue
            kit.motorbike(get(p), p[0], p[1], ang + (math.pi / 2 if rng.random() < .3 else 0) + (math.pi if rng.random() < .5 else 0), rng, SIDEWALK_H if walk else 0.0)
    return buckets, sides


def _block(S, x, y, z0, w, h, col):
    """Small axis-aligned box (transformer / junction box)."""
    p = kit.probe()
    hw = w / 2
    for (a, b, hint) in (((x - hw, y - hw), (x + hw, y - hw), (0, -1)), ((x + hw, y - hw), (x + hw, y + hw), (1, 0)),
                         ((x + hw, y + hw), (x - hw, y + hw), (0, 1)), ((x - hw, y + hw), (x - hw, y - hw), (-1, 0))):
        S.quad("atlas", (a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z0 + h), (a[0], a[1], z0 + h), (hint[0], hint[1], 0), [p] * 4, col)
    S.quad("atlas", (x - hw, y - hw, z0 + h), (x + hw, y - hw, z0 + h), (x + hw, y + hw, z0 + h), (x - hw, y + hw, z0 + h), (0, 0, 1), [p] * 4, shade(col, 1.1))
