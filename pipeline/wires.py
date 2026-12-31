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
import lamps as LP
import styles
from citygen import Soup, Frame, shade

POLE_COL = (168, 166, 160, 255)
WIRE_COL = (22, 22, 24, 255)
CABLE_COL = (45, 45, 48, 255)
POLE_H = 7.8


LANE_HW = ("residential", "tertiary", "tertiary_link", "secondary", "secondary_link", "primary", "unclassified", "living_street")


# 2026-12-30 Old Quarter (styles OLD_QUARTER box): lanes get far-layer poles / wall brackets with messy bundles (before: near layer only, invisible from a distance)
OQ_STEP = (21.0, 27.0)       # pole spacing
OQ_MARGIN = .15              # narrow pavements: pole axis this far outside the kerb
OQ_POLE_H = 7.6
OQ_WALL_H = 5.9              # anchor height on a facade when there is no pavement
OQ_BOX = None


def use_style(name):
    global OQ_BOX
    OQ_BOX = getattr(styles.load(name), "OLD_QUARTER", None)


use_style("hanoi")


def oq_road(r):
    """Old Quarter way: decided by the mean point of the whole way (the same in every window)."""
    if not OQ_BOX or r["hw"] not in LANE_HW or r["name"].endswith(LP.LAKE_STREETS):
        return False
    x = sum(p[0] for p in r["pts"]) / len(r["pts"]); y = sum(p[1] for p in r["pts"]) / len(r["pts"])
    return OQ_BOX[0] <= x < OQ_BOX[2] and OQ_BOX[1] <= y < OQ_BOX[3]


def _fgrid(fl):
    g = O.SegGrid(30.0)            # facade midpoints as degenerate segments -> neighbourhood queries
    for k, (m, n, a, c, bid) in enumerate(fl):
        g.add_line([m, (m[0] + 1e-3, m[1])], k)
    return g


# 2026-12-31 (anh: "dây điện nối chéo qua 2 bên phố"): a wire may go over a street only about straight across (on a pole / wall bracket at both ends),
# never diagonally from one side to the other. Along-street wires are untouched. Checked independently by check_wires.py.
MAX_OFF = 20.0               # degrees off the street normal
CROSS_PAD = 7.0              # a crossing is at most carriageway width + this long (~3.5 m of pavement per side)


class Streets:
    """Centre-line segments of the kerbed + pedestrian ways (not zebras) in 25 m cells; the crossing rule of every wire. Pure geometry: window independent."""
    CELL = 25.0

    def __init__(self, roads):
        self.segs, self.cells = [], {}
        for r in roads:
            if G.is_crossing(r) or not (r["hw"] in G.KERBED or r["hw"] == "pedestrian"):
                continue
            w = G.road_w(r)
            for a, b in zip(r["pts"], r["pts"][1:]):
                L = math.hypot(b[0] - a[0], b[1] - a[1])
                if L < 1e-6:
                    continue
                i = len(self.segs)
                self.segs.append((a, b, (b[0] - a[0]) / L, (b[1] - a[1]) / L, w, r["name"], r["id"]))
                for k in self._keys(min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])):
                    self.cells.setdefault(k, []).append(i)

    def _keys(self, x0, y0, x1, y1):
        c = self.CELL
        return ((i, j) for i in range(int(x0 // c), int(x1 // c) + 1) for j in range(int(y0 // c), int(y1 // c) + 1))

    def near(self, x0, y0, x1, y1):
        seen = set()
        for k in self._keys(x0, y0, x1, y1):
            seen.update(self.cells.get(k, ()))
        return [self.segs[i] for i in sorted(seen)]

    def cut(self, p, q):
        """Segments whose centre line the chord p -> q goes through."""
        side = lambda u, v, w: (v[0] - u[0]) * (w[1] - u[1]) - (v[1] - u[1]) * (w[0] - u[0])      # noqa: E731
        return [sg for sg in self.near(min(p[0], q[0]), min(p[1], q[1]), max(p[0], q[0]), max(p[1], q[1]))
                if side(p, q, sg[0]) * side(p, q, sg[1]) < 0 and side(sg[0], sg[1], p) * side(sg[0], sg[1], q) <= 0]

    def _along(self, p, q, dx, dy, cut_seg):
        """The wire runs along another street (both ends beside it, parallel, not through it) and only passes the mouth of `cut_seg`."""
        _, _, cux, cuy, _, cname, _ = cut_seg
        by = {}
        for sg in self.near(min(p[0], q[0]) - 20, min(p[1], q[1]) - 20, max(p[0], q[0]) + 20, max(p[1], q[1]) + 20):
            by.setdefault(sg[6], []).append(sg)
        cut_ids = {sg[6] for sg in self.cut(p, q)}
        for rid, segs in by.items():
            if rid in cut_ids or (cname and segs[0][5] == cname):
                continue
            for e in (p, q):
                dist, sg = min(((O.seg_dist(e, sg[0], sg[1])[0], sg) for sg in segs), key=lambda v: v[0])
                if (dist > sg[4] / 2 + 8.0 or abs(sg[2] * dx + sg[3] * dy) < math.cos(math.radians(20))
                        or abs(sg[2] * cux + sg[3] * cuy) >= math.cos(math.radians(35))):
                    break
            else:
                return True
        return False

    def ok(self, p, q):
        """May a wire hang between plan points p and q?"""
        L = math.hypot(q[0] - p[0], q[1] - p[1])
        if L < 2.0:
            return True
        dx, dy = (q[0] - p[0]) / L, (q[1] - p[1]) / L
        lim = math.sin(math.radians(MAX_OFF))
        for sg in self.cut(p, q):
            if abs(sg[2] * dx + sg[3] * dy) <= lim and L <= sg[4] + CROSS_PAD:
                continue
            if not self._along(p, q, dx, dy, sg):
                return False
        return True


def _front_pt(fac, tag, t, out):
    """Point on facade `tag`: t = offset from the middle (share of its length), out = metres off the wall."""
    m, n, a, c, bid = fac[tag]
    return m[0] + n[0] * out + t * (c[0] - a[0]), m[1] + n[1] * out + t * (c[1] - a[1])


def reachable(st, x, y, fac, near, out=.1):
    """The (distance, tag) facades of `near` a drop cable from (x, y) may run to (none across a street at a slant)."""
    return [(d, tag) for d, tag in near if st.ok((x, y), _front_pt(fac, tag, 0.0, out))]


def drop_target(st, x, y, fac, tag, t, out=.1):
    """Facade point of a drop cable: the drawn offset t, or the middle of the front when t would tilt it too far."""
    p = _front_pt(fac, tag, t, out)
    return p if st.ok((x, y), p) else _front_pt(fac, tag, 0.0, out)


def across(st, st_from, F, FG, x, y, ux, uy, sd, width):
    """Wall anchor straight across the street from (x, y): (ux, uy) = street direction, sd = +-1 the side looked at. None when no wall there
    can be reached within the rule. st_from = further points the anchor must also be able to see (the other end of the line)."""
    nx, ny = -uy * sd, ux * sd
    for tilt in (0.0, 9.0, -9.0, 17.0, -17.0):
        c, sn = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
        dx, dy = nx * c - ny * sn, nx * sn + ny * c
        t = _wall_hit(x, y, dx, dy, F, FG, 2.0, width + CROSS_PAD)
        if t is None:
            continue
        q = (x + dx * (t - .12), y + dy * (t - .12))
        if st.cut((x, y), q) and st.ok((x, y), q) and all(st.ok(p, q) for p in st_from):
            return q
    return None


def route(st, e0, e1, F, FG):
    """The wire line between two pole anchors (x, y, tx, ty, height, wall) -> [(a, b, crossing)] pieces. Allowed as it is: one piece. Else (the poles stand on
    opposite sides, or the chord cuts a bend): the line stays on one pole's side and goes straight over at the other pole, to a wall bracket opposite it.
    No wall to take it: [] (no line). Second value = that bracket or None."""
    p0, p1 = e0[:2], e1[:2]
    if st.ok(p0, p1):
        return [(e0, e1, False)], None
    cut = st.cut(p0, p1)
    for near, far, first in ((e1, e0, False), (e0, e1, True)):              # cross at the end pole first, else at the start pole
        for sg in cut[:2]:
            ux, uy, w = sg[2], sg[3], sg[4]
            sd = 1 if (far[0] - near[0]) * -uy + (far[1] - near[1]) * ux > 0 else -1
            q = across(st, [far[:2]], F, FG, near[0], near[1], ux, uy, sd, w)
            if q is None:
                continue
            L = math.hypot(q[0] - near[0], q[1] - near[1])
            cx, cy = (q[0] - near[0]) / L, (q[1] - near[1]) / L
            if first:
                cross = ((near[0], near[1], -cx, -cy, near[4], near[5]), (q[0], q[1], -cx, -cy, OQ_WALL_H, True), True)
            else:
                cross = ((q[0], q[1], -cx, -cy, OQ_WALL_H, True), (near[0], near[1], -cx, -cy, near[4], near[5]), True)
            wall = (q[0], q[1], far[2], far[3], OQ_WALL_H, True)
            along = (wall, far, False) if first else (far, wall, False)
            return ([cross, along] if first else [along, cross]), (q[0], q[1], cx, cy)
    return [], None


def bracket(S, x, y, dx, dy, h=OQ_WALL_H):
    """Wall bracket holding a street crossing; (dx, dy) = out of the wall."""
    kit.tube(S, (x - dx * .12, y - dy * .12, h), (x + dx * .22, y + dy * .22, h), .035, (90, 90, 90, 255), 3)
    kit.tube(S, (x, y, h - .5), (x, y, h + .25), .03, (90, 90, 90, 255), 3)


def _wall_hit(x, y, dx, dy, F, FG, tmin, tmax=12.0):
    """Distance along (dx, dy) from (x, y) to the first facade edge, or None."""
    best = None
    for _, tag in FG.within((x, y), 22.0):
        a, c = F[tag][2], F[tag][3]
        ex, ey = c[0] - a[0], c[1] - a[1]
        den = dx * ey - dy * ex
        if abs(den) < 1e-9:
            continue
        t = ((a[0] - x) * ey - (a[1] - y) * ex) / den
        u = ((a[0] - x) * dy - (a[1] - y) * dx) / den
        if tmin < t < tmax and 0.0 <= u <= 1.0 and (best is None or t < best):
            best = t
    return best


def _oq_spot(r, x, y, tx, ty, si, F, FG, cg, xg):
    """Old Quarter pole at this sample: just behind the kerb (never on the carriageway / zebra, never inside the facade), else a bracket on the wall."""
    s0 = 1 if random.Random("oqside|%d" % r["id"]).random() < .5 else -1
    lmin = G.road_w(r) / 2 + G.KERB_W + OQ_MARGIN
    hits = {}
    for sd in (s0, -s0):
        dx, dy = -ty * sd, tx * sd
        for sh in SHIFTS:
            bx, by = x + tx * sh, y + ty * sh
            t = _wall_hit(bx, by, dx, dy, F, FG, 2.0)            # footprints may stand inside the drawn width
            if sh == 0.0:
                hits[sd] = t
            lat = lmin + .15
            if t is not None:
                if t - .2 < lmin:                                # wall right at the kerb
                    continue
                lat = min(lat, t - .2)
            qx, qy = bx + dx * lat, by + dy * lat
            if pole_clear(cg, xg, qx, qy, OQ_MARGIN):
                return (qx, qy, sd, tx, ty, si, False)
    for sd in (s0, -s0):
        t = hits.get(sd)
        if t is not None:
            return (x - ty * sd * (t - .12), y + tx * sd * (t - .12), sd, tx, ty, si, True)
    return None


def road_poles(r, F, FG, cg, xg, lake, bounds, lane, oqr):
    """Pole spots of one way: [(x, y, side, tx, ty, sample index, wall)]; wall = Old Quarter facade anchor instead of a pole."""
    xmin, ymin, xmax, ymax = bounds
    rng = random.Random(r["id"] * 31 + 5)
    step = rng.uniform(*OQ_STEP) if oqr else rng.uniform(32, 40) if lane else rng.uniform(26, 34)
    poles = []
    for si, (x, y, tx, ty) in enumerate(_resample(r["pts"], step)):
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
        if oqr:                                                  # Old Quarter: at the kerb, one side per way; no pavement -> wall bracket
            sp = _oq_spot(r, x, y, tx, ty, si, F, FG, cg, xg)
            if sp:
                poles.append(sp)
            continue
        s = 1 if len(side[1]) >= len(side[-1]) else -1
        if not side[s]:
            continue
        lat = max(min(side[s]) - 1.25, 2.0)
        if KERB_FIX:
            lmin = G.road_w(r) / 2 + G.KERB_W + POLE_MARGIN      # first spot behind this street's own kerb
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
            poles.append((qx, qy, s, tx, ty, si, False))
            continue
        poles.append((x + s * px_ * lat, y + s * py_ * lat, s, tx, ty, si, False))
    return poles


LAMP_PAD = 6.0               # = tree window (trees.TREE_PAD 48) - tile wire window (tilebuild.WIRE_PAD 42): one placement serves both steps
_LAMPS = [None, None, None]  # [prep fingerprint, window, lamps] of the last placement in this process


def lamp_points(roads, buildings, bounds, lake, grids=None):
    """Street lamps inside `bounds` (lamps.place), kept clear of the utility poles of every way. Also the tree step's keep-out list.
    Memoised: placement is window independent, so a later window inside the last computed one (bounds + LAMP_PAD) is just filtered."""
    key = (len(roads), hash(tuple(r["id"] for r in roads)), sum(len(r["pts"]) for r in roads), len(buildings), hash(tuple(b["id"] for b in buildings)),
           len(lake[0]) if lake and lake[0] else 0, KERB_FIX, OQ_BOX, tuple(Z.STREETS))
    w = _LAMPS[1]
    if _LAMPS[0] != key or not (w[0] <= bounds[0] and w[1] <= bounds[1] and w[2] >= bounds[2] and w[3] >= bounds[3]):
        w = (bounds[0] - LAMP_PAD, bounds[1] - LAMP_PAD, bounds[2] + LAMP_PAD, bounds[3] + LAMP_PAD)
        _LAMPS[:] = [key, w, _lamp_points(roads, buildings, w, lake, grids)]
    return [p for p in _LAMPS[2] if bounds[0] <= p["x"] < bounds[2] and bounds[1] <= p["y"] < bounds[3]]


def _lamp_points(roads, buildings, bounds, lake, grids):
    cg, xg = grids or road_grids(roads)
    wide = (bounds[0] - 20.0, bounds[1] - 20.0, bounds[2] + 20.0, bounds[3] + 20.0)
    fac = facades(buildings); fgrid = _fgrid(fac)
    lfac = facades(buildings, True); lgrid = _fgrid(lfac)
    pts = []
    for r in roads:
        detail = _detail_road(r)
        if not detail and r["hw"] not in LANE_HW:
            continue
        oqr = oq_road(r)
        lane = not detail
        F, FG = (lfac, lgrid) if lane or oqr else (fac, fgrid)
        pts += [(p[0], p[1]) for p in road_poles(r, F, FG, cg, xg, lake, wide, lane, oqr) if not p[6]]
    return LP.place(roads, buildings, bounds, lake, pts, lambda x, y: pole_clear(cg, xg, x, y), oq_road)


def _detail_road(r):
    return any(s in r["name"] for s in Z.STREETS) and r["hw"] not in ("footway", "path", "steps", "pedestrian", "cycleway")


def oq_pole(S, x, y, tx, ty, s, k, wall, rs, fac, fgrid, st):
    """Far-layer Old Quarter pole (or wall bracket): cross-arms, boxes, slack coils, drop cables to both sides, a bracket lamp on every other one."""
    ax, ay = -ty, tx
    dx, dy = -s * ax, -s * ay                                # towards the carriageway
    h = OQ_WALL_H if wall else OQ_POLE_H
    if wall:
        kit.tube(S, (x - dx * .12, y - dy * .12, h), (x + dx * .22, y + dy * .22, h), .035, (90, 90, 90, 255), 3)
        kit.tube(S, (x, y, h - .5), (x, y, h + .25), .03, (90, 90, 90, 255), 3)
    else:
        kit.tube(S, (x, y, 0), (x, y, h), .11, POLE_COL, 5)
        for dz, w in ((-.15, .5), (-.55, .38)):
            kit.tube(S, (x - ax * w, y - ay * w, h + dz), (x + ax * w, y + ay * w, h + dz), .03, (90, 90, 90, 255), 3)
        if k % 5 == 2:
            _block(S, x + tx * .25, y + ty * .25, h - 2.5, .5, .75, (118, 122, 126, 255))
        for i in range(rs.randint(1, 2)):                     # meter / junction boxes
            _block(S, x + tx * rs.choice((-.2, .2)), y + ty * rs.choice((-.2, .2)), 3.0 + i * .6 + rs.uniform(0, .3), .3, .45,
                   rs.choice(((190, 190, 186, 255), (70, 72, 74, 255), (160, 150, 120, 255))))
    if rs.random() < .7:                                      # coil of spare cable (the near layer adds more)
        rc, zc, o = rs.uniform(.28, .45), h - rs.uniform(1.0, 2.0), rs.choice((-.16, .16))
        ring = [(x + tx * math.sin(a) * rc + dx * o, y + ty * math.sin(a) * rc + dy * o, zc + math.cos(a) * rc * 1.15)
                for a in (2 * math.pi * i / 5 for i in range(6))]
        for a, b in zip(ring, ring[1:]):
            kit.tube(S, a, b, .045, CABLE_COL, 3)
    near = reachable(st, x, y, fac, sorted(fgrid.within((x, y), 16.0)))
    for _ in range(min(len(near), rs.randint(2, 3))):
        d, tag = near[rs.randrange(min(len(near), 8))]
        t = rs.uniform(-.35, .35)
        tgt = drop_target(st, x, y, fac, tag, t) + (rs.uniform(3.8, 6.2),)
        cable(S, (x, y, h - rs.uniform(.4, 1.8)), tgt, .2 + d * .025, rs.choice((CABLE_COL, WIRE_COL)), rs.choice((.016, .022)), 3)
    if k % 2 == 0:
        LP.pole_lamp(S, x, y, 5.3, dx, dy)


def oq_span(S, p0, p1, rs, cross=False):
    """Far-layer messy bundle between two Old Quarter anchors (x, y, tx, ty, height, wall): power wires, thick telecom bundles, loose cables.
    cross = the short piece over the street: the power pair, one thick bundle, one loose cable."""
    (x0, y0, tx0, ty0, h0, w0), (x1, y1, tx1, ty1, h1, w1) = p0, p1
    span = math.hypot(x1 - x0, y1 - y0)

    def run(off, dz, sag, col, r, seg, end=None):
        o0 = off * (.35 if w0 else 1.0); o1 = (off if end is None else end) * (.35 if w1 else 1.0)
        z0 = max(h0 + dz * (.5 if w0 else 1.0), 4.7); z1 = max(h1 + dz * (.5 if w1 else 1.0), 4.7)
        drop = min(sag * span / 25.0, .75)
        cable(S, (x0 - ty0 * o0, y0 + tx0 * o0, z0), (x1 - ty1 * o1, y1 + tx1 * o1, z1), max(drop, sag * .5) if cross else drop, col, r, seg)
    for off in (-.38, .38):
        run(off, -.15, rs.uniform(.2, .4), WIRE_COL, .015, 2)
    for side in ((-1,) if cross else (-1, 1)):               # thick bundles (merged telecom cables)
        run(side * rs.uniform(.05, .25), rs.uniform(-2.2, -1.3), rs.uniform(.35, .75), CABLE_COL, rs.uniform(.055, .08), 3)
    for _ in range(1 if cross else rs.randint(2, 3)):        # loose cables, each with its own sag
        o = rs.uniform(.15, .7) * rs.choice((-1, 1))         # crosses the axis: free tangle, no extra triangles
        run(o, rs.uniform(-2.7, -.5), rs.uniform(.35, 1.4), rs.choice((CABLE_COL, WIRE_COL, (30, 30, 34, 255))), rs.choice((.018, .024, .03)), 3, -o * rs.uniform(.3, 1.1))


def oq_tangle(N, p0, p1, rs):
    """Near layer (shown within ~150 m): the Old Quarter mess of one along-street span: loose cables, a bundle that splits and rejoins, a dangling loop."""
    (x0, y0, tx0, ty0, h0, w0), (x1, y1, tx1, ty1, h1, w1) = p0, p1
    span = math.hypot(x1 - x0, y1 - y0)
    if span < 1.0:
        return
    nx, ny = -(y1 - y0) / span, (x1 - x0) / span

    def end(first, off, dz):
        x, y, tx, ty, h, w = p0 if first else p1
        o = off * (.35 if w else 1.0)
        return (x - ty * o, y + tx * o, max(h + dz * (.5 if w else 1.0), 4.6))

    def path(a, b, sag, bow, seg):                            # catenary with a sideways belly
        k = .35 if (w0 or w1) else 1.0
        return [(a[0] + (b[0] - a[0]) * t + nx * bow * k * math.sin(math.pi * t), a[1] + (b[1] - a[1]) * t + ny * bow * k * math.sin(math.pi * t),
                 a[2] + (b[2] - a[2]) * t - sag * 4 * t * (1 - t)) for t in (i / seg for i in range(seg + 1))]

    for i in range(2):                                        # loose cables: one tight, one heavy
        o = rs.uniform(-.55, .55)
        CL.pline(N, path(end(True, o, rs.uniform(-2.5, -.7)), end(False, -o * rs.uniform(.2, 1.0), rs.uniform(-2.5, -.7)),
                         rs.uniform(.25, .5) if i == 0 else rs.uniform(.7, 1.5) * min(span / 24.0, 1.0), rs.uniform(-.35, .35), 4), rs.choice((.012, .017, .023)), rs.choice(CL.CABLE), 3)
    if rs.random() < .55:                                     # bundle that splits mid-span and rejoins
        a, b = end(True, rs.uniform(-.2, .2), rs.uniform(-1.9, -1.1)), end(False, rs.uniform(-.2, .2), rs.uniform(-1.9, -1.1))
        sag, bow = rs.uniform(.3, .6), rs.uniform(.18, .42)
        for side, extra in ((1, 0.0), (-1, rs.uniform(.15, .55))):
            CL.pline(N, path(a, b, sag + extra, side * bow, 4), rs.choice((.022, .03)), rs.choice(CL.CABLE), 3)
    if rs.random() < .4:                                      # spare length drooping off the bundle
        t, dz = rs.uniform(.15, .75), rs.uniform(-1.8, -1.2)
        q = path(end(True, 0.0, dz), end(False, 0.0, dz), .45, 0.0, 20)
        i = int(t * 20)
        CL.pline(N, path(q[i], q[i + rs.randint(2, 4)], rs.uniform(.5, 1.1), rs.uniform(-.15, .15), 4), .015, rs.choice(CL.CABLE), 3)


def oq_cross(N, p0, p1, rs, fac, fgrid, st):
    """Near layer: cables straight over the street at one of the span's two anchors (x, y, tx, ty, height, wall) to the front opposite, 1 or 2 together."""
    if rs.random() > .65:
        return
    x, y, tx, ty, h, w = p0 if rs.random() < .5 else p1
    first = rs.choice((-1, 1))
    for sd in (first, -first):
        q = across(st, (), fac, fgrid, x, y, tx, ty, sd, 14.0)
        if q is None:
            continue
        za, zb = min(h - rs.uniform(.3, 1.6), 6.6), rs.uniform(5.0, 6.4)
        for i in range(1 + (rs.random() < .55)):
            o = i * rs.uniform(.12, .3)
            CL.cable(N, (x + tx * o, y + ty * o, za - i * .2), (q[0] + tx * o * .5, q[1] + ty * o * .5, zb - i * .15), rs.uniform(.15, .5) + i * .12,
                     rs.choice(CL.CABLE), rs.choice((.016, .022)), 3)
        return


def oq_coil(N, x, y, tx, ty, s, wall, rs):
    """Near layer: one big coil of spare cable hung on the road face of an Old Quarter pole / bracket."""
    if rs.random() > .5:
        return
    dx, dy = s * ty, -s * tx                                  # towards the carriageway
    rc, o = rs.uniform(.3, .46), rs.uniform(.16, .22)
    zc, tw = (OQ_WALL_H if wall else OQ_POLE_H) - rs.uniform(1.1, 2.3), rs.uniform(-.12, .12)
    CL.pline(N, [(x + tx * math.sin(a) * rc + dx * (o + tw * math.cos(a)), y + ty * math.sin(a) * rc + dy * (o + tw * math.cos(a)), zc + math.cos(a) * rc * 1.15)
                 for a in (2 * math.pi * i / 6 for i in range(7))], rs.uniform(.032, .046), rs.choice(CL.CABLE), 3)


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
            cg.add_line(r["pts"], G.road_w(r) / 2 + G.KERB_W)
    return cg, xg


def pole_clear(cg, xg, x, y, margin=POLE_MARGIN):
    """True when (x, y) is outside every carriageway (+ kerb + margin) and off every zebra way."""
    if any(d < tag + margin for d, tag in cg.within((x, y), 8.0 + margin)):
        return False
    return not xg.within((x, y), XING_CLEAR)


def lane_pole(N, x, y, tx, ty, rs, fac, fgrid, st):
    """D31 near layer: concrete pole of an ordinary street (no cross-arm), 1-2 drop cables to the nearest facades, the tangle on most poles."""
    CL.tube(N, (x, y, 0.0), (x, y, LANE_H), .09, POLE_COL, 6)
    CL.tube(N, (x, y, LANE_H), (x, y, LANE_H + .12), .06, shade(POLE_COL, .8), 6)
    near = reachable(st, x, y, fac, sorted(fgrid.within((x, y), 14.0)))
    for d, tag in near[:rs.randint(1, 2)]:
        t = rs.uniform(-.3, .3)
        tgt = drop_target(st, x, y, fac, tag, t) + (rs.uniform(3.6, 6.4),)
        CL.cable(N, (x, y, LANE_H - rs.uniform(1.0, 2.2)), tgt, .2 + d * .02, CABLE_COL, .012, 3)
    if rs.random() < .6:
        pole_clutter(N, x, y, -ty, tx, tx, ty, rs, fac, fgrid, st, LANE_H, light=True)


def pole_clutter(N, x, y, ax, ay, tx, ty, rs, fac, fgrid, st, ph=POLE_H, light=False):
    """D31 near layer: the Hanoi tangle at one pole -> helix bundles hugging the pole, hanging loops, coils of spare cable, cables running down
    to a stack of strapped junction boxes, 2-4 extra drop cables to nearby facades. Own stream `rs` (the Detail-layer draws stay unchanged)."""
    cab = lambda: rs.choice(CL.CABLE)                                         # noqa: E731
    z_b = ph - rs.uniform(1.4, 2.0)                                       # centre of the knot
    for _ in range(rs.randint(1, 2 if light else 3)):                         # bundles wrapped around the pole
        a0 = rs.uniform(0, 2 * math.pi); turns = rs.uniform(.8, 1.8); rad = rs.uniform(.13, .17); z0 = z_b - rs.uniform(.3, .8); z1 = z_b + rs.uniform(.3, .9)
        CL.pline(N, [(x + rad * math.cos(a0 + 2 * math.pi * turns * t), y + rad * math.sin(a0 + 2 * math.pi * turns * t), z0 + (z1 - z0) * t)
                     for t in (k / 6 for k in range(7))], rs.choice((.016, .022, .03)), cab(), 3)
    for _ in range(rs.randint(1, 2) if light else rs.randint(2, 5)):          # slack loops hanging off the knot
        s0, s1 = rs.choice((-1, 1)), rs.uniform(-1, 1)
        p0 = (x + tx * .14 * s0, y + ty * .14 * s0, z_b + rs.uniform(-.4, .5))
        p1 = (x + tx * .14 * s1 + ax * rs.uniform(-.2, .2), y + ty * .14 * s1 + ay * rs.uniform(-.2, .2), z_b + rs.uniform(-.6, .3))
        CL.cable(N, p0, p1, rs.uniform(.25, .8), cab(), rs.choice((.009, .012, .016)), 3)
    for _ in range((rs.random() < .45) if light else rs.randint(0, 2) + (rs.random() < .55)):   # coil of spare cable on the pole
        sd = rs.choice((-1, 1)); rc = rs.uniform(.24, .4); zc = rs.uniform(4.3, 6.2) - rc
        cx, cy = x + ax * sd * (.13 + .03), y + ay * sd * (.13 + .03)
        col = cab(); tw = rs.uniform(-.15, .15)
        for ring in range(1 if light else 2):
            o = ring * .035
            pts = [(cx + (tx * math.sin(a) * rc + ax * sd * (o + tw * math.cos(a) * .2)), cy + (ty * math.sin(a) * rc + ay * sd * (o + tw * math.cos(a) * .2)),
                    zc + math.cos(a) * rc * 1.15) for a in (2 * math.pi * k / 6 for k in range(7))]
            CL.pline(N, pts, rs.uniform(.035, .05) if light else rs.uniform(.028, .042), col, 3)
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
    near = reachable(st, x, y, fac, sorted(fgrid.within((x, y), 16.0)))
    for _ in range(min(len(near), rs.randint(1, 2) if light else rs.randint(2, 4))):                         # extra drop cables to facades (spread over the nearby fronts)
        d, tag = near[rs.randrange(len(near))]
        t = rs.uniform(-.4, .4)
        tgt = drop_target(st, x, y, fac, tag, t) + (rs.uniform(3.4, 7.0),)
        CL.cable(N, (x + rs.uniform(-.15, .15), y + rs.uniform(-.15, .15), z_b + rs.uniform(-.5, .5)), tgt, .2 + d * .025 * rs.uniform(.6, 1.4), cab(),
                 rs.choice((.009, .012, .015)), 4)


def build(roads, buildings, bounds, lake, own=None, spans_out=None, near_out=None, poles_out=None, lamps_out=None, clip=None):
    """-> ({cell: Soup} NoCol detail, {cell: Soup} sidewalks): poles + cables along detail streets, drop cables, motorbikes.
    bounds = window (Blender x east / y north). own = scene rect [x0, z0, x1, z1] (half-open): poles and spans whose owner point lies outside it are not written
    (they stay in the pole list as span ends); None = write everything in the window. spans_out (list) receives (road id, k, x0, y0, x1, y1) of every written span.
    near_out (dict, D31 tiles): receives {cell: Soup} near-layer clutter (pole tangles / coils / boxes, extra drop and span cables), same owners as the
    poles / spans; None (v1 build) = no clutter, Detail output unchanged. poles_out (list, check only) receives (road id, k, x, y, lane) of every written pole.
    lamps_out (list) receives every written street lamp (dict of lamps.place).
    clip (2026-12-30, tiles of a region with a v1 build): Old Quarter poles and street lamps only inside this rect (= v1 BOUNDS), else check_tiles Detail != v1."""
    xmin, ymin, xmax, ymax = bounds
    nget = lambda p: near_out.setdefault(G.cell_of(p[0], p[1]), Soup())       # noqa: E731
    clut = near_out is not None and CL.ON
    hw_of = {}          # street name -> widest carriageway width of its ways (D32: groundgen.road_w)
    for r in roads:
        hw_of[r["name"]] = max(hw_of.get(r["name"], 0.0), G.road_w(r))

    def mine(x, y):
        return own is None or (own[0] <= x < own[2] and own[1] <= -y < own[3])

    fac = facades(buildings)
    fgrid = _fgrid(fac)
    lfac = lgrid = None                                          # D31 lane poles / Old Quarter: every building edge counts as a facade
    buckets, sides = {}, {}
    get = lambda p: buckets.setdefault(G.cell_of(p[0], p[1]), Soup())
    sg = Z.street_grid(roads)
    cg, xg = road_grids(roads) if KERB_FIX else (None, None)
    st = Streets(roads)
    npole = 0
    for ri, r in enumerate(roads):
        detail = _detail_road(r)
        oqr = oq_road(r)
        lane = not detail                                        # D31: ordinary street -> pole line only in the near layer, unless Old Quarter
        if lane and not (r["hw"] in LANE_HW and (clut or oqr)):
            continue
        if (lane or oqr) and lfac is None:
            lfac = facades(buildings, True); lgrid = _fgrid(lfac)
        F, FG = (lfac, lgrid) if lane or oqr else (fac, fgrid)
        wb = (max(bounds[0], clip[0]), max(bounds[1], clip[1]), min(bounds[2], clip[2]), min(bounds[3], clip[3])) if (oqr and clip) else bounds
        poles = road_poles(r, F, FG, cg, xg, lake, wb, lane, oqr) if (wb[0] < wb[2] and wb[1] < wb[3]) else []
        for (x, y, s, tx, ty, k, wall) in poles:
            if not mine(x, y):
                continue
            if poles_out is not None and not wall:
                poles_out.append((r["id"], k, round(x, 3), round(y, 3), lane))
            if oqr:
                oq_pole(get((x, y)), x, y, tx, ty, s, k, wall, random.Random("oqpole|%d|%d" % (r["id"], k)), F, FG, st)
                if clut:
                    pole_clutter(nget((x, y)), x, y, -ty, tx, tx, ty, random.Random("pclut|%d|%d" % (r["id"], k)), F, FG, st,
                                 OQ_WALL_H + .6 if wall else OQ_POLE_H, light=True)
                    oq_coil(nget((x, y)), x, y, tx, ty, s, wall, random.Random("oqcoil|%d|%d" % (r["id"], k)))
                continue
            if lane:
                lane_pole(nget((x, y)), x, y, tx, ty, random.Random("lpole|%d|%d" % (r["id"], k)), F, FG, st)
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
            near = reachable(st, x, y, fac, sorted(fgrid.within((x, y), 16.0))[:8], .12)
            for d, tag in near[:2]:
                tgt = drop_target(st, x, y, fac, tag, prng.uniform(-1, 1) * .1, .12) + (prng.uniform(4.2, 6.6),)
                cable(S, (x, y, POLE_H - prng.uniform(1.2, 2.4)), tgt, .25 + d * .02, CABLE_COL, .013, 4)
            if clut:
                pole_clutter(nget((x, y)), x, y, ax, ay, tx, ty, random.Random("pclut|%d|%d" % (r["id"], k)), fac, fgrid, st)
        # spans: 3-4 power lines + 2 telecom bundles between neighbours; all follow the street
        for (x0, y0, s0, tx0, ty0, k0, w0), (x1, y1, s1, tx1, ty1, k1, w1) in zip(poles, poles[1:]):
            if math.hypot(x1 - x0, y1 - y0) > 48 or not mine(x0, y0):
                continue
            srng = random.Random("span|%d|%d" % (r["id"], k0))      # owner = START pole; seeded by it, not by the stream of the poles before it
            if spans_out is not None and (oqr or not lane):     # D31 lane spans (near only) are not in the D18 seam reference (seam_check builds without near_out)
                spans_out.append((r["id"], k0, round(x0, 3), round(y0, 3), round(x1, 3), round(y1, 3)))
            h0, h1 = (OQ_WALL_H if w0 else OQ_POLE_H, OQ_WALL_H if w1 else OQ_POLE_H) if oqr else (LANE_H, LANE_H) if lane else (POLE_H, POLE_H)
            pieces, br = route(st, (x0, y0, tx0, ty0, h0, w0), (x1, y1, tx1, ty1, h1, w1), F, FG)
            if br:                                               # wall bracket that takes the crossing (same layer as the line)
                bracket(nget((x0, y0)) if (lane and not oqr) else get((x0, y0)), br[0], br[1], -br[2], -br[3])
            for e0, e1, cross in pieces:
                (px0, py0, ptx0, pty0, ph0, _), (px1, py1, ptx1, pty1, ph1, _) = e0, e1
                span = math.hypot(px1 - px0, py1 - py0)
                ax0, ay0 = -pty0, ptx0; ax1, ay1 = -pty1, ptx1
                if oqr:
                    oq_span(get((x0, y0)), e0, e1, srng, cross)
                    if clut:
                        NS = nget((x0, y0))
                        if not cross:
                            oq_tangle(NS, e0, e1, random.Random("oqtangle|%d|%d" % (r["id"], k0)))
                        for _ in range(1 if cross else srng.randint(1, 2)):
                            off = srng.uniform(-.3, .3)
                            CL.cable(NS, (px0 + ax0 * off, py0 + ay0 * off, srng.uniform(4.8, 5.6)), (px1 + ax1 * off, py1 + ay1 * off, srng.uniform(4.8, 5.6)),
                                     srng.uniform(.2, .6) * max(span, 8.0) / 25.0, srng.choice(CL.CABLE), srng.choice((.01, .013, .016)), 3)
                    continue
                if lane:                                         # D31 lane span (near layer): 2 power wires + a loose bundle of 2-5 telecom cables
                    NS = nget((x0, y0))
                    for j in range(2 + (srng.randint(1, 2) if cross else srng.randint(2, 5))):
                        off = (-.25, .25)[j] if j < 2 else srng.uniform(-.35, .35)
                        dz = -.3 if j < 2 else srng.uniform(-2.2, -1.2)
                        CL.cable(NS, (px0 + ax0 * off, py0 + ay0 * off, ph0 + dz), (px1 + ax1 * off, py1 + ay1 * off, ph1 + dz + srng.uniform(-.15, .15)),
                                 srng.uniform(.4, 1.1) * max(span, 8.0) / 30.0, WIRE_COL if j < 2 else srng.choice(CL.CABLE), .01 if j < 2 else srng.choice((.011, .015, .021)), 3 if j < 2 else 4)
                    continue
                S = get((x0, y0))
                for off, dz, rad, col in ((-.7, -.35, .012, WIRE_COL), (0, -.2, .012, WIRE_COL), (.7, -.35, .012, WIRE_COL), (.3, -1.0, .015, WIRE_COL),
                                          (-.2, -1.8, .03, CABLE_COL), (.2, -2.1, .045, CABLE_COL), (0, -2.5, .03, CABLE_COL)):
                    if srng.random() < .15 and dz < -1.5:
                        continue
                    cable(S, (px0 + ax0 * off, py0 + ay0 * off, ph0 + dz), (px1 + ax1 * off, py1 + ay1 * off, ph1 + dz), srng.uniform(.35, .75) * max(span, 8.0) / 30.0, col, rad, 5)
                if clut and not cross:                           # D31 near layer: the loose bundle of thin telecom cables, each with its own sag
                    crng = random.Random("sclut|%d|%d" % (r["id"], k0)); NS = nget((x0, y0))
                    for _ in range(crng.randint(3, 7)):
                        off, dz = crng.uniform(-.45, .45), crng.uniform(-2.9, -1.5)
                        CL.cable(NS, (px0 + ax0 * off, py0 + ay0 * off, ph0 + dz), (px1 + ax1 * (off + crng.uniform(-.1, .1)), py1 + ay1 * (off + crng.uniform(-.1, .1)), ph1 + dz + crng.uniform(-.2, .2)),
                                 crng.uniform(.45, 1.15) * max(span, 8.0) / 30.0, crng.choice(CL.CABLE), crng.choice((.008, .01, .014, .02)), 5)
            if oqr and clut:                                     # cables straight over the street at one of the two poles
                oq_cross(nget((x0, y0)), (x0, y0, tx0, ty0, h0, w0), (x1, y1, tx1, ty1, h1, w1), random.Random("oqcross|%d|%d" % (r["id"], k0)), F, FG, st)
    for lp in lamp_points(roads, buildings, bounds, lake, (cg, xg) if KERB_FIX else None):      # 2026-12-30 street lamps (far layer)
        if mine(lp["x"], lp["y"]) and (clip is None or (clip[0] <= lp["x"] < clip[2] and clip[1] <= lp["y"] < clip[3])):
            LP.draw(get((lp["x"], lp["y"])), lp)
            if lamps_out is not None:
                lamps_out.append(lp)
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
            walk = min(4.0, d - hw_of.get(tag, 6.5) / 2 - G.KERB_W - G.APRON_W)   # D31: facade up to the groundgen apron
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
