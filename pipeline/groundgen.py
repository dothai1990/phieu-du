"""Ground layer generators: road ribbons + kerbs, grass, lake water, stone embankment, ground base. Pure Python on top of citygen.Soup."""
import math
import re
import osmdata as O
from citygen import Soup, shade

CELL = 100.0
WATER_Y = -0.6
# highway -> (width m, surface height m, surface material)
ROADS = {"primary": (14, .14, "asphalt"), "primary_link": (7, .13, "asphalt"), "secondary": (11, .13, "asphalt"), "secondary_link": (6, .12, "asphalt"),
         "tertiary": (9, .12, "asphalt"), "tertiary_link": (6, .12, "asphalt"), "unclassified": (6, .11, "asphalt"), "residential": (6.5, .11, "asphalt"),
         "living_street": (5, .10, "asphalt"), "service": (4, .10, "asphalt"), "pedestrian": (5, .09, "pavement"), "footway": (2.2, .07, "pavement"),
         "path": (1.8, .06, "pavement"), "steps": (2, .07, "pavement"), "cycleway": (2, .07, "pavement"), "track": (3, .06, "pavement")}
KERBED = {"primary", "primary_link", "secondary", "secondary_link", "tertiary", "tertiary_link", "unclassified", "residential", "living_street", "service"}

# D32 (2026-12-29): carriageway width of ONE way = single source of truth for the ribbon, kerbs, poles (wires), trees / bikes (roadmask, bikes_place, trees), signage, checks.
# OSM `width` (sane 2.5-30 m) > `lanes` x 3.5 + 1.5 m > class default in ROADS; snapped to a width the asphalt shader's half-width table knows (MARK_HW x 2) so the shader's
# gutter / paint hw equals the mesh half width exactly; clamped to [ROAD_MIN[class], ROADS[class] width]. One-way carriageways of a dual road (2 ways) are NOT doubled: each way gets
# its own lanes-based width (Lê Thái Tổ: 9 m lanes=2 / 5 m lanes=1 instead of 11 m). Adjacent ways with different lanes step the kerb abruptly (no taper).
ROAD_STEPS = (4.0, 5.0, 6.0, 6.5, 7.0, 9.0, 11.0, 14.0)
ROAD_MIN = {"primary": 7.0, "primary_link": 4.0, "secondary": 5.0, "secondary_link": 4.0, "tertiary": 4.0, "tertiary_link": 4.0, "unclassified": 4.0, "residential": 4.0,
            "living_street": 4.0, "service": 4.0}
LANE_W, LANE_PAD = 3.5, 1.5


def _num(v):
    """First number of an OSM value like '7', '7.5', '7,5 m', '7;9' -> float or None."""
    m = re.match(r"\s*(\d+(?:[.,]\d+)?)", str(v))
    return float(m.group(1).replace(",", ".")) if m else None


def road_w(r):
    """Carriageway width (m) of road dict r (needs r["hw"], optional r["tags"]); non-kerbed classes (footway, pedestrian...) keep their ROADS width."""
    hw = r["hw"]
    if hw not in ROADS:
        return 6.0
    base = ROADS[hw][0]
    if hw not in KERBED:
        return float(base)
    if r.get("w"):                                             # road_clear.py: narrowed to the gap between walls
        return float(r["w"])
    t = r.get("tags") or {}
    w = _num(t.get("width")) if t.get("width") else None
    if w is not None and not 2.5 <= w <= 30.0:
        w = None
    if w is None:
        n = _num(t.get("lanes")) if t.get("lanes") else None
        if n is not None and n >= 1:
            w = n * LANE_W + LANE_PAD
    if w is None:
        return float(base)
    w = min(ROAD_STEPS, key=lambda c: (abs(c - w), -c))        # nearest table width, ties -> wider
    return float(min(max(w, ROAD_MIN.get(hw, 4.0)), base))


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
        w = road_w(r) if r["hw"] in ROADS else w
        if r["hw"] in KERBED:
            grid.add_line(r["pts"], (ri, w / 2))
    for ri, r in enumerate(roads):
        if r["hw"] not in ROADS:
            continue
        w, h, mat = ROADS[r["hw"]]
        w = road_w(r)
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


def water_embankment(lake):
    """Water surface (with island holes) + Embankment (stone wall + coping) of one lake -> (Soup, Soup). Region-wide features (features/water.glb)."""
    outer, isl = lake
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
    return w, e


def base_ground(lake, bounds, tess):
    """Ground_Base: pavement plane with the lake cut out + island land; Water; Embankment (stone wall + coping)."""
    xmin, ymin, xmax, ymax = bounds
    outer, isl = lake
    g = Soup()
    rect = [(xmin, ymin), (xmax, ymin), (xmax, ymax), (xmin, ymax)]
    g.polygon("pavement", rect, 0.0, True, 3.0, (205, 205, 208, 255), holes=[outer])
    for r in isl:
        g.polygon("stone", r, 0.0, True, 3.0, (215, 212, 205, 255))
    w, e = water_embankment(lake)
    return {"Ground_Base": g, "Water": w, "Embankment": e}


# ---------------------------------------------------------------- D18 / P3a: ground clipped to one tile rect
# rect = (x0, y0, x1, y1) in Blender metres (x east, y north); the tile owns every pixel of the rect exactly once, so geometry is cut AT the rect
# (roads before resampling, grass/base per triangle) and the neighbour tile starts on the very same cut.
def clip_seg(a, b, rect):
    """Liang-Barsky: -> (t0, t1) of the part of segment a-b inside the closed rect, or None."""
    x0, y0, x1, y1 = rect
    dx, dy = b[0] - a[0], b[1] - a[1]
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, a[0] - x0), (dx, x1 - a[0]), (-dy, a[1] - y0), (dy, y1 - a[1])):
        if p == 0:
            if q < 0:
                return None
            continue
        r = q / p
        if p < 0:
            if r > t1:
                return None
            t0 = max(t0, r)
        else:
            if r < t0:
                return None
            t1 = min(t1, r)
    return (t0, t1) if t1 - t0 > 1e-9 else None


def clip_polyline(pts, rect):
    """Cut a polyline at the rect -> list of pieces (each a list of points, first/last exactly on the rect edge where the line crosses it)."""
    pieces, cur = [], None
    for a, b in zip(pts, pts[1:]):
        r = clip_seg(a, b, rect)
        if r is None:
            if cur:
                pieces.append(cur)
            cur = None
            continue
        t0, t1 = r
        p = a if t0 == 0.0 else (a[0] + (b[0] - a[0]) * t0, a[1] + (b[1] - a[1]) * t0)
        q = b if t1 == 1.0 else (a[0] + (b[0] - a[0]) * t1, a[1] + (b[1] - a[1]) * t1)
        if cur is not None and t0 == 0.0:
            cur.append(q)
        else:
            if cur:
                pieces.append(cur)
            cur = [p, q]
        if t1 < 1.0:
            pieces.append(cur); cur = None
    if cur:
        pieces.append(cur)
    return [c for c in pieces if sum(math.hypot(c[i + 1][0] - c[i][0], c[i + 1][1] - c[i][1]) for i in range(len(c) - 1)) > 0.05]


def clip_poly_rect(poly, rect):
    """Sutherland-Hodgman: polygon (convex input, e.g. a triangle) clipped to the rect -> polygon (may be empty). Keeps orientation."""
    x0, y0, x1, y1 = rect
    out = list(poly)
    for axis, lim, sign in ((0, x0, 1), (0, x1, -1), (1, y0, 1), (1, y1, -1)):
        if not out:
            break
        inp, out = out, []
        for i in range(len(inp)):
            cur, prv = inp[i], inp[i - 1]
            dc, dp = (cur[axis] - lim) * sign, (prv[axis] - lim) * sign
            if dc >= 0:
                if dp < 0:
                    t = dp / (dp - dc)
                    out.append((prv[0] + (cur[0] - prv[0]) * t, prv[1] + (cur[1] - prv[1]) * t))
                out.append(cur)
            elif dp >= 0:
                t = dp / (dp - dc)
                out.append((prv[0] + (cur[0] - prv[0]) * t, prv[1] + (cur[1] - prv[1]) * t))
    return out if len(out) >= 3 else []


def _emit_clipped(S, mat, verts, tris, rect, z, uvs, col, skip=None):
    """Triangulated polygon -> triangles clipped to rect, fan-triangulated, facing up. skip(centroid) -> True drops a piece (e.g. over water)."""
    n = 0
    for i, j, k in tris:
        for poly in [clip_poly_rect([(verts[q][0], verts[q][1]) for q in (i, j, k)], rect)]:
            if not poly:
                continue
            for m in range(1, len(poly) - 1):
                p = [poly[0], poly[m], poly[m + 1]]
                cen = ((p[0][0] + p[1][0] + p[2][0]) / 3, (p[0][1] + p[1][1] + p[2][1]) / 3)
                if skip and skip(cen):
                    continue
                ax, ay = p[1][0] - p[0][0], p[1][1] - p[0][1]; bx, by = p[2][0] - p[0][0], p[2][1] - p[0][1]
                if abs(ax * by - ay * bx) < 1e-9:
                    continue
                if ax * by - ay * bx < 0:
                    p = [p[0], p[2], p[1]]
                S.tri(mat, [(q[0], q[1], z) for q in p], [(q[0] / uvs, q[1] / uvs) for q in p], col)
                n += 1
    return n


# ---------------------------------------------------------------- D31: real street surfaces (tile path only; v1 build_ground_buckets is unchanged)
# The carriageway sits LOW (2.5-4.5 cm over Ground_Base, crowned up to 6 cm), a granite kerb rises to 16 cm and a 1.4 m raised pavement apron
# (15 cm) runs behind it, so the street reads as a sunken road between kerbs instead of one flat sheet.
# Road-local data for web/src/groundmat.js patchAsphaltMaterial (M_asphalt of kerbed roads only):
#   TEXCOORD_0 = ((s - 72*floor(s_i/72)) / 4, t / 4): s = metres along the OSM way (same value in every tile), t = lateral metres (+ = left of
#     the way direction). 72 m is a common multiple of every shader period (dash 9, drain 24, manhole 36, patch 6/12/18): the per-quad offset
#     keeps the UV range small for the 14-bit Draco quantization and is invisible.
#   COLOR_0 as sRGB bytes (build_city stores them linear; the shader converts back): R = 52 + 6*(dj+2), dj = metres to the nearest junction mouth
#     (-2..31); G = 52 + 6*dz, dz = metres to the nearest OSM zebra (footway=crossing way), 0..33; B = 52 + 3*(hwIdx*6 + mode) <= 193
#     (legacy grey roads have R=G=B >= 224). Bytes stay >= 52 so the 10-bit linear quantization still decodes to +-0.6 of a byte.
ROAD_Z = {"primary": .045, "primary_link": .04, "secondary": .04, "secondary_link": .035, "tertiary": .035, "tertiary_link": .032,
          "unclassified": .03, "residential": .03, "living_street": .028, "service": .025}
KERB_TOP, KERB_W, APRON_H, APRON_W = 0.16, 0.18, 0.15, 1.4
MARK_HW = (2.0, 2.5, 3.0, 3.25, 3.5, 4.5, 5.5, 7.0)       # half widths the shader table knows (= ROAD_STEPS / 2)
P72 = 72.0


OLD_QUARTER = ("Phố Hàng ", "Phố Mã Mây", "Phố Tạ Hiện", "Phố Lò Rèn", "Phố Cổ Tân", "Phố Gia Ngư")   # Old Quarter streets: no centre / lane paint


def mark_mode(r):
    """Paint profile from OSM tags: 0 none, 1 dashed centre, 2 dashed centre + edges, 3 solid centre + edges, 4 one-way lane lines, 5 one-way lanes + edges.
    Hà Nội: arterials have lane / edge paint, tertiary streets a dashed centre at most, residential lanes and the Old Quarter alleys none."""
    t = r.get("tags", {}); hw = r["hw"]
    one = t.get("oneway") in ("yes", "1", "-1") or t.get("junction") == "roundabout"
    try:
        lanes = int(str(t.get("lanes", "0")).split(";")[0])
    except ValueError:
        lanes = 0
    if hw in ("primary", "primary_link", "secondary", "secondary_link"):
        return 5 if one else (3 if lanes >= 4 else 2)
    if hw in ("tertiary", "tertiary_link"):
        if road_w(r) < 7.0 or r.get("name", "").startswith(OLD_QUARTER):      # D32: narrow tertiary / Old Quarter street (Hàng Gai, Hàng Đào...): no paint
            return 0
        return (4 if lanes >= 3 else 0) if one else 1
    return 0


def road_code(r, hw):
    i = min(range(len(MARK_HW)), key=lambda k: abs(MARK_HW[k] - hw))
    return 52 + 3 * (i * 6 + mark_mode(r))


def is_crossing(r):
    t = r.get("tags", {})
    return t.get("footway") == "crossing" or t.get("cycleway") == "crossing" or t.get("path") == "crossing" or (r["hw"] in ("footway", "path", "cycleway") and "crossing" in t)


def _seg_x(a, b, c, d):
    """-> t along a-b where segments a-b and c-d cross, or None."""
    rx, ry = b[0] - a[0], b[1] - a[1]; sx, sy = d[0] - c[0], d[1] - c[1]
    den = rx * sy - ry * sx
    if abs(den) < 1e-12:
        return None
    t = ((c[0] - a[0]) * sy - (c[1] - a[1]) * sx) / den
    u = ((c[0] - a[0]) * ry - (c[1] - a[1]) * rx) / den
    return t if 0.0 <= t <= 1.0 and 0.0 <= u <= 1.0 else None


def _cum(pts):
    c = [0.0]
    for a, b in zip(pts, pts[1:]):
        c.append(c[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    return c


def street_events(roads):
    """-> {road index: (junctions [(s, half width of the widest other road)], zebras [s sorted])} for the kerbed roads.
    Junction = shared OSM node with >= 3 branches (two ways meeting end to end are one street); zebra = a footway=crossing way crossing the centreline."""
    node = {}
    asph = [ri for ri, r in enumerate(roads) if r["hw"] in KERBED]
    for ri in asph:
        pts = roads[ri]["pts"]
        for vi, p in enumerate(pts):
            node.setdefault((round(p[0], 2), round(p[1], 2)), []).append((ri, vi == 0 or vi == len(pts) - 1))
    cross = []
    for r in roads:
        if is_crossing(r) and len(r["pts"]) >= 2:
            xs = [p[0] for p in r["pts"]]; ys = [p[1] for p in r["pts"]]
            cross.append((r["pts"], min(xs), min(ys), max(xs), max(ys)))
    ev = {}
    for ri in asph:
        pts = roads[ri]["pts"]; cum = _cum(pts)
        js = []
        for vi, p in enumerate(pts):
            at = node.get((round(p[0], 2), round(p[1], 2)), ())
            if sum(1 if end else 2 for _, end in at) < 3:
                continue
            ohw = max((road_w(roads[rj]) / 2 for rj, _ in at if rj != ri), default=0.0)
            if ohw > 0:
                js.append((cum[vi], ohw))
        zs = []
        rx = [p[0] for p in pts]; ry = [p[1] for p in pts]
        for cp, cx0, cy0, cx1, cy1 in cross:
            if cx1 < min(rx) or cx0 > max(rx) or cy1 < min(ry) or cy0 > max(ry):
                continue
            for i in range(len(pts) - 1):
                for c, d in zip(cp, cp[1:]):
                    t = _seg_x(pts[i], pts[i + 1], c, d)
                    if t is not None:
                        zs.append(round(cum[i] + t * (cum[i + 1] - cum[i]), 4))
        ev[ri] = (js, sorted(set(zs)))
    return ev


def _piece_s(piece, pts, cum):
    """Arc length (m along the full OSM way) of the first point of a clipped piece."""
    p = piece[0]
    i = min(range(len(pts) - 1), key=lambda k: O.seg_dist(p, pts[k], pts[k + 1])[0])
    return cum[i] + math.hypot(p[0] - pts[i][0], p[1] - pts[i][1])


def _with_breaks(piece, s0, marks):
    """Insert a vertex at every s in marks (zebra centres) so the per-vertex distance is exact there."""
    out = [piece[0]]; s = s0
    for a, b in zip(piece, piece[1:]):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        for m in marks:
            if s + 0.05 < m < s + L - 0.05:
                f = (m - s) / L
                out.append((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f))
        out.append(b); s += L
    return out


def _street(get, r, ri, piece, s0, ev, grid, lake):
    """One clipped piece of a kerbed road: crowned carriageway (2 quads per 4 m step) + kerb face/top + raised apron with its outer face."""
    hw = road_w(r) / 2
    js, zs = ev.get(ri, ((), ()))
    pts = resample(_with_breaks(piece, s0, zs), 4.0)
    if len(pts) < 2:
        return
    sv = [s0]
    for a, b in zip(pts, pts[1:]):
        sv.append(sv[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    dj = [min([abs(s - sj) - oh for sj, oh in js] or [99.0]) for s in sv]
    dz = [min([abs(s - sz) for sz in zs] or [99.0]) for s in sv]
    z0 = ROAD_Z[r["hw"]]; crown = min(0.06, 0.008 * hw); code = road_code(r, hw)
    L, R = offsets(pts, hw)
    sides = {1: (L, offsets(pts, hw + KERB_W)[0], offsets(pts, hw + KERB_W + APRON_W)[0]),
             -1: (R, offsets(pts, hw + KERB_W)[1], offsets(pts, hw + KERB_W + APRON_W)[1])}
    col = lambda k: (52 + int(round(min(200.0, max(0.0, (dj[k] + 2) * 6)))), 52 + int(round(min(200.0, max(0.0, dz[k] * 6)))), code, 255)
    zc = lambda k: z0 + crown * min(1.0, max(0.0, (dj[k] - 1.0) / 6.0))     # flat inside junctions (crossing crowns would cut each other)
    kcol, acol = (200, 200, 195, 255), (205, 205, 208, 255)
    kerb_mark = (205, 205, 232, 255)     # apron vertices next to the kerb: extra blue = kerb dirt for groundmat.js ?gtex (it removes the tint)
    for i in range(len(pts) - 1):
        mid = ((pts[i][0] + pts[i + 1][0]) / 2, (pts[i][1] + pts[i + 1][1]) / 2)
        if on_water(mid, lake):
            continue
        S = get(mid)
        base = P72 * math.floor(sv[i] / P72)
        u0, u1 = (sv[i] - base) / 4.0, (sv[i + 1] - base) / 4.0
        c0, c1 = col(i), col(i + 1)
        C0, C1 = (pts[i][0], pts[i][1], zc(i)), (pts[i + 1][0], pts[i + 1][1], zc(i + 1))
        S.quad("asphalt", (L[i][0], L[i][1], z0), (L[i + 1][0], L[i + 1][1], z0), C1, C0, (0, 0, 1),
               [(u0, hw / 4), (u1, hw / 4), (u1, 0.0), (u0, 0.0)], [c0, c1, c1, c0])
        S.quad("asphalt", C0, C1, (R[i + 1][0], R[i + 1][1], z0), (R[i][0], R[i][1], z0), (0, 0, 1),
               [(u0, 0.0), (u1, 0.0), (u1, -hw / 4), (u0, -hw / 4)], [c0, c1, c1, c0])
        dx, dy = pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]
        l = math.hypot(dx, dy) or 1
        for sg, (E, K, A) in sides.items():
            a, b = E[i], E[i + 1]
            km = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            if any(tag[0] != ri and d < tag[1] - 0.3 for d, tag in grid.within(km, 12.0)):
                continue                                    # kerb would stand inside another road (junction mouth)
            out = (-dy / l * sg, dx / l * sg, 0)
            S.quad("pavement", (a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], KERB_TOP), (a[0], a[1], KERB_TOP), (-out[0], -out[1], 0),
                   [(u0, 0), (u1, 0), (u1, .04), (u0, .04)], kcol)
            ka, kb = K[i], K[i + 1]
            S.quad("pavement", (a[0], a[1], KERB_TOP), (b[0], b[1], KERB_TOP), (kb[0], kb[1], KERB_TOP), (ka[0], ka[1], KERB_TOP), (0, 0, 1),
                   [(u0, 0), (u1, 0), (u1, .05), (u0, .05)], kcol)
            aa, ab = A[i], A[i + 1]
            am = ((ka[0] + kb[0] + aa[0] + ab[0]) / 4, (ka[1] + kb[1] + aa[1] + ab[1]) / 4)
            om = ((aa[0] + ab[0]) / 2, (aa[1] + ab[1]) / 2)
            if on_water(am, lake) or on_water(om, lake) or any(tag[0] != ri and d < tag[1] + 0.2 for p_ in (am, om) for d, tag in grid.within(p_, 12.0)):
                continue                                    # apron would cover another road or the lake
            S.quad("pavement", (ka[0], ka[1], APRON_H), (kb[0], kb[1], APRON_H), (ab[0], ab[1], APRON_H), (aa[0], aa[1], APRON_H), (0, 0, 1),
                   [(ka[0] / 3, ka[1] / 3), (kb[0] / 3, kb[1] / 3), (ab[0] / 3, ab[1] / 3), (aa[0] / 3, aa[1] / 3)], [kerb_mark, kerb_mark, acol, acol])
            S.quad("pavement", (aa[0], aa[1], 0.0), (ab[0], ab[1], 0.0), (ab[0], ab[1], APRON_H), (aa[0], aa[1], APRON_H), out,
                   [(u0, 0), (u1, 0), (u1, .04), (u0, .04)], shade(acol, .8))


def build_tile_ground(roads, lake, green, rect, tess, cell0):
    """Roads + kerbs + grass of ONE tile -> {cell: Soup}. roads/green = tile + context margin (full OSM geometry). cell0 = (ix0, iz0) = first cell of the tile;
    every piece lands in one of the tile's 4 cells (clamped). Road polylines are cut at the rect BEFORE the 4 m resampling.
    D31: kerbed roads go through _street (sunken crowned carriageway, kerb, apron, road-local UV/colour for the web asphalt shader)."""
    x0, y0, x1, y1 = rect
    buckets = {}

    def get(mid):
        c = cell_of(*mid)
        c = (min(max(c[0], cell0[0]), cell0[0] + 1), min(max(c[1], cell0[1]), cell0[1] + 1))
        return buckets.setdefault(c, Soup())
    grid = O.SegGrid(25.0)
    for ri, r in enumerate(roads):
        w, h, _ = ROADS.get(r["hw"], (4, .08, "asphalt"))
        w = road_w(r) if r["hw"] in ROADS else w
        if r["hw"] in KERBED:
            grid.add_line(r["pts"], (ri, w / 2))
    ev = street_events(roads)
    for ri, r in enumerate(roads):
        if r["hw"] not in ROADS or is_crossing(r):          # zebra ways are painted on the asphalt, not laid as a paver strip across it
            continue
        w, h, mat = ROADS[r["hw"]]
        w = road_w(r)
        hw = w / 2
        tone = 0.88 + 0.12 * ((r["id"] * 2654435761) % 1000) / 1000.0
        col = (int(255 * tone),) * 3 + (255,)
        cum = _cum(r["pts"]) if r["hw"] in KERBED else None
        for piece in clip_polyline(r["pts"], rect):
            if cum is not None:
                _street(get, r, ri, piece, _piece_s(piece, r["pts"], cum), ev, grid, lake)
                continue
            pts = resample(piece, 4.0)
            if len(pts) < 2:
                continue
            L, R = offsets(pts, hw)
            for i in range(len(pts) - 1):
                mid = ((pts[i][0] + pts[i + 1][0]) / 2, (pts[i][1] + pts[i + 1][1]) / 2)
                if on_water(mid, lake):
                    continue
                if any(d < tag[1] + 0.6 for d, tag in grid.within(mid, 12.0)):
                    continue                                # footway mapped on the carriageway / kerb line: the apron is the pavement there
                sc = 4.0 if mat == "asphalt" else 2.0
                q = [(L[i][0], L[i][1], h), (L[i + 1][0], L[i + 1][1], h), (R[i + 1][0], R[i + 1][1], h), (R[i][0], R[i][1], h)]
                get(mid).quad(mat, *q, (0, 0, 1), [(p[0] / sc, p[1] / sc) for p in q], col)
    for g in green:
        ring = g["ring"]
        xs = [p[0] for p in ring]; ys = [p[1] for p in ring]
        if max(xs) < x0 or min(xs) > x1 or max(ys) < y0 or min(ys) > y1:
            continue
        verts, tris = tess(ring, [])
        tone = 0.85 + 0.15 * ((g["id"] * 40503) % 100) / 100.0
        tmp = Soup()
        _emit_clipped(tmp, "grass", verts, tris, rect, 0.04, 3.0, (int(255 * tone), int(255 * tone), int(255 * tone), 255), skip=lambda c: on_water(c, lake))
        for k in range(0, len(tmp.mat)):                       # re-bucket each clipped triangle by its centroid's cell
            p = tmp.pos[k * 3:k * 3 + 3]
            S = get(((p[0][0] + p[1][0] + p[2][0]) / 3, (p[0][1] + p[1][1] + p[2][1]) / 3))
            S.pos.extend(p); S.uv.extend(tmp.uv[k * 3:k * 3 + 3]); S.col.extend(tmp.col[k * 3:k * 3 + 3]); S.ex.extend(tmp.ex[k * 3:k * 3 + 3]); S.mat.append(tmp.mat[k])
    return buckets


def tile_base(rect, lake, tess):
    """Ground_Base of one tile = tile rect minus the lake (+ stone for islands): the lake ring is triangulated inside a rect that contains both,
    then every triangle is cut at the tile rect, so the tile covers exactly rect - water and the neighbour continues on the same edge."""
    x0, y0, x1, y1 = rect
    g = Soup()
    outer, isl = lake
    col = (205, 205, 208, 255)
    ox = [p[0] for p in outer]; oy = [p[1] for p in outer]
    if not outer or max(ox) < x0 or min(ox) > x1 or max(oy) < y0 or min(oy) > y1:
        _emit_clipped(g, "pavement", [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], [(0, 1, 2), (0, 2, 3)], rect, 0.0, 3.0, col)
        return g
    bx0, by0, bx1, by1 = min(x0, min(ox)) - 10, min(y0, min(oy)) - 10, max(x1, max(ox)) + 10, max(y1, max(oy)) + 10
    verts, tris = tess([(bx0, by0), (bx1, by0), (bx1, by1), (bx0, by1)], [outer])
    _emit_clipped(g, "pavement", verts, tris, rect, 0.0, 3.0, col)
    for r in isl:
        rx = [p[0] for p in r]; ry = [p[1] for p in r]
        if max(rx) < x0 or min(rx) > x1 or max(ry) < y0 or min(ry) > y1:
            continue
        v2, t2 = tess(r, [])
        _emit_clipped(g, "stone", v2, t2, rect, 0.0, 3.0, (215, 212, 205, 255))
    return g
