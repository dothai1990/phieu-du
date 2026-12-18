"""Ground layer generators: road ribbons + kerbs, grass, lake water, stone embankment, ground base. Pure Python on top of citygen.Soup."""
import math
import osmdata as O
from citygen import Soup

CELL = 100.0
WATER_Y = -0.6
# highway -> (width m, surface height m, surface material)
ROADS = {"primary": (14, .14, "asphalt"), "primary_link": (7, .13, "asphalt"), "secondary": (11, .13, "asphalt"), "secondary_link": (6, .12, "asphalt"),
         "tertiary": (9, .12, "asphalt"), "tertiary_link": (6, .12, "asphalt"), "unclassified": (6, .11, "asphalt"), "residential": (6.5, .11, "asphalt"),
         "living_street": (5, .10, "asphalt"), "service": (4, .10, "asphalt"), "pedestrian": (5, .09, "pavement"), "footway": (2.2, .07, "pavement"),
         "path": (1.8, .06, "pavement"), "steps": (2, .07, "pavement"), "cycleway": (2, .07, "pavement"), "track": (3, .06, "pavement")}
KERBED = {"primary", "primary_link", "secondary", "secondary_link", "tertiary", "tertiary_link", "unclassified", "residential", "living_street", "service"}


def cell_of(x, y):
    return (math.floor(x / CELL), math.floor(-y / CELL))


def cell_name(prefix, c):
    return "%s_%d_%d" % (prefix, c[0], c[1])


def on_water(p, lake):
    outer, isl = lake
    return O.pip(p, outer) and not any(O.pip(p, i) for i in isl)


def resample(pts, step=5.0):
    out = [pts[0]]
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        k = max(1, int(math.ceil(L / step)))
        for j in range(1, k + 1):
            out.append((a[0] + (b[0] - a[0]) * j / k, a[1] + (b[1] - a[1]) * j / k))
    return out


def offsets(pts, hw):
    """Left/right offset polylines (averaged normals, miter clamped)."""
    n = len(pts); L, R = [], []
    for i in range(n):
        ds = []
        if i > 0:
            ds.append((pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]))
        if i < n - 1:
            ds.append((pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]))
        nx = ny = 0.0
        for dx, dy in ds:
            l = math.hypot(dx, dy) or 1
            nx += -dy / l; ny += dx / l
        l = math.hypot(nx, ny) or 1
        nx, ny = nx / l, ny / l
        k = 1.0 / max(0.5, l / len(ds)) if len(ds) == 2 else 1.0
        k = min(k, 1.8)
        L.append((pts[i][0] + nx * hw * k, pts[i][1] + ny * hw * k))
        R.append((pts[i][0] - nx * hw * k, pts[i][1] - ny * hw * k))
    return L, R


def build_ground_buckets(roads, lake, green, bounds, tess):
    """-> {cell: Soup} with roads, kerbs and grass. bounds=(xmin,ymin,xmax,ymax)."""
    xmin, ymin, xmax, ymax = bounds
    buckets = {}
    get = lambda c: buckets.setdefault(c, Soup())
    grid = O.SegGrid(25.0)
    for ri, r in enumerate(roads):
        w, h, _ = ROADS.get(r["hw"], (4, .08, "asphalt"))
        if r["hw"] in KERBED:
            grid.add_line(r["pts"], (ri, w / 2))
    for ri, r in enumerate(roads):
        if r["hw"] not in ROADS:
            continue
        w, h, mat = ROADS[r["hw"]]
        hw = w / 2
        pts = resample(r["pts"], 4.0)
        if len(pts) < 2:
            continue
        L, R = offsets(pts, hw)
        tone = 0.88 + 0.12 * ((r["id"] * 2654435761) % 1000) / 1000.0
        col = (int(255 * tone),) * 3 + (255,)
        for i in range(len(pts) - 1):
            mid = ((pts[i][0] + pts[i + 1][0]) / 2, (pts[i][1] + pts[i + 1][1]) / 2)
            if not (xmin < mid[0] < xmax and ymin < mid[1] < ymax) or on_water(mid, lake):
                continue
            S = get(cell_of(*mid))
            sc = 4.0 if mat == "asphalt" else 2.0
            q = [(L[i][0], L[i][1], h), (L[i + 1][0], L[i + 1][1], h), (R[i + 1][0], R[i + 1][1], h), (R[i][0], R[i][1], h)]
            S.quad(mat, *q, (0, 0, 1), [(p[0] / sc, p[1] / sc) for p in q], col)
            if r["hw"] in KERBED:
                for side, off, sg in ((L, L, 1), (R, R, -1)):
                    a, b = side[i], side[i + 1]
                    km = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                    if any(tag[0] != ri and d < tag[1] - 0.3 for d, tag in grid.within(km, 12.0)):
                        continue
                    dx, dy = pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]
                    l = math.hypot(dx, dy) or 1
                    nrm = (-dy / l * sg, dx / l * sg, 0)
                    S.quad("pavement", (a[0], a[1], 0), (b[0], b[1], 0), (b[0], b[1], h), (a[0], a[1], h), nrm, [(0, 0), (1, 0), (1, .1), (0, .1)], (200, 200, 195, 255))
    for g in green:
        ring = g["ring"]
        verts, tris = tess(ring, [])
        for i, j, k in tris:
            p = [verts[i], verts[j], verts[k]]
            cen = ((p[0][0] + p[1][0] + p[2][0]) / 3, (p[0][1] + p[1][1] + p[2][1]) / 3)
            if not (xmin < cen[0] < xmax and ymin < cen[1] < ymax) or on_water(cen, lake):
                continue
            ax, ay = p[1][0] - p[0][0], p[1][1] - p[0][1]; bx, by = p[2][0] - p[0][0], p[2][1] - p[0][1]
            if ax * by - ay * bx < 0:
                p = [p[0], p[2], p[1]]
            tone = 0.85 + 0.15 * ((g["id"] * 40503) % 100) / 100.0
            get(cell_of(*cen)).tri("grass", [(q[0], q[1], 0.04) for q in p], [(q[0] / 3, q[1] / 3) for q in p], (int(255 * tone), int(255 * tone), int(255 * tone), 255))
    return buckets


def base_ground(lake, bounds, tess):
    """Ground_Base: pavement plane with the lake cut out + island land; Water; Embankment (stone wall + coping)."""
    xmin, ymin, xmax, ymax = bounds
    outer, isl = lake
    g = Soup()
    rect = [(xmin, ymin), (xmax, ymin), (xmax, ymax), (xmin, ymax)]
    g.polygon("pavement", rect, 0.0, True, 3.0, (205, 205, 208, 255), holes=[outer])
    for r in isl:
        g.polygon("stone", r, 0.0, True, 3.0, (215, 212, 205, 255))
    w = Soup()
    w.polygon("water", outer, WATER_Y, True, 20.0, (255, 255, 255, 255), holes=isl)
    e = Soup()
    for ring, land in [(outer, 1)] + [(r, -1) for r in isl]:
        n = len(ring)
        rn = []
        for i in range(n):
            a, b, c = ring[i - 1], ring[i], ring[(i + 1) % n]
            nx = ny = 0.0
            for p, q in ((a, b), (b, c)):
                l = math.hypot(q[0] - p[0], q[1] - p[1]) or 1
                nx += (q[1] - p[1]) / l; ny += -(q[0] - p[0]) / l
            l = math.hypot(nx, ny) or 1
            rn.append((nx / l, ny / l))
        cum = 0.0
        top = 0.22
        for i in range(n):
            j = (i + 1) % n
            a, b = ring[i], ring[j]
            L = math.hypot(b[0] - a[0], b[1] - a[1])
            if L < 0.01:
                continue
            la = (a[0] + rn[i][0] * 0.45 * land, a[1] + rn[i][1] * 0.45 * land)
            lb = (b[0] + rn[j][0] * 0.45 * land, b[1] + rn[j][1] * 0.45 * land)
            hint = (-rn[i][0] * land, -rn[i][1] * land, 0)
            u0, u1 = cum / 2.0, (cum + L) / 2.0
            e.quad("stone", (a[0], a[1], -1.0), (b[0], b[1], -1.0), (b[0], b[1], top), (a[0], a[1], top), hint, [(u0, -0.5), (u1, -0.5), (u1, 0.11), (u0, 0.11)], (200, 200, 195, 255))
            e.quad("stone", (a[0], a[1], top), (b[0], b[1], top), (lb[0], lb[1], top), (la[0], la[1], top), (0, 0, 1), [(u0, 0), (u1, 0), (u1, .2), (u0, .2)], (235, 232, 225, 255))
            e.quad("stone", (la[0], la[1], 0), (lb[0], lb[1], 0), (lb[0], lb[1], top), (la[0], la[1], top), (rn[i][0] * land, rn[i][1] * land, 0), [(u0, 0), (u1, 0), (u1, .11), (u0, .11)], (200, 200, 195, 255))
            cum += L
    return {"Ground_Base": g, "Water": w, "Embankment": e}
