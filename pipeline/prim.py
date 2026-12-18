"""Tiny mesh primitives on top of citygen.Soup for near-detail geometry and rooftop props (pure Python, Blender coords: x east, y north, z up).

Two frames: `Fr` = wall frame (u along the wall, w outward, v up) for things bolted to facades; free oriented boxes/cylinders for props.
Thin iron/cloth parts are single quads in double-sided materials (`iron`, `cloth`): cheap and good enough at the distance they are seen.
"""
import math


def col4(c):
    return (int(c[0]), int(c[1]), int(c[2]), int(c[3]) if len(c) > 3 else 255)


def shade(c, k):
    return (max(0, min(255, int(c[0] * k))), max(0, min(255, int(c[1] * k))), max(0, min(255, int(c[2] * k))))


class Fr:
    """Wall frame: origin a, tangent t (a->b), outward normal n (right of a->b for CCW rings, as in bldg.lot_walls)."""
    def __init__(self, a, b):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        self.a, self.L = a, L
        self.t = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        self.n = (self.t[1], -self.t[0])

    def P(self, u, w, v):
        return (self.a[0] + self.t[0] * u + self.n[0] * w, self.a[1] + self.t[1] * u + self.n[1] * w, v)

    def dir(self, du, dw):
        return (self.t[0] * du + self.n[0] * dw, self.t[1] * du + self.n[1] * dw, 0.0)


def wquad(S, f, mat, u0, v0, u1, v1, w, col, hint_w=1.0):
    """Vertical quad on plane w (parallel to the wall), facing outward (hint_w>0) or inward."""
    S.quad(mat, f.P(u0, w, v0), f.P(u1, w, v0), f.P(u1, w, v1), f.P(u0, w, v1), f.dir(0, hint_w), None, col4(col))


def squad(S, f, mat, w0, w1, v0, v1, u, col, hint_u=1.0):
    """Vertical quad on a side plane u (perpendicular to the wall)."""
    S.quad(mat, f.P(u, w0, v0), f.P(u, w1, v0), f.P(u, w1, v1), f.P(u, w0, v1), f.dir(hint_u, 0), None, col4(col))


def hquad(S, f, mat, u0, u1, w0, w1, v, col, up=True):
    """Horizontal quad at height v."""
    S.quad(mat, f.P(u0, w0, v), f.P(u1, w0, v), f.P(u1, w1, v), f.P(u0, w1, v), (0, 0, 1 if up else -1), None, col4(col))


def wbox(S, f, mat, u0, u1, w0, w1, v0, v1, col, bottom=True, top=True, back=False, cside=None):
    """Box in the wall frame. The face towards the wall (w0) is skipped unless back=True. cside = colour of the side faces (default col)."""
    c = col4(col); cs = col4(cside) if cside else c
    wquad(S, f, mat, u0, v0, u1, v1, w1, c)
    if top:
        hquad(S, f, mat, u0, u1, w0, w1, v1, c, True)
    if bottom:
        hquad(S, f, mat, u0, u1, w0, w1, v0, shade(c, 0.55), False)
    squad(S, f, mat, w0, w1, v0, v1, u0, cs, -1.0)
    squad(S, f, mat, w0, w1, v0, v1, u1, cs, 1.0)
    if back:
        wquad(S, f, mat, u0, v0, u1, v1, w0, cs, -1.0)


def obox(S, mat, cx, cy, z0, ux, uy, sx, sy, sz, col, bottom=False, cside=None):
    """Free oriented box: centre (cx,cy) on the ground z0, local x axis (ux,uy), size sx*sy*sz."""
    vx, vy = -uy, ux
    c = col4(col); cs = col4(cside) if cside else c

    def P(a, b, z):
        return (cx + ux * a + vx * b, cy + uy * a + vy * b, z)
    hx, hy, z1 = sx / 2, sy / 2, z0 + sz
    S.quad(mat, P(hx, -hy, z0), P(hx, hy, z0), P(hx, hy, z1), P(hx, -hy, z1), (ux, uy, 0), None, cs)
    S.quad(mat, P(-hx, hy, z0), P(-hx, -hy, z0), P(-hx, -hy, z1), P(-hx, hy, z1), (-ux, -uy, 0), None, cs)
    S.quad(mat, P(hx, hy, z0), P(-hx, hy, z0), P(-hx, hy, z1), P(hx, hy, z1), (vx, vy, 0), None, c)
    S.quad(mat, P(-hx, -hy, z0), P(hx, -hy, z0), P(hx, -hy, z1), P(-hx, -hy, z1), (-vx, -vy, 0), None, c)
    S.quad(mat, P(-hx, -hy, z1), P(hx, -hy, z1), P(hx, hy, z1), P(-hx, hy, z1), (0, 0, 1), None, shade(c, 1.08))
    if bottom:
        S.quad(mat, P(-hx, -hy, z0), P(-hx, hy, z0), P(hx, hy, z0), P(hx, -hy, z0), (0, 0, -1), None, shade(c, 0.5))


def cyl(S, mat, cx, cy, z0, r, h, n, col, r_top=None, cap=True, bottom=False):
    """Vertical (optionally tapered) cylinder; top cap fan."""
    rt = r if r_top is None else r_top
    c = col4(col)
    ang = [2 * math.pi * k / n for k in range(n)]
    for k in range(n):
        j = (k + 1) % n
        am = (ang[k] + ang[j]) / 2
        S.quad(mat, (cx + r * math.cos(ang[k]), cy + r * math.sin(ang[k]), z0), (cx + r * math.cos(ang[j]), cy + r * math.sin(ang[j]), z0),
               (cx + rt * math.cos(ang[j]), cy + rt * math.sin(ang[j]), z0 + h), (cx + rt * math.cos(ang[k]), cy + rt * math.sin(ang[k]), z0 + h),
               (math.cos(am), math.sin(am), 0), None, shade(c, 0.9 + 0.2 * math.cos(am - 0.8)))
    top = [(cx + rt * math.cos(a), cy + rt * math.sin(a), z0 + h) for a in ang]
    if cap and rt > 0.001:
        for k in range(1, n - 1):
            S.tri_hint(mat, [top[0], top[k], top[k + 1]], [(0, 0)] * 3, [shade(c, 1.1) + (255,)] * 3, (0, 0, 1))
    if bottom:
        bot = [(cx + r * math.cos(a), cy + r * math.sin(a), z0) for a in ang]
        for k in range(1, n - 1):
            S.tri_hint(mat, [bot[0], bot[k], bot[k + 1]], [(0, 0)] * 3, [shade(c, 0.5) + (255,)] * 3, (0, 0, -1))


def dome(S, mat, cx, cy, z0, r, hgt, n, col, rings=2):
    """Low dome (spherical-cap-like) made of `rings` bands + fan."""
    c = col4(col)
    prof = [(r * math.cos(math.pi / 2 * i / rings), z0 + hgt * math.sin(math.pi / 2 * i / rings)) for i in range(rings + 1)]
    ang = [2 * math.pi * k / n for k in range(n)]
    for i in range(rings):
        (r0, za), (r1, zb) = prof[i], prof[i + 1]
        for k in range(n):
            j = (k + 1) % n
            am = (ang[k] + ang[j]) / 2
            a0 = (cx + r0 * math.cos(ang[k]), cy + r0 * math.sin(ang[k]), za); b0 = (cx + r0 * math.cos(ang[j]), cy + r0 * math.sin(ang[j]), za)
            b1 = (cx + r1 * math.cos(ang[j]), cy + r1 * math.sin(ang[j]), zb); a1 = (cx + r1 * math.cos(ang[k]), cy + r1 * math.sin(ang[k]), zb)
            if r1 < 0.001:
                S.tri_hint(mat, [a0, b0, a1], [(0, 0)] * 3, [shade(c, 1.1) + (255,)] * 3, (math.cos(am), math.sin(am), 0.6))
            else:
                S.quad(mat, a0, b0, b1, a1, (math.cos(am), math.sin(am), 0.5), None, shade(c, 1.0 + 0.1 * i))


def hcyl(S, mat, cx, cy, zc, ux, uy, r, length, n, col, caps=True):
    """Horizontal cylinder along (ux,uy), axis height zc."""
    vx, vy = -uy, ux
    c = col4(col)
    ang = [2 * math.pi * k / n for k in range(n)]

    def P(s, a):
        return (cx + ux * s + vx * r * math.cos(a), cy + uy * s + vy * r * math.cos(a), zc + r * math.sin(a))
    h = length / 2
    for k in range(n):
        j = (k + 1) % n
        am = (ang[k] + ang[j]) / 2
        S.quad(mat, P(-h, ang[k]), P(h, ang[k]), P(h, ang[j]), P(-h, ang[j]), (vx * math.cos(am), vy * math.cos(am), math.sin(am)), None, shade(c, 0.85 + 0.25 * max(0, math.sin(am))))
    if caps:
        for s, sg in ((h, 1), (-h, -1)):
            pts = [P(s, a) for a in ang]
            for k in range(1, n - 1):
                S.tri_hint(mat, [pts[0], pts[k], pts[k + 1]], [(0, 0)] * 3, [shade(c, 0.8) + (255,)] * 3, (ux * sg, uy * sg, 0))


def strip(S, mat, p0, p1, width, col, up=(0, 0, 1)):
    """Double-sided flat ribbon from p0 to p1 (single quad, material must be double sided); width perpendicular to the ribbon within the plane spanned with `up`."""
    d = (p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2])
    l = math.sqrt(d[0] ** 2 + d[1] ** 2 + d[2] ** 2) or 1.0
    d = (d[0] / l, d[1] / l, d[2] / l)
    side = (d[1] * up[2] - d[2] * up[1], d[2] * up[0] - d[0] * up[2], d[0] * up[1] - d[1] * up[0])
    sl = math.sqrt(side[0] ** 2 + side[1] ** 2 + side[2] ** 2) or 1.0
    s = (side[0] / sl * width / 2, side[1] / sl * width / 2, side[2] / sl * width / 2)
    a, b = (p0[0] - s[0], p0[1] - s[1], p0[2] - s[2]), (p1[0] - s[0], p1[1] - s[1], p1[2] - s[2])
    c, e = (p1[0] + s[0], p1[1] + s[1], p1[2] + s[2]), (p0[0] + s[0], p0[1] + s[1], p0[2] + s[2])
    S.quad(mat, a, b, c, e, up, None, col4(col))
