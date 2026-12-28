"""Pure-Python 2D polygon helpers for the landmark generators (no bpy: testable with plain python).

Used by procedural.py (roofs, insets) and iconic.py. Rings are lists of (x, y), counter-clockwise, not closed.
safe_inset() is the fix for the 'huge inverted roof' bug: a miter offset of a concave / curved footprint by a large
distance flips and grows outward, so every inward offset is validated (orientation, area, containment, no
self-intersection, clearance) and shrunk until valid.
"""
import math


def area(pts):
    return sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts))) / 2


def ccw(pts):
    return list(pts) if area(pts) >= 0 else list(pts)[::-1]


def offset(pts, d):
    """Miter offset of a CCW ring (d > 0 outward), miter clamped to 2.5 d (same as iconic.offset)."""
    n, out = len(pts), []
    for i in range(n):
        p0, p1, p2 = pts[i - 1], pts[i], pts[(i + 1) % n]
        e1 = (p1[0] - p0[0], p1[1] - p0[1])
        e2 = (p2[0] - p1[0], p2[1] - p1[1])
        l1, l2 = math.hypot(*e1) or 1, math.hypot(*e2) or 1
        n1, n2 = (e1[1] / l1, -e1[0] / l1), (e2[1] / l2, -e2[0] / l2)
        mx, my = n1[0] + n2[0], n1[1] + n2[1]
        lm = math.hypot(mx, my) or 1
        mx, my = mx / lm, my / lm
        k = max(0.4, mx * n1[0] + my * n1[1])
        out.append((p1[0] + mx * d / k, p1[1] + my * d / k))
    return out


def inside(p, pts):
    x, y, c = p[0], p[1], False
    for i in range(len(pts)):
        a, b = pts[i], pts[(i + 1) % len(pts)]
        if (a[1] > y) != (b[1] > y) and x < a[0] + (y - a[1]) * (b[0] - a[0]) / (b[1] - a[1]):
            c = not c
    return c


def seg_dist(p, a, b):
    vx, vy = b[0] - a[0], b[1] - a[1]
    L2 = vx * vx + vy * vy or 1e-12
    t = max(0.0, min(1.0, ((p[0] - a[0]) * vx + (p[1] - a[1]) * vy) / L2))
    return math.hypot(p[0] - a[0] - t * vx, p[1] - a[1] - t * vy)


def ring_dist(p, pts):
    return min(seg_dist(p, pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts)))


def _cross(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def self_intersects(pts):
    n = len(pts)
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        for j in range(i + 2, n):
            if i == 0 and j == n - 1:
                continue
            c, d = pts[j], pts[(j + 1) % n]
            if (_cross(a, b, c) > 0) != (_cross(a, b, d) > 0) and (_cross(c, d, a) > 0) != (_cross(c, d, b) > 0):
                return True
    return False


def valid_inset(r, pts, d):
    if len(r) < 3 or area(r) <= 0.05 or area(r) >= area(pts):
        return False
    if any(not inside(p, pts) or ring_dist(p, pts) < 0.55 * d for p in r):
        return False
    return not self_intersects(r)


def safe_inset(pts, d, tries=10):
    """Largest valid inward offset <= d. Returns (ring, d_used); (None, 0.0) if even a small inset fails."""
    while tries > 0 and d > 0.15:
        r = offset(pts, -d)
        if valid_inset(r, pts, d):
            return r, d
        d *= 0.72
        tries -= 1
    return None, 0.0


def min_width(pts):
    """Smallest extent of the ring measured perpendicular to any of its edges (>= 0.5 m edges)."""
    best = None
    for i in range(len(pts)):
        a, b = pts[i], pts[(i + 1) % len(pts)]
        L = math.dist(a, b)
        if L < 0.5:
            continue
        nx, ny = (b[1] - a[1]) / L, -(b[0] - a[0]) / L
        ds = [(p[0] - a[0]) * nx + (p[1] - a[1]) * ny for p in pts]
        w = max(ds) - min(ds)
        best = w if best is None else min(best, w)
    return best or 1.0


def inradius(pts):
    """Rough inscribed radius: max over a coarse grid of interior points of the distance to the outline."""
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    best, n = 0.0, 12
    for i in range(1, n):
        for j in range(1, n):
            p = (min(xs) + (max(xs) - min(xs)) * i / n, min(ys) + (max(ys) - min(ys)) * j / n)
            if inside(p, pts):
                best = max(best, ring_dist(p, pts))
    return best or 1.0


def obb(pts):
    """Oriented box on the longest-edge axis: (centre, t, n, L along t, W along n)."""
    a, b = max(((pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))), key=lambda e: math.dist(*e))
    L0 = math.dist(a, b) or 1.0
    t = ((b[0] - a[0]) / L0, (b[1] - a[1]) / L0)
    n = (-t[1], t[0])
    us = [p[0] * t[0] + p[1] * t[1] for p in pts]
    vs = [p[0] * n[0] + p[1] * n[1] for p in pts]
    uc, vc = (min(us) + max(us)) / 2, (min(vs) + max(vs)) / 2
    c = (t[0] * uc + n[0] * vc, t[1] * uc + n[1] * vc)
    L, W = max(us) - min(us), max(vs) - min(vs)
    if W > L:
        t, n, L, W = n, (-t[0], -t[1]), W, L
    return c, t, n, L, W


def rectangularity(pts):
    c, t, n, L, W = obb(pts)
    return abs(area(pts)) / max(L * W, 1e-6)
