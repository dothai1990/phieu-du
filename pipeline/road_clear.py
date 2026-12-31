"""Keep the carriageway out of buildings and landmark models (1231 'công trình đứng trên mặt đường'). Pure Python + numpy, no Blender.

usage: python pipeline/road_clear.py [--region ha-noi]        -> data/raw/landmarks/<region>/road_clear.json + before/after counts
In:  every raw OSM snapshot / tile file of the region (never the built prep.pkl, so a rerun gives the same answer), building rings (minus the ids / circles the
     landmarks replace), data/raw/landmarks/<region>/solid_cells.json (low geometry of the landmark models: pipeline/landmarks/solid_cells.mjs).
Out: per kerbed way whose asphalt or kerb line runs into something solid: replacement pieces {pts, w, hw}. The way is shifted sideways into the free gap, narrowed to
     the gap when both sides pinch, and a service way whose centreline is walled in becomes a footway there (no kerbs, no asphalt).
osmdata.load_roads() applies the file, so ground, kerbs, poles, trees, bikes, checks and flybot all see the same roads. Region-wide and view independent = no tile seams.
Rerun after a change of OSM data, the landmark models or inventory.py, before the tiles are rebuilt.
"""
import argparse
import glob
import gzip
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import groundgen as G  # noqa: E402
import osmdata as O  # noqa: E402
import region as REG  # noqa: E402

RES = 0.5                       # m: occupancy cell
MARGIN = G.KERB_W + 0.07        # m kept between the asphalt edge and a wall (the kerb stone fits)
TRIG = 0.1                      # a way is touched only when something solid is this close outside its asphalt edge
STEP = 1.0                      # m between samples along a way
MAX_SHIFT = 5.0
MIN_W = 2.0
WIDTHS = (2.0, 2.5, 3.0, 3.5, 4.0, 5.0, 6.0, 6.5, 7.0, 9.0, 11.0, 14.0)


def raw_dir(region):
    return os.path.join(ROOT, "data", "raw", "landmarks", region)


def raw_elements(rc, layer):
    """{id: element} of one OSM layer over every snapshot and tile file of the region (first seen wins)."""
    seen = {}
    with open(os.path.join(rc.base_osm_dir(), layer + ".json"), encoding="utf8") as f:
        for e in json.load(f)["elements"]:
            seen.setdefault((e["type"], e["id"]), e)
    for p in sorted(glob.glob(os.path.join(ROOT, "data", "raw", "osm", rc.id, "tiles", "*.json.gz"))):
        with gzip.open(p, "rt", encoding="utf8") as f:
            for e in json.load(f)["layers"].get(layer, {}).get("elements", []):
                seen.setdefault((e["type"], e["id"]), e)
    return seen


def building_rings(rc):
    """[(id, ring)] of the buildings the tiles draw: landmark-replaced ids and cut circles out, roofs / elevated things out (a road may pass under)."""
    inv = json.load(open(os.path.join(raw_dir(rc.id), "inventory.json"), encoding="utf8"))["items"]
    dropped = set()
    for it in inv:
        for o in it.get("osm", []):
            if o[1:].isdigit():
                dropped.update([int(o[1:])] if o[0] == "w" else [int(o[1:]) * 10 + j for j in range(10)])
    cuts = [(float(x), float(y), float(r)) for _, x, y, r in rc.raw.get("landmarks", {}).get("cut", [])]
    out = []
    for (kind, i), e in sorted(raw_elements(rc, "buildings").items()):
        t = e.get("tags", {})
        if not t.get("building") or t.get("building") in ("roof", "bridge") or t.get("layer", "0") not in ("0", "-0"):
            continue
        rings = [O.way_ring(e)] if kind == "way" else O.rel_rings(e)[0]
        for k, r in enumerate(rings):
            bid = i * 10 + k if kind == "relation" else i
            if not r or len(r) < 3 or abs(O.area(r)) < 4 or bid in dropped:
                continue
            c = O.centroid(r)
            if not any(math.hypot(c[0] - x, c[1] - y) < cr for x, y, cr in cuts):
                out.append((bid, r))
    return out


class Occupancy:
    """RES grid of solid cells: value 0 free, else 1 + index into self.names."""

    def __init__(self, rc):
        cells = json.load(open(os.path.join(raw_dir(rc.id), "solid_cells.json"), encoding="utf8"))
        rings = building_rings(rc)
        xs = [p[0] for _, r in rings for p in r]; ys = [p[1] for _, r in rings for p in r]
        self.x0, self.y0 = min(xs) - 20, min(ys) - 20
        self.a = np.zeros((int((max(ys) + 20 - self.y0) / RES) + 1, int((max(xs) + 20 - self.x0) / RES) + 1), np.int32)
        self.names = []
        for bid, r in rings:
            self.names.append("w%d" % bid)
            self._fill(r, len(self.names))
        self.first_landmark = len(self.names) + 1
        for name, cc in sorted(cells["items"].items()):
            self.names.append(name)
            v = len(self.names)
            c = np.asarray([(i, j) for j, i0, i1 in cc for i in range(i0, i1 + 1)], np.float64) * cells["cell"] + cells["cell"] / 2
            i = ((c[:, 0] - self.x0) / RES).astype(int); j = ((c[:, 1] - self.y0) / RES).astype(int)
            ok = (i >= 0) & (j >= 0) & (i < self.a.shape[1]) & (j < self.a.shape[0])
            self.a[j[ok], i[ok]] = v

    def _fill(self, ring, v):
        ys = [p[1] for p in ring]
        n = len(ring)
        for j in range(int((min(ys) - self.y0) / RES), int((max(ys) - self.y0) / RES) + 1):
            y = self.y0 + (j + 0.5) * RES
            cr = sorted(ring[k][0] + (y - ring[k][1]) * (ring[(k + 1) % n][0] - ring[k][0]) / (ring[(k + 1) % n][1] - ring[k][1])
                        for k in range(n) if (ring[k][1] > y) != (ring[(k + 1) % n][1] > y))
            for a, b in zip(cr[::2], cr[1::2]):
                i0, i1 = int(math.ceil((a - self.x0) / RES - 0.5)), int(math.floor((b - self.x0) / RES - 0.5))
                if i1 >= i0:
                    self.a[j, i0:i1 + 1] = v

    def get(self, x, y):
        """Values at the points (arrays or scalars)."""
        i = np.floor((np.asarray(x) - self.x0) / RES).astype(int); j = np.floor((np.asarray(y) - self.y0) / RES).astype(int)
        ok = (i >= 0) & (j >= 0) & (i < self.a.shape[1]) & (j < self.a.shape[0])
        return np.where(ok, self.a[np.clip(j, 0, self.a.shape[0] - 1), np.clip(i, 0, self.a.shape[1] - 1)], 0)


def overlap(occ, roads, inset=0.1):
    """{solid name: m2 of carriageway (more than `inset` inside the kerb line) it stands on}."""
    seen = {}
    for r in roads:
        if r["hw"] not in G.KERBED or r.get("tags", {}).get("bridge"):
            continue
        hw = G.road_w(r) / 2 - inset
        for a, b in zip(r["pts"], r["pts"][1:]):
            L = math.hypot(b[0] - a[0], b[1] - a[1])
            if L < 1e-6:
                continue
            s = np.arange(0, L + 0.25, 0.25); t = np.arange(-hw, hw + 1e-9, 0.25)
            u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
            S, T = np.meshgrid(s, t)
            x = a[0] + u[0] * S - u[1] * T; y = a[1] + u[1] * S + u[0] * T
            v = occ.get(x, y)
            m = v > 0
            for ix, iy, val in zip(np.floor(x[m] / RES).astype(int), np.floor(y[m] / RES).astype(int), v[m]):
                seen[(ix, iy)] = int(val)
    out = {}
    for val in seen.values():
        out[occ.names[val - 1]] = out.get(occ.names[val - 1], 0.0) + RES * RES
    return out


# ---------------------------------------------------------------- fitting one way
def samples(pts):
    """-> (points every <= STEP m incl. all vertices, unit normals (left), arc length, index of each original vertex)."""
    out, vi = [pts[0]], [0]
    for a, b in zip(pts, pts[1:]):
        k = max(1, int(math.ceil(math.hypot(b[0] - a[0], b[1] - a[1]) / STEP)))
        out += [(a[0] + (b[0] - a[0]) * j / k, a[1] + (b[1] - a[1]) * j / k) for j in range(1, k + 1)]
        vi.append(len(out) - 1)
    L, _ = G.offsets(out, 1.0)
    nr = []
    for p, q in zip(out, L):
        l = math.hypot(q[0] - p[0], q[1] - p[1]) or 1
        nr.append(((q[0] - p[0]) / l, (q[1] - p[1]) / l))
    s = [0.0]
    for a, b in zip(out, out[1:]):
        s.append(s[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    return out, nr, s, vi


def fit(occ, p, n, hw):
    """One cross section -> candidates [(cost, shift d to the left, half width h, lo, hi of the free run)]. The last one, h = 0, means walled in."""
    R = hw + MARGIN + MAX_SHIFT
    t = np.arange(-R, R + 1e-9, 0.25)
    free = occ.get(p[0] + n[0] * t, p[1] + n[1] * t) == 0
    if free[np.abs(t) <= hw + TRIG].all():
        blocked = t[~free]
        lo = blocked[blocked < 0].max() + 0.125 if (blocked < 0).any() else -99.0
        hi = blocked[blocked > 0].min() - 0.125 if (blocked > 0).any() else 99.0
        return [(0.0, 0.0, hw, lo, hi)]
    edges = np.flatnonzero(np.diff(np.concatenate(([0], free.view(np.int8), [0]))))
    out = []
    for i0, i1 in zip(edges[::2], edges[1::2]):
        lo = -99.0 if i0 == 0 else t[i0] - 0.125
        hi = 99.0 if i1 == len(t) else t[i1 - 1] + 0.125
        h = min(hw, (hi - lo) / 2 - MARGIN)
        if h < MIN_W / 2 - 1e-9:
            continue
        d = float(min(max(0.0, lo + h + MARGIN), hi - h - MARGIN))
        if abs(d) <= MAX_SHIFT:
            out.append(((hw - h) * 3 + abs(d), d, float(h), float(lo), float(hi)))
    out.append((hw * 3 + 4.0, 0.0, 0.0, -99.0, 99.0))
    return out


def choose(cands, turn=2.0):
    """Cheapest path through the cross sections of a way: a change of shift between samples costs `turn` per metre, so the way stays on one side of a wall."""
    cost, back = [c[0] for c in cands[0]], []
    for prev, cur in zip(cands, cands[1:]):
        step = [min((cost[j] + turn * abs(c[1] - q[1]), j) for j, q in enumerate(prev)) for c in cur]
        cost = [c[0] + x[0] for c, x in zip(cur, step)]
        back.append([x[1] for x in step])
    k = min(range(len(cost)), key=cost.__getitem__)
    path = [k]
    for b in reversed(back):
        k = b[k]; path.append(k)
    return [c[k] for c, k in zip(cands, reversed(path))]


def smooth(d, h, lim, s, win=4.0):
    """Even out the shift along a way (widest shift within `win` m, then averaged), staying inside each sample's free run: no zig-zag from the raster."""
    near = lambda i: [j for j in range(len(s)) if abs(s[j] - s[i]) <= win]
    raw = list(h)
    for i in range(len(s)):                      # one width over the window (less room needed for the same line, so the shift varies less)
        if raw[i] > 0:
            h[i] = min(raw[j] for j in near(i) if raw[j] > 0)
    env = [max((d[j] for j in near(i)), key=abs) for i in range(len(s))]
    for i in range(len(s)):
        if h[i] <= 0:
            continue
        lo, hi = lim[i]
        v = sum(env[j] for j in near(i)) / len(near(i))
        least = min(MIN_W / 2, h[i]) + MARGIN    # the line may come this close to a wall; the width pays for it, not the straightness
        if lo + least <= hi - least:
            d[i] = min(max(v, lo + least), hi - least)
            h[i] = min(h[i], d[i] - lo - MARGIN, hi - d[i] - MARGIN)


def width_of(h, base):
    return min(base, max([w for w in WIDTHS if w <= 2 * h + 1e-6] or [MIN_W]))


def simplify(pts, keep, tol=0.2):
    """Douglas-Peucker that never drops the indices in `keep`."""
    keep = sorted(set(keep) | {0, len(pts) - 1})
    out = set(keep)
    stack = list(zip(keep, keep[1:]))
    while stack:
        a, b = stack.pop()
        if b - a < 2:
            continue
        d, i = max((O.seg_dist(pts[i], pts[a], pts[b])[0], i) for i in range(a + 1, b))
        if d > tol:
            out.add(i); stack += [(a, i), (i, b)]
    return [pts[i] for i in sorted(out)]


def clear_roads(occ, roads):
    """-> {way id: [pieces]} for the ways that have to change. roads = raw load_roads dicts (whole region)."""
    key = lambda p: (round(p[0], 2), round(p[1], 2))
    work, count = {}, {}
    for r in roads:
        for p in r["pts"]:
            count[key(p)] = count.get(key(p), 0) + 1
    for r in roads:
        if r["hw"] not in G.KERBED or r.get("tags", {}).get("bridge") or len(r["pts"]) < 2:
            continue
        hw = G.road_w(r) / 2
        pts, nr, s, vi = samples(r["pts"])
        rows = choose([fit(occ, p, n, hw) for p, n in zip(pts, nr)])
        d = [x[1] for x in rows]; h = [x[2] for x in rows]; lim = [(x[3], x[4]) for x in rows]
        if all(x == 0.0 for x in d) and all(x >= hw - 1e-6 for x in h):
            continue
        smooth(d, h, lim, s)
        work[r["id"]] = (r, pts, nr, s, vi, d, h)
    # one displacement per shared node = the largest any of its ways asks for
    node = {}
    for r, pts, nr, s, vi, d, h in work.values():
        for i, p in zip(vi, r["pts"]):
            if count[key(p)] > 1:
                v = (nr[i][0] * d[i], nr[i][1] * d[i])
                if math.hypot(*v) > math.hypot(*node.get(key(p), (0.0, 0.0))):
                    node[key(p)] = v
    node = {k: v for k, v in node.items() if math.hypot(*v) > 0.05}
    out = {}
    for r in roads:
        hit = [i for i, p in enumerate(r["pts"]) if key(p) in node]
        if r["id"] not in work:
            if not hit:
                continue
            pts, nr, s, vi = samples(r["pts"])
            d, h = [0.0] * len(pts), [G.road_w(r) / 2] * len(pts)
        else:
            _, pts, nr, s, vi, d, h = work[r["id"]]
        off = [(n[0] * x, n[1] * x) for n, x in zip(nr, d)]
        for i in hit:
            k = vi[i]; v = node[key(r["pts"][i])]
            dv = (v[0] - nr[k][0] * d[k], v[1] - nr[k][1] * d[k])
            reach = max(3.0, math.hypot(*dv) / 0.4)
            for j in range(len(pts)):
                w = 1.0 - abs(s[j] - s[k]) / reach
                if w > 0:
                    off[j] = (off[j][0] + dv[0] * w, off[j][1] + dv[1] * w)
        new = [(p[0] + o[0], p[1] + o[1]) for p, o in zip(pts, off)]
        for i in hit:
            new[vi[i]] = (r["pts"][i][0] + node[key(r["pts"][i])][0], r["pts"][i][1] + node[key(r["pts"][i])][1])
        out[r["id"]] = pieces(r, new, s, vi, h, count, key)
    return out


def pieces(r, new, s, vi, h, count, key):
    """Split a fitted way where the width class changes (runs shorter than 6 m join the narrower side)."""
    base = G.road_w(r)
    cls = []
    for x in h:
        if x >= base / 2 - 1e-6:
            cls.append(base)
        elif x <= 0:
            cls.append(0.0 if r["hw"] == "service" else MIN_W)      # walled in
        else:
            cls.append(width_of(x, base))
    if r["hw"] in G.KERBED:
        cls = [min(cls[j] for j in range(len(s)) if abs(s[j] - s[i]) <= 2.0 and (cls[j] > 0) == (cls[i] > 0)) for i in range(len(s))]
    runs = []
    for i in range(len(new) - 1):
        w = min(cls[i], cls[i + 1])
        if runs and runs[-1][2] == w:
            runs[-1][1] = i + 1
        else:
            runs.append([i, i + 1, w])
    while len(runs) > 1:
        short = [k for k, x in enumerate(runs) if s[x[1]] - s[x[0]] < 6.0]
        if not short:
            break
        k = min(short, key=lambda k: s[runs[k][1]] - s[runs[k][0]])
        nb = [j for j in (k - 1, k + 1) if 0 <= j < len(runs)]
        j = min(nb, key=lambda j: (runs[j][2] == 0, abs(runs[j][2] - runs[k][2])))
        a, b = min(j, k), max(j, k)
        w = 0.0 if 0.0 in (runs[a][2], runs[b][2]) and runs[j][2] == 0.0 else min(x for x in (runs[a][2], runs[b][2]) if x > 0)
        runs[a:b + 1] = [[runs[a][0], runs[b][1], w]]
    shared = [vi[i] for i, p in enumerate(r["pts"]) if count[key(p)] > 1]
    out = []
    for a, b, w in runs:
        pts = simplify(new[a:b + 1], [k - a for k in shared if a <= k <= b])
        out.append({"pts": [[round(x, 3), round(y, 3)] for x, y in pts], "w": None if w in (0.0, base) else w, "hw": "footway" if w == 0.0 else None})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--region", default="ha-noi")
    a = ap.parse_args()
    rc = REG.load(a.region)
    occ = Occupancy(rc)
    roads = O.parse_roads([e for (k, _), e in sorted(raw_elements(rc, "highways").items()) if k == "way"])
    res = clear_roads(occ, roads)
    by_id = {r["id"]: r for r in roads}
    out = {str(i): {"n": len(by_id[i]["pts"]), "p0": [round(v, 2) for v in by_id[i]["pts"][0]], "pieces": p} for i, p in sorted(res.items())}
    path = os.path.join(raw_dir(a.region), "road_clear.json")
    with open(path + ".tmp", "w", encoding="utf8", newline="\n") as f:
        json.dump({"ways": out}, f, separators=(",", ":"))
    os.replace(path + ".tmp", path)
    before = overlap(occ, roads)
    after = overlap(occ, O.apply_road_clear(roads, out))
    lm = lambda o: {k: v for k, v in o.items() if not (k[0] == "w" and k[1:].isdigit())}
    for name, f in (("landmarks", lm), ("buildings", lambda o: {k: v for k, v in o.items() if k not in lm(o)})):
        b, c = f(before), f(after)
        print("%-10s on carriageway: before %d objects %.0f m2 (%d >= 1 m2), after %d objects %.0f m2 (%d >= 1 m2)" %
              (name, len(b), sum(b.values()), sum(v >= 1 for v in b.values()), len(c), sum(c.values()), sum(v >= 1 for v in c.values())))
    print("ways changed %d of %d, pieces %d, turned to footway %d -> %s" % (len(out), sum(r["hw"] in G.KERBED for r in roads), sum(len(v["pieces"]) for v in out.values()),
                                                                         sum(p["hw"] == "footway" for v in out.values() for p in v["pieces"]), path))


if __name__ == "__main__":
    main()
