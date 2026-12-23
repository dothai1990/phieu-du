"""Mesh helpers for real-looking small objects (rooftop props + facade parts) on top of citygen.Soup.

Everything is written in a local frame `Xf` (x, y, z; z up) and mapped to Blender world coords, so one model function serves a rooftop prop
(identity frame, instanced by the web) and a part bolted to a wall (frame from prim.Fr: x along the wall, y outward, z up).
Shapes: bevelled boxes (chamfered edges catch the light), lathes (tanks, pots, dish), swept tubes (pipes, rails, rods), fans/discs.
Pure Python, no randomness (callers pass their own seeded values).
"""
import math
from prim import col4, shade


class Xf:
    """Affine frame: world = o + ex*x + ey*y + ez*z."""
    def __init__(self, o=(0.0, 0.0, 0.0), ex=(1.0, 0.0, 0.0), ey=(0.0, 1.0, 0.0), ez=(0.0, 0.0, 1.0)):
        self.o, self.ex, self.ey, self.ez = o, ex, ey, ez

    def D(self, x, y, z):
        e, f, g = self.ex, self.ey, self.ez
        return (e[0] * x + f[0] * y + g[0] * z, e[1] * x + f[1] * y + g[1] * z, e[2] * x + f[2] * y + g[2] * z)

    def P(self, x, y, z):
        d = self.D(x, y, z)
        return (self.o[0] + d[0], self.o[1] + d[1], self.o[2] + d[2])

    def sub(self, x, y, z, ex=(1, 0, 0), ey=(0, 1, 0), ez=(0, 0, 1)):
        """Child frame: origin at local (x, y, z), axes given in this frame's coords."""
        return Xf(self.P(x, y, z), self.D(*ex), self.D(*ey), self.D(*ez))

    def rotz(self, x, y, z, a):
        c, s = math.cos(a), math.sin(a)
        return self.sub(x, y, z, (c, s, 0), (-s, c, 0), (0, 0, 1))

    @staticmethod
    def wall(f, u, w, v):
        """Frame on a facade (prim.Fr): x along the wall, y out of the wall, z up."""
        return Xf(f.P(u, w, v), (f.t[0], f.t[1], 0.0), (f.n[0], f.n[1], 0.0), (0.0, 0.0, 1.0))


def _n(v):
    l = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]) or 1.0
    return (v[0] / l, v[1] / l, v[2] / l)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def quad(S, X, mat, a, b, c, d, nrm, col):
    S.quad(mat, X.P(*a), X.P(*b), X.P(*c), X.P(*d), X.D(*nrm), None, col if isinstance(col, list) else col4(col))


def tri(S, X, mat, a, b, c, nrm, col):
    S.tri_hint(mat, [X.P(*a), X.P(*b), X.P(*c)], [(0, 0)] * 3, [col4(col)] * 3, X.D(*nrm))


def bbox(S, X, mat, x0, x1, y0, y1, z0, z1, col, bev=0.0, skip=(), cside=None, ctop=None):
    """Box with chamfered edges (bev metres; 0 = plain box). skip: faces to leave out, of '-x' '+x' '-y' '+y' '-z' '+z'.
    Colours: top `ctop` (default col*1.05), x-sides `cside` (default col), others col, bottom col*0.6. 12 tris plain, 44 bevelled."""
    lo, hi = (x0, y0, z0), (x1, y1, z1)
    b = min(bev, (x1 - x0) * 0.45, (y1 - y0) * 0.45, (z1 - z0) * 0.45) if bev > 0 else 0.0
    fc = {(0, -1): cside or col, (0, 1): cside or col, (1, -1): col, (1, 1): col, (2, -1): shade(col, 0.6), (2, 1): ctop or shade(col, 1.05)}

    def ext(a, s):
        return hi[a] if s > 0 else lo[a]
    for a in range(3):
        for s in (-1, 1):
            if ("+" if s > 0 else "-") + "xyz"[a] in skip:
                continue
            p, q = (a + 1) % 3, (a + 2) % 3
            pts = []
            for sp, sq in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                v = [0.0, 0.0, 0.0]
                v[a] = ext(a, s); v[p] = ext(p, sp) - sp * b; v[q] = ext(q, sq) - sq * b
                pts.append(tuple(v))
            nm = [0, 0, 0]; nm[a] = s
            quad(S, X, mat, *pts, tuple(nm), fc[(a, s)])
    if b <= 0:
        return
    ce = shade(col, 1.1)
    for a in range(3):
        bb = (a + 1) % 3; c = (a + 2) % 3
        for sa in (-1, 1):
            for sb in (-1, 1):
                pts = []
                for sc, on_a in ((-1, True), (1, True), (1, False), (-1, False)):
                    v = [0.0, 0.0, 0.0]
                    v[c] = ext(c, sc) - sc * b
                    v[a] = ext(a, sa) if on_a else ext(a, sa) - sa * b
                    v[bb] = ext(bb, sb) - sb * b if on_a else ext(bb, sb)
                    pts.append(tuple(v))
                nm = [0, 0, 0]; nm[a] = sa; nm[bb] = sb
                quad(S, X, mat, *pts, tuple(nm), ce)
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                if sz < 0 and "-z" in skip:
                    continue
                s = (sx, sy, sz)
                pts = []
                for a in range(3):
                    v = [ext(k, s[k]) - s[k] * b for k in range(3)]
                    v[a] = ext(a, s[a])
                    pts.append(tuple(v))
                tri(S, X, mat, *pts, s, ce)


def lathe(S, X, mat, prof, n, col, a0=0.0, cap_top=False, cap_bot=False, arc=None):
    """Surface of revolution about local z. prof = [(r, z), ...] bottom -> top (outward normals); col = one colour or one per profile point.
    arc = (a_start, a_end) for an open sector (no caps)."""
    cols = col if isinstance(col, list) else [col] * len(prof)
    sweep = arc[1] - arc[0] if arc else 2 * math.pi
    st = arc[0] if arc else a0
    m = n if not arc else n
    ang = [st + sweep * k / n for k in range(n + 1)]
    for i in range(len(prof) - 1):
        (r0, z0), (r1, z1) = prof[i], prof[i + 1]
        dr, dz = r1 - r0, z1 - z0
        c0, c1 = col4(cols[i]), col4(cols[i + 1])
        for k in range(m):
            a, bq = ang[k], ang[k + 1]
            am = (a + bq) / 2
            nm = (math.cos(am) * dz, math.sin(am) * dz, -dr)
            p00 = (r0 * math.cos(a), r0 * math.sin(a), z0); p01 = (r0 * math.cos(bq), r0 * math.sin(bq), z0)
            p11 = (r1 * math.cos(bq), r1 * math.sin(bq), z1); p10 = (r1 * math.cos(a), r1 * math.sin(a), z1)
            if r0 < 1e-5:
                S.tri_hint(mat, [X.P(*p00), X.P(*p11), X.P(*p10)], [(0, 0)] * 3, [c0, c1, c1], X.D(*nm))
            elif r1 < 1e-5:
                S.tri_hint(mat, [X.P(*p00), X.P(*p01), X.P(*p10)], [(0, 0)] * 3, [c0, c0, c1], X.D(*nm))
            else:
                S.quad(mat, X.P(*p00), X.P(*p01), X.P(*p11), X.P(*p10), X.D(*nm), None, [c0, c0, c1, c1])
    if cap_top and prof[-1][0] > 1e-5:
        disc(S, X, mat, 0, 0, prof[-1][1], prof[-1][0], n, shade(cols[-1], 1.03), up=True, a0=a0)
    if cap_bot and prof[0][0] > 1e-5:
        disc(S, X, mat, 0, 0, prof[0][1], prof[0][0], n, shade(cols[0], 0.6), up=False, a0=a0)


def disc(S, X, mat, cx, cy, z, r, n, col, up=True, a0=0.0):
    pts = [(cx + r * math.cos(a0 + 2 * math.pi * k / n), cy + r * math.sin(a0 + 2 * math.pi * k / n), z) for k in range(n)]
    for k in range(1, n - 1):
        tri(S, X, mat, pts[0], pts[k], pts[k + 1], (0, 0, 1 if up else -1), col)


def ring(S, X, mat, r, z, w, n, col, up=(0, 0, 1)):
    """Flat annulus (thin grille ring) in the plane z, radius r, width w (double-sided material expected)."""
    for k in range(n):
        a, b = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        r0, r1 = r - w / 2, r + w / 2
        quad(S, X, mat, (r0 * math.cos(a), r0 * math.sin(a), z), (r0 * math.cos(b), r0 * math.sin(b), z),
             (r1 * math.cos(b), r1 * math.sin(b), z), (r1 * math.cos(a), r1 * math.sin(a), z), up, col)


def fillet(pts, rad, k=3):
    """Polyline with rounded corners (k extra points per corner): pipe elbows."""
    if len(pts) < 3 or rad <= 0:
        return list(pts)
    out = [pts[0]]
    for i in range(1, len(pts) - 1):
        p0, p1, p2 = pts[i - 1], pts[i], pts[i + 1]
        d0 = _n(tuple(p1[j] - p0[j] for j in range(3))); d1 = _n(tuple(p2[j] - p1[j] for j in range(3)))
        l0 = math.dist(p0, p1); l1 = math.dist(p1, p2)
        r = min(rad, l0 * 0.45, l1 * 0.45)
        a = tuple(p1[j] - d0[j] * r for j in range(3)); b = tuple(p1[j] + d1[j] * r for j in range(3))
        for s in range(k + 1):
            t = s / k                                          # quadratic Bezier a -> p1 -> b
            out.append(tuple((1 - t) ** 2 * a[j] + 2 * (1 - t) * t * p1[j] + t * t * b[j] for j in range(3)))
    out.append(pts[-1])
    return out


def tube(S, X, mat, pts, r, n, col, cap0=False, cap1=False, up=(0, 0, 1)):
    """Round tube swept along a polyline (parallel-transport frames; no twist). n sides; caps = flat fans."""
    if len(pts) < 2:
        return
    tang = []
    for i in range(len(pts)):
        a = pts[max(0, i - 1)]; b = pts[min(len(pts) - 1, i + 1)]
        tang.append(_n(tuple(b[j] - a[j] for j in range(3))))
    ref = up if abs(sum(tang[0][j] * up[j] for j in range(3))) < 0.9 else (1, 0, 0)
    nn = _n(_cross(_cross(tang[0], ref), tang[0]))
    frames = []
    for i, t in enumerate(tang):
        if i:
            nn = _n(_cross(_cross(t, nn), t))                  # project the previous normal onto the new ring plane
        bn = _cross(t, nn)
        frames.append((nn, bn))
    rings = []
    for i, p in enumerate(pts):
        nn, bn = frames[i]
        rings.append([tuple(p[j] + r * (math.cos(2 * math.pi * k / n) * nn[j] + math.sin(2 * math.pi * k / n) * bn[j]) for j in range(3)) for k in range(n)])
    c = col4(col)
    for i in range(len(pts) - 1):
        nn, bn = frames[i]
        for k in range(n):
            j = (k + 1) % n
            am = 2 * math.pi * (k + 0.5) / n
            nm = tuple(math.cos(am) * nn[q] + math.sin(am) * bn[q] for q in range(3))
            quad(S, X, mat, rings[i][k], rings[i][j], rings[i + 1][j], rings[i + 1][k], nm, c)
    for cap, i, sg in ((cap0, 0, -1), (cap1, -1, 1)):
        if cap and n > 2:
            t = tang[i]
            for k in range(1, n - 1):
                tri(S, X, mat, rings[i][0], rings[i][k], rings[i][k + 1], tuple(sg * t[q] for q in range(3)), shade(col, 0.85))


def rod(S, X, mat, p0, p1, r, n, col, caps=False):
    tube(S, X, mat, [p0, p1], r, n, col, caps, caps)
