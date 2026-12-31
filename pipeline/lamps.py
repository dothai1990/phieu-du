"""Street lamps (2026-12-30): Hanoi grey-green arm posts on main streets, smaller ones on wider residential streets, cast-iron lantern posts along the
lakeside of Đinh Tiên Hoàng / Lê Thái Tổ / Hàng Khay; on Old Quarter lanes no posts, a short arm on the utility pole / wall bracket (pole_lamp, drawn by wires).
Baked low-tri geometry in the Wire_ soups (like the poles). Placement is a pure function of roads + buildings + lake + pole points + OSM tree nodes (posts
keep off the trunks), with every random draw seeded by the road id, so any window gives the same lamps (trees.py keeps its trunks off them through wires.lamp_points)."""
import math, random
import osmdata as O
import groundgen as G
import roadmask as RM
import kit

MAIN_HW = ("primary", "primary_link", "secondary", "secondary_link", "tertiary", "tertiary_link")
DUAL_HW = ("primary", "secondary")                  # two-way ways of these: lamps alternate sides
SIDE_HW = ("residential", "unclassified", "living_street")
LAKE_STREETS = ("Đinh Tiên Hoàng", "Lê Thái Tổ", "Hàng Khay")
LAKE_REACH = 45.0            # a lake-street sample this close to the water gets lanterns on the water side
MIN_W = 7.0                  # narrower Old Quarter streets get no post (lamps hang on the poles)
STEP = {"lantern": (20.0, 25.0), "arm": (27.0, 33.0), "street": (30.0, 36.0)}
PRIO = {"lantern": 0, "arm": 1, "street": 2}
GAP = 12.0                   # junctions / parallel ways: the lower-priority lamp within this distance is dropped
LAT = .5                     # post axis behind the kerb outer edge
POLE_GAP = 1.6               # to a utility pole
WALL_GAP = .5                # to a building wall
TREE_GAP = 1.2               # to a mapped OSM tree trunk (planted trunks are kept off the posts by trees.py LAMP_CLEAR)
SHIFTS = (0.0, 2.0, -2.0, 4.0, -4.0)

POST = (108, 124, 112, 255)          # Hanoi grey-green steel
IRON = (46, 66, 54, 255)             # dark green cast iron
HEAD = (150, 156, 156, 255)
GLASS = (236, 226, 188, 255)


class _Walls:
    """Building ring edges + footprints: 'is this spot clear of every wall'."""
    def __init__(self, buildings):
        self.g = O.SegGrid(20.0)
        self.rings = [b["ring"] for b in buildings]
        for k, r in enumerate(self.rings):
            self.g.add_line(list(r) + [r[0]], k)

    def clear(self, x, y):
        if any(d < WALL_GAP for d, _ in self.g.within((x, y), WALL_GAP)):
            return False
        return not any(O.pip((x, y), self.rings[k]) for k in {k for _, k in self.g.within((x, y), 20.0)})


def _trees(roads, x0, y0, x1, y1):
    """SegGrid of the OSM tree trunks in the rect. A node mapped on the asphalt is stepped to the pavement by trees.off_road (kerb + 0.8..2.6 m, straight
    out from the centreline), so for those the whole of that stretch is kept free."""
    rm = RM.RoadMask(roads)
    g = O.SegGrid(20.0)
    for i, (x, y, _) in enumerate(O.load_trees()):
        if not (x0 <= x <= x1 and y0 <= y <= y1):
            continue
        g.add_line([(x, y), (x + 1e-3, y)], i)
        if not rm.on_road(x, y):
            continue
        best = None
        for d, (hw, _rid, a, b, _u) in rm.cg.within((x, y), rm.maxhw + 6.0):
            if d < hw and (best is None or d - hw < best[0]):
                best = (d - hw, hw, O.seg_dist((x, y), a, b)[1])
        if best is None:
            continue
        hw, q = best[1], best[2]
        ux, uy = x - q[0], y - q[1]
        n = math.hypot(ux, uy)
        if n > 1e-6:
            k0, k1 = (hw + G.KERB_W + .8) / n, (hw + G.KERB_W + 2.6) / n
            g.add_line([(q[0] + ux * k0, q[1] + uy * k0), (q[0] + ux * k1, q[1] + uy * k1)], i)
    return g


def _walk(pts, d0, step):
    """Samples (x, y, tx, ty, k) every `step` m along the whole way, first at d0."""
    d, k = d0, 0
    for a, b in zip(pts, pts[1:]):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        if L < 1e-6:
            continue
        tx, ty = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        while d < L:
            yield a[0] + tx * d, a[1] + ty * d, tx, ty, k
            d += step; k += 1
        d -= L


def _oneway(r):
    v = str(r.get("tags", {}).get("oneway", "")).lower()
    return -1 if v == "-1" else 1 if v in ("yes", "1", "true") else 0


def place(roads, buildings, bounds, lake, poles, clear, oq_road):
    """-> [dict(x, y, kind, dx, dy, rid, k)] with (x, y) inside `bounds` (dx, dy = unit vector towards the carriageway). poles = [(x, y)] of utility
    poles; clear(x, y) = off every carriageway and zebra (wires.pole_clear); oq_road(r) = Old Quarter way."""
    xmin, ymin, xmax, ymax = bounds
    m = GAP + 6.0
    walls = _Walls(buildings)
    shore = O.SegGrid(30.0)
    if lake and lake[0]:
        shore.add_line(list(lake[0]) + [lake[0][0]], 0)
    pg = O.SegGrid(20.0)
    for i, p in enumerate(poles):
        pg.add_line([p, (p[0] + 1e-3, p[1])], i)

    def water_d(x, y):
        return min((d for d, _ in shore.within((x, y), LAKE_REACH + 15.0)), default=1e9)

    reach = m + 16.0                                     # candidates reach lat + slide beyond bounds + m
    trunks = _trees(roads, xmin - reach, ymin - reach, xmax + reach, ymax + reach)
    cands = []
    for r in roads:
        t = r.get("tags", {})
        if not r["name"] or r["hw"] not in MAIN_HW + SIDE_HW or t.get("tunnel") or t.get("bridge"):
            continue
        w = G.road_w(r)
        oqr = oq_road(r)
        if oqr and (w < MIN_W or r["hw"] in SIDE_HW):
            continue
        lake_st = any(r["name"].endswith(s) for s in LAKE_STREETS)
        base = "arm" if r["hw"] in MAIN_HW and not oqr else "street"
        rr = random.Random("lamp|%d" % r["id"])
        ow = _oneway(r)
        one = rr.choice((-1, 1))
        lat = w / 2 + G.KERB_W + LAT
        # lake streets walk at the lantern spacing; the far side keeps every other sample
        step = rr.uniform(*STEP["lantern" if lake_st else base])
        for x, y, tx, ty, k in _walk(r["pts"], rr.uniform(3.0, step * .8), step):
            if not (xmin - m - lat < x < xmax + m + lat and ymin - m - lat < y < ymax + m + lat):
                continue
            px, py = -ty, tx
            kind = base
            if ow:
                s = -ow                                  # right-hand traffic: the kerb is on the right of the travel direction
            elif r["hw"] in DUAL_HW:
                s = 1 if k % 2 == 0 else -1
            else:
                s = one
            if lake_st and water_d(x, y) < LAKE_REACH:
                lake_side = 1 if water_d(x + px * lat, y + py * lat) < water_d(x - px * lat, y - py * lat) else -1
                s = -lake_side if k % 3 == 2 else lake_side      # mostly the water side (one-way ways too), every third post across
                kind = "lantern" if s == lake_side else "arm"
            elif lake_st and k % 3 == 2:
                continue                                 # away from the water the closer lantern spacing is thinned
            for sh in SHIFTS:
                qx, qy = x + tx * sh + s * px * lat, y + ty * sh + s * py * lat
                if (clear(qx, qy) and not G.on_water((qx, qy), lake) and not pg.within((qx, qy), POLE_GAP) and not trunks.within((qx, qy), TREE_GAP)
                        and walls.clear(qx, qy)):
                    cands.append({"x": qx, "y": qy, "kind": kind, "dx": -s * px, "dy": -s * py, "rid": r["id"], "k": k})
                    break
    cands.sort(key=lambda c: (PRIO[c["kind"]], c["rid"], c["k"]))
    cg = O.SegGrid(20.0)
    for i, c in enumerate(cands):
        cg.add_line([(c["x"], c["y"]), (c["x"] + 1e-3, c["y"])], i)
    out = []
    for i, c in enumerate(cands):                        # dropped when ANY higher-priority candidate is near (not greedy: window independent)
        if any(j < i for _, j in cg.within((c["x"], c["y"]), GAP)):
            continue
        if xmin <= c["x"] < xmax and ymin <= c["y"] < ymax:
            out.append(c)
    return out


# ---------------------------------------------------------------- models
def _head(S, x, y, z, dx, dy, ln, wd, th, col):
    """Lamp head box, long axis along (dx, dy), with a glass panel under it."""
    ax, ay = -dy * wd / 2, dx * wd / 2
    c = [(x - ax, y - ay), (x + dx * ln - ax, y + dy * ln - ay), (x + dx * ln + ax, y + dy * ln + ay), (x + ax, y + ay)]
    p = kit.probe()
    for i, hint in enumerate(((dy, -dx), (dx, dy), (-dy, dx), (-dx, -dy))):
        a, b = c[i], c[(i + 1) % 4]
        S.quad("atlas", (a[0], a[1], z), (b[0], b[1], z), (b[0], b[1], z + th), (a[0], a[1], z + th), (hint[0], hint[1], 0), [p] * 4, col)
    for zz, nz, cc in ((z + th, 1, col), (z, -1, GLASS)):
        S.quad("atlas", *[(q[0], q[1], zz) for q in c], (0, 0, nz), [p] * 4, cc)


def _arm(S, x, y, dx, dy, z0, reach, rise, r, col, seg):
    pts = [(x + dx * reach * (1 - math.cos(a)), y + dy * reach * (1 - math.cos(a)), z0 + rise * math.sin(a))
           for a in (math.pi / 2 * .97 * i / seg for i in range(seg + 1))]
    for a, b in zip(pts, pts[1:]):
        kit.tube(S, a, b, r, col, 3)
    return pts[-1]


def _lantern(S, x, y, z):
    """Glass lantern (4 sides) sitting at z, with a pyramid cap."""
    p = kit.probe()
    lo = [(x + sx * .11, y + sy * .11, z) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    hi = [(x + sx * .17, y + sy * .17, z + .34) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    top = (x, y, z + .56)
    for i, hint in enumerate(((0, -1, 0), (1, 0, 0), (0, 1, 0), (-1, 0, 0))):
        j = (i + 1) % 4
        S.quad("atlas", lo[i], lo[j], hi[j], hi[i], hint, [p] * 4, GLASS)
        S.tri("atlas", [hi[i], hi[j], top], [p] * 3, [IRON] * 3, None)


def draw(S, lamp):
    x, y, dx, dy = lamp["x"], lamp["y"], lamp["dx"], lamp["dy"]
    if lamp["kind"] == "lantern":
        kit.tube(S, (x, y, 0.0), (x, y, .65), .16, IRON, 5)
        kit.tube(S, (x, y, .65), (x, y, 3.7), .065, IRON, 4)
        ax, ay = -dy, dx                                   # side lanterns along the kerb
        for sg in (-1, 1):
            tip = (x + ax * sg * .48, y + ay * sg * .48, 3.35)
            kit.tube(S, (x, y, 3.1), tip, .028, IRON, 3)
            _lantern(S, tip[0], tip[1], 3.35)
        _lantern(S, x, y, 3.7)
        return
    main = lamp["kind"] == "arm"
    H = 8.4 if main else 6.4
    if main:
        kit.tube(S, (x, y, 0.0), (x, y, 1.0), .14, POST, 5)
        kit.tube(S, (x, y, 1.0), (x, y, H), .09, POST, 4)
    else:
        kit.tube(S, (x, y, 0.0), (x, y, H), .08, POST, 4)      # the small post: one shaft, no base collar
    tip = _arm(S, x, y, dx, dy, H, 1.5 if main else 1.0, .9 if main else .6, .05 if main else .04, POST, 3 if main else 2)
    _head(S, tip[0] - dx * .05, tip[1] - dy * .05, tip[2] - .1, dx, dy, .6 if main else .45, .26 if main else .2, .14, HEAD)


def pole_lamp(S, x, y, z, dx, dy):
    """Short bracket lamp on an Old Quarter pole / wall."""
    tip = _arm(S, x, y, dx, dy, z, .8, .3, .03, HEAD, 1)
    _head(S, tip[0] - dx * .04, tip[1] - dy * .04, tip[2] - .08, dx, dy, .36, .18, .1, HEAD)
