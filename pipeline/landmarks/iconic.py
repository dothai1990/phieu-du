"""Iconic buildings of region ha-noi (French-era + civic), modelled from OSM footprints + reference photos.

Run inside Blender (imported by build_iconic.py / build_landmarks.py). Footprints: data/raw/landmarks/iconic_osm.json
(iconic_inventory.py). Each building = one Builder (root node name = inventory "node"), placed at world coords.
Facade kit (facade()): plinth, floor cornices, pilasters, framed windows (rect / round arch / pointed / modern
strip), shutters, balustrade, mansard with dormers. Specials per building add porticos, domes, towers.
Heights/colours: docs/research/landmarks.md "Công trình biểu tượng (2026-12-24)"; refs data/raw/landmarks/refs/iconic/.
"""
import json
import math
import os
import sys

from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bl_common as C  # noqa: E402
import geom2d as G  # noqa: E402

FOOT = os.path.join(C.ROOT, 'data', 'raw', 'landmarks', 'iconic_osm.json')


def mats():
    M = {}
    k = dict(size=256, nsize=256)
    M['yellow'] = C.mat('M_IcoYellow', 'Plaster003', tint=(1.02, 0.80, 0.42), rough=0.92, tile=3.0, **k)
    M['cream'] = C.mat('M_IcoCream', 'Plaster003', tint=(0.98, 0.90, 0.72), rough=0.92, tile=3.0, **k)
    M['white'] = C.mat('M_IcoWhite', 'Plaster003', tint=(0.96, 0.95, 0.91), rough=0.9, tile=3.0, **k)
    M['trim'] = C.mat('M_IcoTrim', 'Plaster003', tint=(1.04, 1.02, 0.97), rough=0.85, tile=2.0, **k)
    M['stone'] = C.mat('M_IcoStone', 'Concrete034', tint=(0.95, 0.92, 0.84), rough=0.9, tile=2.5, **k)
    M['marble'] = C.mat('M_IcoMarble', 'Concrete034', tint=(1.10, 1.10, 1.08), rough=0.6, tile=3.0, **k)
    M['church'] = C.mat('M_IcoChurchStone', 'Concrete034', tint=(0.42, 0.38, 0.34), rough=0.95, tile=2.0, **k)
    # 2026-12-29: roofs/shutters use mono=True (tint = absolute colour). The old multiply tint on the orange RoofingTiles006 /
    # brown Planks012 textures gave (35,22,16) slate and (27,40,22) shutters = pure black in the game (see bl_common._prep).
    M['slate'] = C.mat('M_IcoSlate', 'RoofingTiles006', tint=(0.37, 0.375, 0.38), rough=0.7, tile=1.4, mono=True, **k)
    M['slate_b'] = C.mat('M_IcoSlateBrown', 'RoofingTiles006', tint=(0.33, 0.30, 0.29), rough=0.75, tile=1.4, mono=True, **k)
    M['flat'] = C.mat('M_IcoFlatRoof', 'Concrete034', tint=(0.55, 0.55, 0.53), rough=0.95, tile=3.0, **k)
    M['shutter_g'] = C.mat('M_IcoShutterGreen', 'Planks012', tint=(0.20, 0.45, 0.30), rough=0.7, tile=1.0, mono=True, **k)
    M['shutter_d'] = C.mat('M_IcoShutterDark', 'Planks012', tint=(0.27, 0.33, 0.30), rough=0.7, tile=1.0, mono=True, **k)
    # glass: the game clamps it to a dielectric (assets.tameMaterial), so the albedo alone decides; 0.045 linear read as pure black
    M['glass'] = C.mat('M_IcoGlass', color=(0.12, 0.15, 0.18), rough=0.12, metal=0.3)
    M['iron'] = C.mat('M_IcoIron', color=(0.075, 0.08, 0.085), rough=0.5, metal=0.7)
    M['redstrip'] = C.mat('M_IcoRedBrown', 'Plaster003', tint=(0.66, 0.24, 0.18), rough=0.9, tile=3.0, **k)
    M['clock'] = C.mat('M_IcoClockFace', color=(0.92, 0.92, 0.88), rough=0.5)
    M['gold'] = C.mat('M_Gold', color=(0.75, 0.52, 0.12), rough=0.4, metal=0.8)
    M['aged'] = C.mat('M_PlasterAged', 'Plaster003', tint=(0.74, 0.65, 0.48), rough=0.97, tile=2.5)
    M['ochre'] = C.mat('M_PlasterOchre', 'Plaster003', tint=(0.88, 0.70, 0.40), rough=0.95, tile=2.5)
    M['roof'] = C.mat('M_RoofTile', 'RoofingTiles006', tint=(0.62, 0.50, 0.46), rough=0.75, tile=1.6)
    M['red'] = C.mat('M_RedLacquer', 'Planks012', tint=(1.7, 0.17, 0.12), rough=0.55, tile=1.5)
    return M


# ------------------------------------------------------------------ 2D helpers
def clean(ring):
    pts = [tuple(p) for p in ring]
    if pts[0] == pts[-1]:
        pts = pts[:-1]
    out = []
    for p in pts:
        if not out or math.dist(p, out[-1]) > 0.3:
            out.append(p)
    if len(out) > 3 and math.dist(out[0], out[-1]) < 0.3:
        out.pop()
    changed = True
    while changed and len(out) > 3:
        changed = False
        for i in range(len(out)):
            a, b, c = out[i - 1], out[i], out[(i + 1) % len(out)]
            cr = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
            if abs(cr) < 0.03 * math.dist(a, b) * math.dist(b, c):
                out.pop(i)
                changed = True
                break
    return C.ccw(out)


def offset(pts, d):
    """Miter offset of a CCW ring (d > 0 outward), miter clamped to 2.5 d."""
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


def edges(pts, minlen=0.0):
    """Yield frames (a, t, n, L) of a CCW ring; n = outward normal."""
    for i in range(len(pts)):
        a, b = pts[i], pts[(i + 1) % len(pts)]
        L = math.dist(a, b)
        if L < max(minlen, 1e-6):
            continue
        t = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        yield a, t, (t[1], -t[0]), L


def front_edge(pts, d):
    dl = math.hypot(*d)
    d = (d[0] / dl, d[1] / dl)
    return max(edges(pts, 2.0), key=lambda e: e[3] * max(0.0, e[2][0] * d[0] + e[2][1] * d[1]) ** 3)


def axis_frame(pts, d):
    """Frame on the footprint's main axis (longest edge): n = the axis direction closest to d, a = front-left corner of the
    footprint extent, L = full width. Robust for notched outlines (churches) where front_edge may pick a small chapel."""
    a0, t0, n0, _ = max(edges(pts, 0.5), key=lambda e: e[3])
    cands = [(t0, (t0[1], -t0[0])), ((-t0[0], -t0[1]), (-t0[1], t0[0])), (n0, (n0[1], -n0[0])), ((-n0[0], -n0[1]), (-n0[1], n0[0]))]
    n, t = max(((c[0], (-c[0][1], c[0][0])) for c in cands), key=lambda c: c[0][0] * d[0] + c[0][1] * d[1])
    F0 = ((0.0, 0.0), t, n, 1.0)
    u0, u1, d0, d1 = extent(pts, F0)
    return ((t[0] * u0 + n[0] * d1, t[1] * u0 + n[1] * d1), t, n, u1 - u0)


def extent(pts, F):
    """Range of ring along (t, n) of frame F: (umin, umax, dmin, dmax)."""
    a, t, n, _ = F
    us = [(p[0] - a[0]) * t[0] + (p[1] - a[1]) * t[1] for p in pts]
    ds = [(p[0] - a[0]) * n[0] + (p[1] - a[1]) * n[1] for p in pts]
    return min(us), max(us), min(ds), max(ds)


def P(F, u, z, d):
    a, t, n, _ = F
    return (a[0] + t[0] * u + n[0] * d, a[1] + t[1] * u + n[1] * d, z)


def arch(w, h, z0, kind='round', n=6):
    if kind == 'rect':
        return [(-w / 2, z0), (w / 2, z0), (w / 2, z0 + h), (-w / 2, z0 + h)]
    if kind == 'pointed':
        return C.pointed_arch(w, h, z0, n)
    return C.round_arch(w, h, z0, n)


# ------------------------------------------------------------------ 3D primitives in an edge frame
class K:
    """Facade kit bound to one Builder."""

    def __init__(self, B, M):
        self.B, self.M = B, M

    def obox(self, m, F, u, d, z, wu, wd, hz, sides_only=False):
        a, t, n, _ = F
        c = P(F, u, 0, d)
        v = []
        for zz in (z, z + hz):
            for x, y in ((-wd / 2, -wu / 2), (wd / 2, -wu / 2), (wd / 2, wu / 2), (-wd / 2, wu / 2)):
                v.append((c[0] + n[0] * x + t[0] * y, c[1] + n[1] * x + t[1] * y, zz))
        idx = [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        if not sides_only:
            idx += [(0, 3, 2, 1), (4, 5, 6, 7)]
        for q in idx:
            self.B.face(m, [v[i] for i in q])

    def tent(self, m, F, u, d, z, wu, wd, hr):
        """Small gable cap, ridge along n."""
        p = [P(F, u + s * wu / 2, z, d + e * wd / 2) for s, e in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        r0, r1 = P(F, u, z + hr, d - wd / 2), P(F, u, z + hr, d + wd / 2)
        B = self.B
        B.oriented(m, [p[0], p[3], r1, r0], (-F[1][0], -F[1][1], 0.5))
        B.oriented(m, [p[1], r0, r1, p[2]], (F[1][0], F[1][1], 0.5))
        B.oriented(m, [p[2], r1, p[3]], (F[2][0], F[2][1], 0))
        B.oriented(m, [p[0], r0, p[1]], (-F[2][0], -F[2][1], 0))

    def panel(self, m, F, u, outline, d):
        n = F[2]
        self.B.oriented(m, [P(F, u + x, z, d) for x, z in outline], (n[0], n[1], 0))

    def window(self, F, u, z0, w, h, kind, trim, shutter=None, frame=0.16, relief=0.09):
        inner = arch(w, h, z0, kind)
        outer = arch(w + 2 * frame, h, z0 - frame, kind)
        self.panel(self.M['glass'], F, u, inner, 0.015)
        zlo, zhi = min(p[1] for p in inner), max(p[1] for p in inner)
        mb = 0.035 if w < 1.0 else 0.05           # sash bars: one vertical + one transom (a window reads as a window, not a hole)
        zt = zlo + min(0.62 * (zhi - zlo), h - mb)     # transom stays in the straight part (poked past short arches)
        self.panel(trim, F, u, [(-mb, zlo), (mb, zlo), (mb, zhi), (-mb, zhi)], 0.035)
        self.panel(trim, F, u, [(-w / 2, zt - mb), (w / 2, zt - mb), (w / 2, zt + mb), (-w / 2, zt + mb)], 0.04)
        n3 = (F[2][0], F[2][1], 0)
        B = self.B
        cx = sum(p[0] for p in inner) / len(inner)
        cz = sum(p[1] for p in inner) / len(inner)
        for i in range(len(inner)):
            j = (i + 1) % len(inner)
            if i == 0:                      # sill: a box instead of the bottom frame strip
                continue
            B.oriented(trim, [P(F, u + inner[i][0], inner[i][1], relief), P(F, u + inner[j][0], inner[j][1], relief),
                              P(F, u + outer[j][0], outer[j][1], relief), P(F, u + outer[i][0], outer[i][1], relief)], n3)
            mx, mz = (outer[i][0] + outer[j][0]) / 2 - cx, (outer[i][1] + outer[j][1]) / 2 - cz
            ox, oy = F[1][0] * mx, F[1][1] * mx
            B.oriented(trim, [P(F, u + outer[i][0], outer[i][1], 0), P(F, u + outer[j][0], outer[j][1], 0),
                              P(F, u + outer[j][0], outer[j][1], relief), P(F, u + outer[i][0], outer[i][1], relief)], (ox, oy, mz))
        self.obox(trim, F, u, 0.1, z0 - 0.16, w + 0.5, 0.2, 0.16)
        if kind == 'round':
            self.obox(trim, F, u, 0.12, z0 + h + w / 2 - 0.05, 0.36, 0.14, 0.4)    # keystone
        if shutter is not None:
            sw = w / 2
            for s in (-1, 1):
                self.obox(shutter, F, u + s * (w / 2 + frame + sw / 2 + 0.03), 0.06, z0, sw, 0.05, h, sides_only=False)


def facade(k, pts, spec):
    """Walls + windows + cornices + roof for one ring. Returns top height of the walls."""
    M, B = k.M, k.B
    wall, trim = M[spec['wall']], M[spec.get('trim', 'trim')]
    shutter = M[spec['shutter']] if spec.get('shutter') else None
    floors = spec['floors']
    H = sum(f[0] for f in floors)
    plinth = spec.get('plinth', 0.8)
    bay = spec.get('bay', 3.6)
    B.prism(wall, pts, 0, H, bottom=False, top=False)
    B.prism(M[spec.get('plinth_mat', 'stone')], offset(pts, 0.12), -0.3, plinth, bottom=False)
    z = 0
    for fi, (fh, style) in enumerate(floors):
        if fi > 0 and spec.get('bands', True):
            B.prism(trim, offset(pts, 0.18), z - 0.12, z + 0.22, bottom=True)
        for F in edges(pts, 2.2):
            L = F[3]
            nb = int(L / bay)
            if nb < 1:
                continue
            for b in range(nb):
                u = (b + 0.5) * L / nb
                if style in ('rect', 'arch', 'tall_arch', 'pointed', 'arcade'):
                    w = {'rect': 1.25, 'arch': 1.35, 'tall_arch': 1.7, 'pointed': 1.4, 'arcade': min(2.6, L / nb * 0.62)}[style]
                    kind = {'rect': 'rect', 'pointed': 'pointed'}.get(style, 'round')
                    z0 = z + (0.15 if style == 'arcade' else max(fh * 0.2, 0.9 if fi == 0 else 0.6))
                    h = fh - (z0 - z) - (w / 2 if kind != 'rect' else 0) - (0.9 if kind == 'pointed' else 0) - fh * 0.14
                    k.window(F, u, z0 if fi or style == 'arcade' else max(z0, plinth + 0.15), w, max(h, 1.0), kind, trim,
                             shutter if (kind == 'rect' and style != 'arcade') else None)
                elif style == 'fin':          # modern strip windows between vertical fins
                    k.panel(M['glass'], F, u, arch(L / nb - 0.7, fh * 0.58, z + fh * 0.22, 'rect'), 0.02)
                    k.obox(trim, F, u, 0.12, z + fh * 0.18, L / nb - 0.5, 0.25, 0.14)
                elif style == 'pillar':       # square pillar colonnade with tall glazing
                    k.panel(M['glass'], F, u, arch(L / nb - 1.6, fh * 0.75, z + 0.4, 'rect'), 0.02)
                    k.obox(trim, F, u - L / nb / 2, 0.35, z, 1.0, 0.7, fh)
            if style == 'fin' or spec.get('pilasters'):
                for b in range(nb + 1):
                    fw, fd = (0.45, 0.7) if style == 'fin' else (0.55, 0.2)
                    u = min(max(b * L / nb, fw / 2), L - fw / 2)
                    k.obox(trim if style != 'fin' else M[spec.get('fin', spec.get('trim', 'trim'))], F, u, fd / 2, z, fw, fd, fh,
                           sides_only=True)
        z += fh
    # main cornice
    B.prism(trim, offset(pts, 0.32), H - 0.45, H - 0.15)
    B.prism(trim, offset(pts, 0.6), H - 0.15, H + 0.25)
    roof = spec.get('roof', {'type': 'flat'})
    top = H + 0.25
    if roof['type'] == 'mansard':
        rm = M[roof.get('mat', 'slate')]
        r0 = offset(pts, 0.35)
        r1, dd = G.safe_inset(pts, roof.get('inset', 2.0))      # never flips on concave outlines (old inverted-roof bug)
        if r1 is None:
            r1, dd = [(p[0], p[1]) for p in offset(pts, -0.3)], 0.3
        h = roof.get('h', 3.5) * min(1.0, dd / roof.get('inset', 2.0) + 0.25)
        for i in range(len(r0)):
            j = (i + 1) % len(r0)
            nx, ny = (r0[j][1] - r0[i][1]), -(r0[j][0] - r0[i][0])
            B.oriented(rm, [(r0[i][0], r0[i][1], top), (r0[j][0], r0[j][1], top), (r1[j][0], r1[j][1], top + h),
                            (r1[i][0], r1[i][1], top + h)], (nx, ny, 0.6))
        B.prism(M['flat'] if roof.get('flat_top', True) else rm, r1, top + h - 0.02, top + h, bottom=False, sides=False)
        if roof.get('dormers', True):
            for F in edges(pts, 6.0):
                nb = int(F[3] / bay)
                for b in range(0, nb, 2):
                    u = (b + 0.5) * F[3] / nb
                    dd = -roof.get('inset', 2.0) * 0.3
                    k.obox(trim, F, u, dd, top, 1.5, 1.6, 1.9)
                    k.panel(M['glass'], F, u, arch(0.8, 1.0, top + 0.35, 'round'), dd + 0.81)
                    k.tent(rm, F, u, dd, top + 1.9, 1.8, 1.8, 0.8)
        top += h
    elif roof['type'] == 'flat':
        B.prism(M['flat'], pts, H + 0.25, H + 0.28, bottom=False, sides=False)
        par = roof.get('parapet', 'solid')
        if par == 'solid':
            for F in edges(pts, 0.5):
                k.obox(wall, F, F[3] / 2, 0.15, H + 0.25, F[3] + 0.3, 0.3, 0.85)
            top = H + 1.1
        elif par == 'balustrade':
            for F in edges(pts, 1.5):
                L = F[3]
                k.obox(trim, F, L / 2, 0.2, top, L, 0.4, 0.18)
                k.obox(trim, F, L / 2, 0.2, top + 0.85, L, 0.42, 0.16)
                for b in range(int(L / 0.42)):
                    k.obox(trim, F, (b + 0.5) * L / int(L / 0.42), 0.2, top + 0.18, 0.14, 0.14, 0.67, sides_only=True)
            top += 1.0
    return H, top


# ------------------------------------------------------------------ shared special parts
def dome(B, m, c, z, R, h=None, seg=16, rings=4, lantern=None, finial=None):
    h = h or R
    for i in range(rings):
        a0, a1 = math.pi / 2 * i / rings, math.pi / 2 * (i + 1) / rings
        B.cyl(m, (c[0], c[1], z + h * math.sin(a0)), R * math.cos(a0), R * math.cos(a1) if i < rings - 1 else 0.0,
              h * (math.sin(a1) - math.sin(a0)), seg=seg, cap_bot=(i == 0), cap_top=False)
    top = z + h
    if lantern:
        lm, lr, lh = lantern
        B.cyl(lm, (c[0], c[1], top - 0.3), lr, lr, lh, seg=8)
        top += lh - 0.3
    if finial:
        B.cyl(finial, (c[0], c[1], top), 0.18, 0.0, 2.0, seg=6)
    return top


def sq_dome(B, m, F, u, d, z, w, h, top_w=0.8, finial=None):
    """Square slate 'imperial' dome on a pavilion (frustum stack, convex)."""
    c = P(F, u, 0, d)
    ang = math.atan2(F[1][1], F[1][0])
    Mx = Matrix.Translation((c[0], c[1], 0)) @ Matrix.Rotation(ang, 4, 'Z')
    steps = [(1.0, 0.0), (0.88, 0.45), (0.62, 0.8), (top_w / w, 1.0)]
    for (w0, z0), (w1, z1) in zip(steps, steps[1:]):
        B.frustum(m, (0, 0, z + h * z0), w * w0, w * w0, w * w1, w * w1, h * (z1 - z0), M=Mx, cap=(z1 == 1.0))
    if finial:
        B.cyl(finial, (c[0], c[1], z + h), 0.15, 0.0, 2.2, seg=6)


def columns(k, F, u0, u1, n, d, z, h, r=0.4, m=None, pairs=False):
    m = m or k.M['trim']
    for i in range(n):
        u = u0 + (u1 - u0) * (i + 0.5) / n
        for s in ((-0.55, 0.55) if pairs else (0,)):
            c = P(F, u + s * r * 2, 0, d)
            k.B.cyl(m, (c[0], c[1], z), r * 1.35, r * 1.35, 0.3, seg=4, cap_bot=False)
            k.B.cyl(m, (c[0], c[1], z + 0.3), r, r * 0.9, h - 0.6, seg=10, cap_bot=False, cap_top=False)
            k.B.cyl(m, (c[0], c[1], z + h - 0.3), r * 1.35, r * 1.35, 0.3, seg=4, cap_bot=False)


def stairs(k, F, u, d0, wu, n, rise=0.17, tread=0.38):
    for i in range(n):                          # step i (0 = lowest) runs from the wall line d0 out to d0 + (n - i) * tread
        k.obox(k.M['stone'], F, u, d0 + (n - i) * tread / 2, 0, wu, (n - i) * tread, rise * (i + 1))


def pavilion(k, F, u, wu, dp, H, wall, trim, floors_n, kind='round'):
    """Projecting front block with its own windows (dp = depth in front of the wall)."""
    k.obox(wall, F, u, dp / 2, 0, wu, dp, H)
    F2 = (P(F, u - wu / 2, 0, dp)[:2], F[1], F[2], wu)
    nb = max(1, int(wu / 3.6))
    fh = H / floors_n
    for f in range(floors_n):
        for b in range(nb):
            k.window(F2, (b + 0.5) * wu / nb, f * fh + fh * 0.18 + (0.6 if f == 0 else 0), 1.4, fh * 0.48, kind if f < floors_n - 1 else 'rect',
                     trim)
    k.obox(trim, F, u, dp / 2, H - 0.4, wu + 0.6, dp + 0.6, 0.6)
    return F2


def ring_of(R, name):
    return [clean(r) for r in R[name]['rings'] if len(r) >= 4]


def origin_of(rings):
    pts = [p for r in rings for p in r]
    return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))


def local(rings, o):
    return [C.ccw([(p[0] - o[0], p[1] - o[1]) for p in r]) for r in rings]


# ------------------------------------------------------------------ buildings
def nha_hat_lon(k, pts):
    M = k.M
    spec = dict(wall='yellow', floors=[(6.0, 'arcade'), (6.5, 'tall_arch'), (3.0, 'rect')], bay=4.2, plinth=1.2, pilasters=True,
                roof=dict(type='mansard', h=4.0, inset=2.4, dormers=True))
    H, top = facade(k, pts, spec)
    F = front_edge(pts, (-1.0, 0.25))          # main facade faces Tràng Tiền (WNW) — verify on photo
    L = F[3]
    wc = min(30.0, L * 0.45)
    F2 = pavilion(k, F, L / 2, wc, 4.0, H + 1.5, M['yellow'], M['trim'], 3)
    columns(k, F, L / 2 - wc / 2, L / 2 + wc / 2, 4, 4.6, 6.0, 7.0, r=0.42, pairs=True)
    k.obox(M['trim'], F, L / 2, 4.3, 13.0, wc + 1.0, 1.6, 0.6)
    sq_dome(k.B, M['slate'], F, L / 2, 1.0, H + 2.1, 11.0, 6.5, top_w=2.4, finial=M['gold'])
    for s in (-1, 1):                          # corner pavilions with square domes
        u = L / 2 + s * (L / 2 - 4.5)
        pavilion(k, F, u, 8.5, 2.2, H + 2.5, M['yellow'], M['trim'], 3)
        sq_dome(k.B, M['slate'], F, u, 0.2, H + 3.1, 7.5, 5.0, top_w=1.2, finial=M['gold'])
    stairs(k, F, L / 2, 4.0, wc * 0.8, 7)
    # stage fly tower (roof above the auditorium), behind the front
    u0, u1, d0, d1 = extent(pts, F)
    c = P(F, (u0 + u1) / 2, 0, d0 * 0.55)
    ang = math.atan2(F[1][1], F[1][0])
    Mx = Matrix.Translation((c[0], c[1], 0)) @ Matrix.Rotation(ang, 4, 'Z')
    k.B.frustum(M['yellow'], (0, 0, H), 24, 24, 24, 24, 8.0, M=Mx, cap=False)
    k.B.frustum(M['trim'], (0, 0, H + 8.0), 25.2, 25.2, 25.2, 25.2, 0.6, M=Mx)
    k.B.frustum(M['slate'], (0, 0, H + 8.6), 25.0, 25.0, 9.0, 9.0, 6.5, M=Mx)


def rose_window(k, F, zc, R, st):
    """Rose window: dark glass disc, moulded outer ring, 12 radial mullions, inner ring, 12 petal oculi, hub (photo NhaThoLon)."""
    M = k.M

    def ring(r0, r1, d, n=24):
        for i in range(n):
            a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
            k.panel(st, F, 0, [(r0 * math.cos(a0), zc + r0 * math.sin(a0)), (r1 * math.cos(a0), zc + r1 * math.sin(a0)),
                               (r1 * math.cos(a1), zc + r1 * math.sin(a1)), (r0 * math.cos(a1), zc + r0 * math.sin(a1))][::-1], d)
    k.panel(M['glass'], F, 0, [(R * math.cos(-2 * math.pi * i / 24), zc + R * math.sin(-2 * math.pi * i / 24)) for i in range(24)][::-1], 0.02)
    ring(R, R + 0.45, 0.10)
    ring(R * 0.5, R * 0.5 + 0.12, 0.06)
    for i in range(12):
        a = 2 * math.pi * i / 12
        ca, sa = math.cos(a), math.sin(a)
        w = 0.07
        k.panel(st, F, 0, [(0.45 * ca - w * sa, zc + 0.45 * sa + w * ca), (0.45 * ca + w * sa, zc + 0.45 * sa - w * ca),
                           (R * ca + w * sa, zc + R * sa - w * ca), (R * ca - w * sa, zc + R * sa + w * ca)], 0.06)
        a2 = a + math.pi / 12
        cx, cz = R * 0.76 * math.cos(a2), zc + R * 0.76 * math.sin(a2)
        k.panel(st, F, 0, [(cx + 0.24 * math.cos(2 * math.pi * j / 8), cz + 0.24 * math.sin(2 * math.pi * j / 8)) for j in range(8)], 0.05)
    k.panel(st, F, 0, [(0.45 * math.cos(2 * math.pi * i / 12), zc + 0.45 * math.sin(2 * math.pi * i / 12)) for i in range(12)], 0.07)


def nha_tho_lon(k, pts):
    M = k.M
    st = M['church']
    F = axis_frame(pts, (1.0, -0.1))
    u0, u1, d0, d1 = extent(pts, F)
    L = F[3]
    uc = L / 2
    nave_w, aisle_h, nave_h, ridge = 20.5, 10.0, 18.0, 25.0
    facade(k, pts, dict(wall='church', trim='church', plinth_mat='church', floors=[(aisle_h, 'pointed')], bay=4.8, bands=False,
                        pilasters=True, roof=dict(type='flat', parapet=None)))
    # nave: clerestory body + gable roof, running from the front edge to the back
    depth = -d0
    k.obox(st, F, uc, -depth / 2, aisle_h, nave_w, depth, nave_h - aisle_h)
    # side clerestory windows (two long sides of the nave), frames along -n
    for s in (-1, 1):
        a = P(F, uc + s * nave_w / 2, 0, 0)[:2] if s > 0 else P(F, uc - nave_w / 2, 0, -depth)[:2]
        t = (-F[2][0], -F[2][1]) if s > 0 else (F[2][0], F[2][1])
        Fs = (a, t, (t[1], -t[0]), depth)
        nb = int(depth / 5.0)
        for b in range(1, nb):
            k.window(Fs, b * depth / nb, aisle_h + 1.6, 1.6, 2.6, 'pointed', st)
    # gable roof
    rl, rr = P(F, uc - nave_w / 2 - 0.6, nave_h, 0.0), P(F, uc + nave_w / 2 + 0.6, nave_h, 0.0)
    bl, br = P(F, uc - nave_w / 2 - 0.6, nave_h, -depth), P(F, uc + nave_w / 2 + 0.6, nave_h, -depth)
    t0, t1 = P(F, uc, ridge, 0.0), P(F, uc, ridge, -depth)
    k.B.oriented(M['slate'], [rl, t0, t1, bl], (-F[1][0], -F[1][1], 1))
    k.B.oriented(M['slate'], [rr, br, t1, t0], (F[1][0], F[1][1], 1))
    k.B.oriented(st, [P(F, uc - nave_w / 2, nave_h, -depth), P(F, uc + nave_w / 2, nave_h, -depth), P(F, uc, ridge, -depth)],
                 (-F[2][0], -F[2][1], 0))
    # west front: gable wall between the towers, rose window, 3 portals, cross
    k.obox(st, F, uc, 0.5, 0, 9.0, 1.0, 22.0)
    k.B.oriented(st, [P(F, uc - 4.5, 22.0, 1.0), P(F, uc + 4.5, 22.0, 1.0), P(F, uc, 26.0, 1.0)], (F[2][0], F[2][1], 0))
    Ff = (P(F, uc, 0, 1.0)[:2], F[1], F[2], 1.0)
    rose_window(k, Ff, 17.0, 2.3, st)
    k.window(Ff, 0, 0.3, 3.0, 4.2, 'pointed', st)
    k.window(Ff, 0, 9.5, 2.0, 3.0, 'pointed', st)
    k.B.cyl(st, P(F, uc, 26.0, 1.0), 0.15, 0.15, 3.2, seg=4)
    k.obox(st, F, uc, 1.0, 28.0, 1.6, 0.3, 0.3)
    # twin bell towers
    tw = 7.5
    dcen = 1.0 - tw / 2
    for s in (-1, 1):
        u = uc + s * (nave_w / 2 - tw / 2 + 1.0)
        k.obox(st, F, u, dcen, 0, tw, tw, 31.5)
        for (dx, dd) in ((-1, -1), (1, -1), (1, 1), (-1, 1)):       # corner buttresses
            k.obox(st, F, u + dx * (tw / 2 - 0.3), dcen + dd * (tw / 2 - 0.3), 0, 1.0, 1.0, 29.0, sides_only=True)
        Ft = (P(F, u - tw / 2, 0, 1.0)[:2], F[1], F[2], tw)
        k.window(Ft, tw / 2, 0.3, 2.6, 3.4, 'pointed', st)             # side portals
        for zz in (9.0, 15.5):
            k.window(Ft, tw / 2, zz, 1.6, 2.6, 'pointed', st)
        for zz in (21.5,):                                           # belfry louvres, all four faces
            for side in range(4):
                ang = math.atan2(F[1][1], F[1][0]) + side * math.pi / 2
                t = (math.cos(ang), math.sin(ang))
                c = P(F, u, 0, dcen)
                Fb = ((c[0] - t[0] * tw / 2 + t[1] * tw / 2, c[1] - t[1] * tw / 2 - t[0] * tw / 2), t, (t[1], -t[0]), tw)
                for du in (-1.2, 1.2):
                    k.window(Fb, tw / 2 + du, zz, 1.3, 4.8, 'pointed', st, relief=0.15)
        # crenellated top + corner pinnacles
        for side in range(4):
            ang = math.atan2(F[1][1], F[1][0]) + side * math.pi / 2
            t = (math.cos(ang), math.sin(ang))
            c = P(F, u, 0, dcen)
            Fb = ((c[0] - t[0] * tw / 2 + t[1] * tw / 2, c[1] - t[1] * tw / 2 - t[0] * tw / 2), t, (t[1], -t[0]), tw)
            for b in range(5):
                k.obox(st, Fb, (b + 0.5) * tw / 5, -0.25, 31.5, 0.8, 0.5, 1.0)
            c2 = P(Fb, 0, 0, 0)
            k.B.cyl(st, (c2[0], c2[1], 31.5), 0.5, 0.05, 3.2, seg=4)


def buu_dien(k, pts):
    M = k.M
    H, top = facade(k, pts, dict(wall='white', trim='white', floors=[(5.0, 'fin')] + [(4.2, 'fin')] * 3, bay=3.2, plinth=0.6,
                                 roof=dict(type='flat', parapet='solid')))
    F = front_edge(pts, (-1.0, 0.0))             # faces the lake (west)
    L = F[3]
    u = L / 2
    k.obox(M['white'], F, u, -2.5, top, 5.0, 5.0, 3.0)
    k.obox(M['white'], F, u, -2.5, top + 3.0, 3.6, 3.6, 3.6)
    k.obox(M['trim'], F, u, -2.5, top + 6.6, 4.2, 4.2, 0.35)
    for side in range(4):
        ang = math.atan2(F[1][1], F[1][0]) + side * math.pi / 2
        t = (math.cos(ang), math.sin(ang))
        c = P(F, u, 0, -2.5)
        Fb = ((c[0] - t[0] * 1.8 + t[1] * 1.8, c[1] - t[1] * 1.8 - t[0] * 1.8), t, (t[1], -t[0]), 3.6)
        k.panel(M['clock'], Fb, 1.8, [(1.3 * math.cos(2 * math.pi * i / 20), top + 4.8 + 1.3 * math.sin(2 * math.pi * i / 20)) for i in range(20)], 0.03)
        k.obox(M['iron'], Fb, 1.8, 0.06, top + 4.75, 0.1, 0.04, 0.9)                    # hands (no numerals: D25)
        k.obox(M['iron'], Fb, 1.8 + 0.3, 0.06, top + 4.75, 0.7, 0.04, 0.1)
    c = P(F, u, 0, -2.5)
    k.B.cyl(M['iron'], (c[0], c[1], top + 6.95), 0.07, 0.05, 7.0, seg=5)
    k.obox(M['glass'], F, u, 0.05, 0.6, 8.0, 0.1, 4.0)                                   # main entrance


def trang_tien_plaza(k, pts):
    M = k.M
    H, top = facade(k, pts, dict(wall='cream', floors=[(5.5, 'arcade'), (4.2, 'rect'), (4.2, 'rect'), (4.2, 'rect')], bay=4.0,
                                 plinth=0.6, roof=dict(type='flat', parapet='balustrade')))
    for F in edges(pts, 20.0):                   # giant order colonnade on the long sides
        nb = int(F[3] / 4.0)
        columns(k, F, 0, F[3], nb, 0.55, 5.5, H - 5.5, r=0.38)
        k.obox(M['iron'], F, F[3] / 2, 1.4, 4.6, F[3] - 2, 2.8, 0.15)                   # shop canopy
    # corner rotunda + slate dome at the Tràng Tiền / Hàng Bài corner (north-west vertex)
    c = max(pts, key=lambda p: -p[0] + p[1])
    cx, cy = (c[0] * 0.85, c[1] * 0.85)
    k.B.cyl(M['cream'], (cx, cy, 0), 8.0, 8.0, H + 1.5, seg=20, cap_bot=False)
    k.B.cyl(M['trim'], (cx, cy, H + 1.5), 8.5, 8.5, 0.6, seg=20, cap_bot=False)
    dome(k.B, M['slate'], (cx, cy), H + 2.1, 7.6, h=6.0, seg=20, lantern=(M['trim'], 1.2, 2.0), finial=M['iron'])


def ubnd(k, pts):
    M = k.M
    H, top = facade(k, pts, dict(wall='marble', trim='marble', fin='marble', floors=[(4.5, 'fin')] + [(3.8, 'fin')] * 4, bay=3.6,
                                 plinth=0.8, roof=dict(type='flat', parapet='solid')))
    # 2026-12-29 (photo UBNDHaNoi/01): the stone-clad central block stands on the middle of the recessed lake front (the OSM
    # outline is a U open to the west; front_edge picked the north wing end, so the block sat on a corner). It rises ~9 m above
    # the wings, full-height red-brown bands on both sides, a column of dark windows, emblem disc (red + gold, no text) near the
    # top, canopy slab over the dark glazed entrance.
    c = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
    west = [e for e in edges(pts, 4.0) if e[2][0] < -0.9]
    F = min(west, key=lambda e: abs(e[0][1] + e[1][1] * e[3] / 2 - c[1])) if west else front_edge(pts, (-1.0, 0.1))
    u, W, Ht = F[3] / 2, min(16.0, F[3] - 0.6), H + 9.0         # block no wider than its bay (bands poked into the wings)
    k.obox(M['marble'], F, u, -3.5, 0, W, 12.0, Ht)
    k.obox(M['marble'], F, u, -3.5, Ht, W + 0.6, 12.6, 0.6)
    for s in (-1, 1):
        k.obox(M['redstrip'], F, u + s * (W / 2 - 1.0), 2.55, 0.8, 1.7, 0.12, Ht - 1.4)
    for zz in range(6, int(Ht) - 7, 4):
        for du in (-3.2, 0.0, 3.2):
            k.panel(M['glass'], F, u + du, arch(1.8, 2.4, zz, 'rect'), 2.55)
    Fc = (P(F, u, 0, 2.58)[:2], F[1], F[2], 1)
    for r, m, d in ((2.0, M['redstrip'], 0.0), (1.35, M['gold'], 0.05)):
        k.panel(m, Fc, 0, [(r * math.cos(2 * math.pi * i / 20), Ht - 4.0 + r * math.sin(2 * math.pi * i / 20)) for i in range(20)], d)
    k.obox(M['marble'], F, u, 4.4, 4.6, 12.0, 4.0, 0.4)
    k.obox(M['glass'], F, u, 2.56, 0.8, 8.0, 0.1, 3.6)
    _ubnd_court(k, pts, F, u, W)


def _ubnd_court(k, pts, F, u, W):
    """2026-12-30 (r5, photo UBNDHaNoi/01): the lake-side court reads as bare paving; the photo is all clipped hedge, low
    sculpted shrubs, a row of red flags on the left and two tall flagpoles beside the block. Kept inside the U (wing tips)."""
    import random
    M, B = k.M, k.B
    rng = random.Random(56)
    hedge = M.get('hedge') or C.mat('M_IcoHedge', 'Grass004', tint=(0.16, 0.30, 0.10), rough=1.0, tile=1.5, size=256, nsize=256, mono=True)
    M['hedge'] = hedge
    flag = M.get('flag') or C.mat('M_IcoFlagRed', color=(0.75, 0.06, 0.05), rough=0.8)
    M['flag'] = flag
    n = F[2]
    dmax = max((p[0] - F[0][0]) * n[0] + (p[1] - F[0][1]) * n[1] for p in pts)   # how far the wing tips reach out
    L = F[3]
    dh = max(8.0, dmax - 1.5)
    for u0, u1 in ((0.6, u - 4.0), (u + 4.0, L - 0.6)):                          # clipped hedge across the court, gap at the walk
        if u1 - u0 > 1.0:
            k.obox(hedge, F, (u0 + u1) / 2, dh, 0.0, u1 - u0, 1.2, 1.25)
            k.obox(hedge, F, (u0 + u1) / 2, dh - 4.0, 0.0, u1 - u0 - 2.0, 2.4, 0.45)  # low bed behind it
    for i in range(6):                                                           # sculpted shrubs (tiered, dark)
        uu = (0.12 + 0.15 * i) * L if i < 3 else L - (0.12 + 0.15 * (i - 3)) * L
        if abs(uu - u) < W / 2 + 1.0:
            continue
        p = P(F, uu, 0, dh - rng.uniform(3.0, 5.5))
        B.cyl(leaf_mats(k)[1], (p[0], p[1], 0.0), 0.16, 0.1, 1.6, seg=5, cap_bot=False)
        for j, (zr, rr) in enumerate(((1.5, 1.5), (2.6, 1.1), (3.4, 0.7))):
            B.blob(hedge, (p[0] + rng.uniform(-0.3, 0.3), p[1] + rng.uniform(-0.3, 0.3), zr), rr, rng, seg=7, rings=4, squash=0.55)
    nf = max(2, min(6, int((u - W / 2 - 2.0) / 2.6)))                            # row of flags, left of the block
    for i in range(nf):
        uu = 1.5 + i * 2.6
        p = P(F, uu, 0, dh - 7.0)
        B.cyl(M['iron'], (p[0], p[1], 0.0), 0.05, 0.035, 7.5, seg=5)
        k.obox(flag, F, uu + 0.75, dh - 7.0, 6.2, 1.5, 0.03, 1.05)
    for s in (1, 2):                                                             # two tall poles right of the block
        uu = u + W / 2 + 1.5 + s * 2.2
        if uu < L - 1.0:
            p = P(F, uu, 0, dh - 6.0)
            B.cyl(M['iron'], (p[0], p[1], 0.0), 0.09, 0.05, 15.0, seg=6)
            k.obox(flag, F, uu + 1.3, dh - 6.0, 12.4, 2.6, 0.03, 1.8)


def ngan_hang(k, pts):
    M = k.M
    H, top = facade(k, pts, dict(wall='stone', trim='stone', floors=[(8.0, 'pillar'), (4.5, 'rect')], bay=4.2, plinth=1.0,
                                 roof=dict(type='flat', parapet='solid')))
    c = max(pts, key=lambda p: -p[0] + p[1])     # corner rotunda at the Lý Thái Tổ corner (north-west)
    cx, cy = c[0] * 0.9, c[1] * 0.9
    k.B.cyl(M['stone'], (cx, cy, 0), 7.5, 7.5, H + 2.5, seg=20, cap_bot=False)
    z = H + 2.5
    for r, h in ((7.9, 0.5), (6.6, 1.4), (5.6, 1.3), (4.4, 1.2)):
        k.B.cyl(M['stone'], (cx, cy, z), r, r, h, seg=20, cap_bot=False)
        z += h
    k.B.cyl(M['iron'], (cx, cy, z), 0.07, 0.05, 6.0, seg=5)


def bac_bo_phu(k, pts):
    M = k.M
    H, top = facade(k, pts, dict(wall='yellow', floors=[(5.6, 'arch'), (5.4, 'rect')], shutter='shutter_g', bay=3.6, plinth=1.3,
                                 pilasters=True, roof=dict(type='mansard', mat='slate_b', h=4.0, inset=2.2)))
    F = front_edge(pts, (1.0, 0.0))
    L = F[3]
    pavilion(k, F, L / 2, 12.0, 3.0, H + 1.0, M['yellow'], M['trim'], 2)
    columns(k, F, L / 2 - 5, L / 2 + 5, 4, 3.6, 1.3, 4.6, r=0.35)
    sq_dome(k.B, M['slate_b'], F, L / 2, 0.5, H + 1.6, 11.0, 6.5, top_w=1.5, finial=M['iron'])
    stairs(k, F, L / 2, 3.0, 8.0, 6)
    _bbp_grounds(k, pts, F)


def leaf_mats(k):
    """Leaf-card + bark materials of the city / temple trees (same names as bl_common.std_mats, so they are shared)."""
    M = k.M
    if 'leafcard' not in M:
        M['leafcard'] = C.leaf_mat('M_LeafCard', (0.62, 0.78, 0.55))
        M['bark_std'] = C.mat('M_Bark', 'Bark001', tint=(0.55, 0.5, 0.44), rough=1.0, tile=1.2, size=512, nsize=256)
    return M['leafcard'], M['bark_std']


def leaf_clump(k, c, rad, rz, n, size, rng, tilt=0.8, mat=None, crown=None):
    """n alpha leaf cards (half size ~`size`) filling an ellipsoid of radius rad / half height rz around c.
    crown: crown centre -> each card shades with an outward + upward normal (needs a single-sided `mat`)."""
    lc = mat or leaf_mats(k)[0]
    for _ in range(n):
        a, r = rng.uniform(0, 6.28), rad * math.sqrt(rng.random())
        dz = rng.uniform(-1, 1) * rz * math.sqrt(max(0.0, 1 - (r / rad) ** 2))
        s = size * rng.uniform(0.75, 1.2)
        p = (c[0] + math.cos(a) * r, c[1] + math.sin(a) * r, c[2] + dz)
        nrm = None
        if crown:
            o = Vector(p) - Vector(crown)
            nrm = (o.normalized() * 0.6 + Vector((0, 0, 0.8))).normalized()
        k.B.card(lc, p, s, s * 0.85, rng.uniform(0, 3.14), rng.uniform(-tilt, tilt), nrm=nrm)


def leaf_tree(k, p, h, r, rng, trunk=None, lop=0.0):
    """Street tree: trunk + leaf-card crown (one core clump + 5 jittered side clumps), height h, crown radius r.
    trunk / lop (2026-12-30, old garden trees): trunk base radius + 2 leaning limbs, crown pushed off-centre by lop * r and
    side clumps of uneven size. Defaults keep the old geometry and rng sequence."""
    bark = leaf_mats(k)[1]
    if 'leaftree' not in k.M:          # 2026-12-30: the shared M_LeafCard renders near-black on big dense crowns (flat card normals)
        k.M['leaftree'] = C.leaf_mat('M_LeafCardLit', (0.95, 1.0, 0.62), glow=0.22)
    if trunk is not None:
        a0 = rng.uniform(0, 6.28)
        ox, oy = math.cos(a0) * r * lop, math.sin(a0) * r * lop
        kw = dict(mat=k.M['leaftree'], crown=(p[0] + ox, p[1] + oy, h * 0.7))
        k.B.cyl(bark, (p[0], p[1], 0.0), trunk, trunk * 0.55, h * 0.62, seg=8, cap_bot=False)
        for j in range(2):                                          # two limbs from the trunk top toward the crown sides
            a = a0 + (j - 0.5) * rng.uniform(1.4, 2.2)
            Mx = Matrix.Translation((p[0], p[1], h * 0.55)) @ Matrix.Rotation(a, 4, 'Z') @ Matrix.Rotation(0.8, 4, 'Y')
            k.B.cyl(bark, (0.0, 0.0, 0.0), trunk * 0.42, trunk * 0.2, r * 0.75, seg=6, M=Mx, cap_bot=False)
        leaf_clump(k, (p[0] + ox, p[1] + oy, h * 0.78), r * 0.75, h * 0.16, int(70 + r * 8), 1.8, rng, **kw)
        for j in range(6):
            a = j * 1.047 + rng.uniform(-0.6, 0.6)
            rr = r * rng.uniform(0.45, 0.75)
            leaf_clump(k, (p[0] + ox * 0.5 + math.cos(a) * r * 0.6, p[1] + oy * 0.5 + math.sin(a) * r * 0.6, h * rng.uniform(0.64, 0.84)),
                       rr, h * rng.uniform(0.08, 0.14), int(20 + rr * 7), 1.6, rng, **kw)
        return
    kw = dict(mat=k.M['leaftree'], crown=(p[0], p[1], h * 0.66))
    k.B.cyl(bark, (p[0], p[1], 0.0), 0.34, 0.18, h * 0.66, seg=8, cap_bot=False)
    leaf_clump(k, (p[0], p[1], h * 0.74), r * 0.8, h * 0.2, 80, 1.6, rng, **kw)
    for j in range(5):
        a = j * 1.2566 + rng.uniform(-0.5, 0.5)
        leaf_clump(k, (p[0] + math.cos(a) * r * 0.62, p[1] + math.sin(a) * r * 0.62, h * rng.uniform(0.58, 0.76)),
                   r * 0.6, h * 0.12, 38, 1.35, rng, **kw)


def _bbp_grounds(k, pts, F):
    """2026-12-29 (photo BacBoPhu/01: iron fence + gate piers, lawns, big trees, flagpole): the compound read as an empty paved
    yard. West garden toward Lý Thái Tổ: two lawns split by a path, two rows of big trees, white-plinth iron fence + gate piers
    ~36 m out. East front (Ngô Quyền): lawn strips beside the steps, flagpole. Ground is z = 0 (plinth base)."""
    import random
    M, B = k.M, k.B
    rng = random.Random(7)
    # 2026-12-30: not named *grass*: the game's lawn shader picks dry/lush by world position and this spot falls in a dry patch
    # (yellow-olive + dark blade speckles). Flat texture in the shader's lush colour (groundmat.js uPalLush) instead.
    lawn = C.mat('M_IcoLawnLush', 'Grass004', tint=(0.40, 0.49, 0.22), rough=1.0, tile=2.0, size=512, nsize=256, mono=True)

    def slab(Fe, u0, u1, d0, d1, m=lawn, h=0.12):
        B.prism(m, [P(Fe, u0, 0, d0)[:2], P(Fe, u1, 0, d0)[:2], P(Fe, u1, 0, d1)[:2], P(Fe, u0, 0, d1)[:2]][::-1], 0.0, h, bottom=False)

    Fw = axis_frame(pts, (-1.0, 0.0))             # full ~50 m west side, centred (front_edge picked one segment)
    L = Fw[3]
    D = 36.0
    slab(Fw, -6.0, L / 2 - 2.5, 4.0, D - 3.0)
    slab(Fw, L / 2 + 2.5, L + 6.0, 4.0, D - 3.0)
    # 2026-12-30 (r5): two even rows of same-size trees read as a nursery; the real garden has a few big old trees (tall bare
    # trunks, high lopsided crowns) at irregular spots plus some smaller ones. Poisson-like scatter, fixed seed.
    spots, tries = [], 0
    while len(spots) < 10 and tries < 600:
        tries += 1
        u, d = rng.uniform(-6.0, L + 6.0), rng.uniform(7.0, D - 4.0)
        if abs(u - L / 2) < 5.5 or any((u - a) ** 2 + (d - b) ** 2 < 10.5 ** 2 for a, b in spots):
            continue
        spots.append((u, d))
    for n, (u, d) in enumerate(spots):
        big = n % 5 in (0, 2)                     # 4 of 10 are the big old ones
        h = rng.uniform(18.0, 23.0) if big else rng.uniform(9.0, 13.5)
        r = rng.uniform(5.8, 7.4) if big else rng.uniform(3.0, 4.4)
        leaf_tree(k, P(Fw, u, 0, d), h, r, rng, trunk=0.62 if big else 0.3, lop=0.45 if big else 0.2)
    for u0, u1 in ((-8.0, L / 2 - 2.6), (L / 2 + 2.6, L + 8.0)):            # fence: white plinth, iron posts + rails
        k.obox(M['trim'], Fw, (u0 + u1) / 2, D, 0.0, u1 - u0, 0.35, 0.55)
        for z in (1.15, 1.85):
            k.obox(M['iron'], Fw, (u0 + u1) / 2, D, z, u1 - u0, 0.06, 0.06)
        n = int((u1 - u0) / 1.6)
        for i in range(n + 1):
            k.obox(M['iron'], Fw, u0 + i * (u1 - u0) / n, D, 0.55, 0.05, 0.05, 1.55, sides_only=True)
    for s in (-1, 1):                                                     # gate piers
        k.obox(M['yellow'], Fw, L / 2 + s * 3.0, D, 0.0, 0.9, 0.9, 2.8)
        k.obox(M['trim'], Fw, L / 2 + s * 3.0, D, 2.8, 1.1, 1.1, 0.3)
    u = F[3] / 2                                                          # east front: lawn strips + flagpole
    slab(F, 1.0, u - 6.5, 1.2, 6.5)
    slab(F, u + 6.5, F[3] - 1.0, 1.2, 6.5)
    p = P(F, u - 9.0, 0, 4.0)
    B.cyl(M['iron'], (p[0], p[1], 0.0), 0.1, 0.06, 14.0, seg=6)
    flag = M.get('flag') or C.mat('M_IcoFlagRed', color=(0.75, 0.06, 0.05), rough=0.8)
    M['flag'] = flag
    k.obox(flag, F, u - 9.0 + 1.0, 4.0, 11.6, 2.0, 0.03, 1.35)


def metropole(k, rings):
    M = k.M
    for i, pts in enumerate(rings):
        area = abs(sum(pts[j][0] * pts[(j + 1) % len(pts)][1] - pts[(j + 1) % len(pts)][0] * pts[j][1] for j in range(len(pts)))) / 2
        fl = [(4.6, 'rect'), (3.8, 'rect'), (3.8, 'rect'), (3.8, 'rect')] if area > 400 else [(4.6, 'rect'), (3.8, 'rect')]
        facade(k, pts, dict(wall='white', floors=fl, shutter='shutter_g', bay=3.4, plinth=0.7,
                            roof=dict(type='mansard', h=3.2, inset=1.8, dormers=area > 400)))
    big = max(rings, key=len)
    F = front_edge(big, (-1.0, 0.0))             # Ngô Quyền front: iron + glass canopy over the entrance
    k.obox(M['iron'], F, F[3] / 2, 1.6, 4.0, 9.0, 3.2, 0.18)
    k.obox(M['glass'], F, F[3] / 2, 1.6, 4.18, 8.6, 3.0, 0.05)


def box_faces(c, t, wu, wd):
    """Edge frames (a, t, n, L) of the 4 faces of a box centred c, axis t, size wu (along t) x wd."""
    n = (t[1], -t[0])
    out = []
    for N, T, half_n, L in ((n, t, wd / 2, wu), ((-t[0], -t[1]), (n[0], n[1]), wu / 2, wd),
                            ((-n[0], -n[1]), (-t[0], -t[1]), wd / 2, wu), (t, (-n[0], -n[1]), wu / 2, wd)):
        a = (c[0] + N[0] * half_n - T[0] * L / 2, c[1] + N[1] * half_n - T[1] * L / 2)
        out.append((a, T, N, L))
    return out


def thap_hoa_phong(k, pts):
    """Photos ThapHoaPhong.jpg / _2.jpg (Commons, CC BY-SA 4.0): old-brick plinth ~4.3 m with an east-west arched passage,
    parapet + corner posts with stone beasts, two small salmon-ochre stucco tiers with curled cornices, lotus finial."""
    M = k.M
    brick = C.mat('M_IcoBrickOld', 'Plaster003', tint=(0.62, 0.38, 0.30), rough=0.97, tile=2.0, size=256, nsize=256)
    stucco = C.mat('M_IcoStuccoSalmon', 'Plaster003', tint=(0.86, 0.60, 0.46), rough=0.95, tile=2.0, size=256, nsize=256)
    shadow = C.mat('M_IcoShadow', color=(0.03, 0.03, 0.03), rough=1.0)
    c, t, n, L, W = G.obb(pts)
    w0 = min(L, W, 5.2)
    # plinth (brick) with plaster arch mouldings; passage faces = the two faces closest to east / west
    for F in box_faces(c, t, w0, w0):
        k.panel(brick, F, F[3] / 2, [(-F[3] / 2, 0), (F[3] / 2, 0), (F[3] / 2, 4.3), (-F[3] / 2, 4.3)], 0.0)
        ew = abs(F[2][0]) > 0.7
        if ew:
            k.panel(shadow, F, F[3] / 2, arch(1.5, 2.25, 0.0, 'round', 8), 0.02)
            k.window(F, F[3] / 2, 0.0, 1.5, 2.25, 'round', stucco, frame=0.22, relief=0.1)
            k.obox(M['stone'], F, F[3] / 2, 0.06, 3.35, 1.6, 0.12, 0.6)                 # Báo Ân inscription slab
        else:
            k.panel(shadow, F, F[3] / 2, arch(0.6, 1.4, 1.0, 'round', 6), 0.02)
            k.window(F, F[3] / 2, 1.0, 0.6, 1.4, 'round', stucco, frame=0.12, relief=0.06)
    k.B.prism(brick, offset([(F[0][0], F[0][1]) for F in box_faces(c, t, w0, w0)], 0.0), 4.29, 4.3, bottom=False, sides=False)
    for F in box_faces(c, t, w0, w0):                 # cornice + low parapet + corner posts with beasts
        k.obox(stucco, F, F[3] / 2, 0.15, 4.3, F[3] + 0.3, 0.3, 0.25)
        k.obox(stucco, F, F[3] / 2, -0.12, 4.55, F[3], 0.24, 0.6)
        k.obox(stucco, F, 0.25, -0.25, 4.3, 0.5, 0.5, 1.15)
        k.obox(M['stone'], F, 0.25, -0.25, 5.45, 0.36, 0.42, 0.45)
    z = 4.3
    for w, h in ((w0 * 0.5, 2.0), (w0 * 0.36, 1.8)):  # two stucco tiers with curled cornices (upturned corners)
        fr = box_faces(c, t, w, w)
        for F in fr:
            k.panel(stucco, F, F[3] / 2, [(-F[3] / 2, z), (F[3] / 2, z), (F[3] / 2, z + h), (-F[3] / 2, z + h)], 0.0)
            k.panel(M['stone'], F, F[3] / 2, arch(w * 0.42, h * 0.35, z + h * 0.22, 'round', 6), 0.03)
            k.obox(stucco, F, F[3] / 2, 0.2, z + h, F[3] + 0.4, 0.4, 0.22)
            k.obox(stucco, F, 0.0, 0.2, z + h + 0.12, 0.35, 0.35, 0.32)                  # curled corner
        z += h + 0.22
    k.B.cyl(stucco, (c[0], c[1], z), w0 * 0.12, w0 * 0.07, 0.5, seg=8)
    k.B.cyl(stucco, (c[0], c[1], z + 0.5), 0.3, 0.0, 0.9, seg=8)


def den_ba_kieu(k, rings):
    """Photo DenBaKieu.jpg (Commons, CC BY 2.0): grey stucco pilasters + gate pillars, red lacquer bays with gold lines,
    low hip roof of old moss-brown tiles over a gold scalloped fascia; gate faces the lake (west)."""
    M = k.M
    grey = C.mat('M_IcoStuccoGrey', 'Plaster003', tint=(0.62, 0.63, 0.60), rough=0.95, tile=2.5, size=256, nsize=256)
    moss = C.mat('M_IcoTileMoss', 'RoofingTiles006', tint=(0.44, 0.38, 0.26), rough=0.85, tile=1.4, size=256, nsize=256)
    for i, pts in enumerate(rings):
        cc, t, n, Lb, Wb = G.obb(pts)
        Lr, Wr = Lb - 0.8, Wb - 0.8
        ang = math.atan2(t[1], t[0])
        Mx = Matrix.Translation((cc[0], cc[1], 0)) @ Matrix.Rotation(ang, 4, 'Z')
        hw = 3.6 if i == 0 else 4.0
        k.B.frustum(grey, (0, 0, 0), Lr, Wr, Lr, Wr, hw, M=Mx, cap=False)
        F = max(box_faces(cc, t, Lr, Wr), key=lambda f: -f[2][0])          # face toward the lake (west)
        nb = 3
        for b in range(nb):                       # red lacquer bays between grey pilasters, gold lattice over the door
            u = (b + 0.5) * F[3] / nb
            k.panel(M['red'], F, u, [(-F[3] / nb / 2 + 0.3, 0.3), (F[3] / nb / 2 - 0.3, 0.3), (F[3] / nb / 2 - 0.3, hw - 0.5),
                                     (-F[3] / nb / 2 + 0.3, hw - 0.5)], 0.03)
            k.panel(M['gold'], F, u, [(-0.6, hw - 1.3), (0.6, hw - 1.3), (0.6, hw - 0.8), (-0.6, hw - 0.8)], 0.05)
            k.obox(grey, F, b * F[3] / nb if b else 0.25, 0.15, 0, 0.5, 0.3, hw, sides_only=True)
        k.obox(grey, F, F[3] - 0.25, 0.15, 0, 0.5, 0.3, hw, sides_only=True)
        k.B.frustum(M['gold'], (0, 0, hw - 0.35), Lr + 1.5, Wr + 1.5, Lr + 1.5, Wr + 1.5, 0.3, M=Mx, cap=False)   # scalloped fascia
        k.B.roof(moss, Lr + 0.6, Wr + 0.6, 1.9 if i == 0 else 2.4, over=0.8, flare=0.3, curl=0.35, ridge=max(Lr - Wr, 0) / 2 + 0.4,
                 thick=0.16, M=Mx, z0=hw - 0.05, nx=14, ny=8, under=M['red'])
        k.B.frustum(grey, (0, 0, hw + (1.85 if i == 0 else 2.35)), max(Lr - Wr, 1.0) + 0.8, 0.35, max(Lr - Wr, 1.0) + 0.8, 0.35, 0.5, M=Mx)
        if i == 0:                                # two tall gate pillars with beasts in front of the gate house
            for s in (-1, 1):
                p = P(F, F[3] / 2 + s * (F[3] / 2 + 0.2), 0, 2.2)
                k.B.frustum(grey, (p[0], p[1], 0), 0.8, 0.8, 0.65, 0.65, 5.6)
                k.B.frustum(grey, (p[0], p[1], 5.6), 1.0, 1.0, 1.0, 1.0, 0.3)
                k.B.frustum(M['stone'], (p[0], p[1], 5.9), 0.5, 0.6, 0.3, 0.4, 0.6)


def toa_an(k, pts):
    """Photo ToaAnToiCao.jpg (Commons, CC BY-SA 4.0; the OSM outline is the NEW court building): cream limestone,
    5 floors, giant-order columns over 2 floors, paired windows between pilasters, balustrade, central open rotunda with a
    shallow dome on the north (Hai Bà Trưng) front, blue-grey mansard pavilions at both ends. The old yellow Palais de
    Justice stands behind it (inventory: ToaThuongTham)."""
    M = k.M
    lime = C.mat('M_IcoLimestone', 'Concrete034', tint=(0.97, 0.93, 0.85), rough=0.85, tile=2.5, size=256, nsize=256)
    k.M['lime'] = lime
    H, top = facade(k, pts, dict(wall='lime', trim='trim', floors=[(4.8, 'rect'), (4.0, 'rect'), (3.8, 'rect'), (3.8, 'rect'),
                                                                   (3.6, 'rect')], bay=3.3, plinth=0.6, pilasters=True,
                                 roof=dict(type='flat', parapet='balustrade')))
    F = axis_frame(pts, (0.0, 1.0))               # north front (verify: photo taken from the street, old court behind)
    L = F[3]
    for E in edges(pts, 6.0):                     # giant columns along the front faces
        if E[2][0] * F[2][0] + E[2][1] * F[2][1] > 0.8:
            columns(k, E, 0, E[3], max(2, int(E[3] / 4.2)), 0.9, 0.6, 8.2, r=0.42, m=lime)
    R = min(9.0, L * 0.12)
    cx, cy, _ = P(F, L / 2, 0, -R * 0.9)
    for j in range(9):                            # open colonnade of the rotunda (front half)
        a = math.atan2(F[2][1], F[2][0]) + math.radians(-80 + 20 * j)
        x, y = cx + math.cos(a) * (R + 0.6), cy + math.sin(a) * (R + 0.6)
        k.B.cyl(lime, (x, y, 0.6), 0.55, 0.5, 8.2, seg=10, cap_bot=False)
    k.B.cyl(lime, (cx, cy, 8.8), R + 1.3, R + 1.3, 0.8, seg=24)
    k.B.cyl(lime, (cx, cy, 9.6), R, R, H - 9.6 + 1.2, seg=24, cap_bot=False)
    k.B.cyl(M['trim'], (cx, cy, H + 1.2), R + 0.5, R + 0.5, 0.5, seg=24, cap_bot=False)
    dome(k.B, lime, (cx, cy), H + 1.7, R * 0.95, h=R * 0.42, seg=24)
    ang = math.atan2(F[1][1], F[1][0])
    for s in (0, 1):                              # mansard end pavilions
        u = 6.0 if s == 0 else L - 6.0
        c = P(F, u, 0, -8.0)
        Mx = Matrix.Translation((c[0], c[1], 0)) @ Matrix.Rotation(ang, 4, 'Z')
        k.B.frustum(M['slate'], (0, 0, top), 12.0, 16.0, 7.0, 11.0, 4.2, M=Mx)


def buu_dien_le_thach(k, pts):
    """Photos BuuDienLeThach.jpg (Hôtel des Postes postcard, PD) / _2.jpg (CC BY-SA 4.0): cream render, arcade of tall
    round arches with keystones, dark-green shuttered windows over balustrade panels, pilasters, slate mansard + dormers."""
    M = k.M
    M['cream_l'] = C.mat('M_IcoCreamLight', 'Plaster003', tint=(0.97, 0.93, 0.82), rough=0.92, tile=3.0, size=256, nsize=256)
    H, top = facade(k, pts, dict(wall='cream_l', floors=[(5.0, 'arcade'), (4.3, 'rect'), (4.3, 'rect')], shutter='shutter_d', bay=3.4,
                                 plinth=0.8, pilasters=True, roof=dict(type='mansard', h=3.6, inset=1.8)))
    for F in edges(pts, 2.2):                    # balustrade panels under the first-floor windows
        nb = int(F[3] / 3.4)
        for b in range(nb):
            k.obox(M['trim'], F, (b + 0.5) * F[3] / nb, 0.06, 5.15, 1.7, 0.12, 0.7)


BUILDERS = {
    'NhaHatLon': lambda k, p: __import__('iconic_nhahatlon').nha_hat_lon(k, p), 'NhaThoLon': lambda k, p: __import__('iconic_nhatholon').nha_tho_lon(k, p),
    'BuuDienHN': lambda k, p: __import__('iconic_buudien').buu_dien(k, p), 'TrangTienPlaza': trang_tien_plaza,
    'UBNDHaNoi': ubnd, 'NganHangNN': ngan_hang, 'BacBoPhu': bac_bo_phu, 'Metropole': lambda k, r: __import__('iconic_metropole').metropole(k, r),
    'ThapHoaPhong': thap_hoa_phong, 'DenBaKieu': den_ba_kieu, 'ToaAnToiCao': toa_an, 'BuuDienLeThach': buu_dien_le_thach,
    'HiltonOpera': lambda k, p: __import__('iconic_hilton').hilton(k, p),                      # 2026-12-29: was a procedural box
    'ToaThuongTham': lambda k, p: __import__('iconic_toathuongtham').toa_thuong_tham(k, p),    # 2026-12-29: old Palais de Justice
}
import iconic_points as IP  # noqa: E402  (round 3: OSM point nodes - statues, tube house, pagoda)
BUILDERS.update(IP.BUILDERS)
BUILDERS.update({n: (lambda n: lambda k, p: __import__('iconic_phocu').BUILDERS[n](k, p))(n)   # 2026-12-29: gallery places, was procedural
                 for n in ('HoaLo', 'RapCongNhan', 'BaoTangPhuNu', 'ChoHangDa', 'NhaHatHongHa', 'NhaThuyTa')})
MULTI = {'Metropole', 'DenBaKieu'}             # builder takes all rings
NODES = sorted(BUILDERS)


def build_all(only=None):
    """Return finished-ready Builders (call B.finish()) for every iconic building with a footprint."""
    R = json.load(open(FOOT, encoding='utf-8'))
    M = mats()
    out = []
    for name in NODES:
        if only and name not in only:
            continue
        rings = ring_of(R, name)
        pt = next((r[0] for r in R[name]['rings'] if len(r) == 1), None)   # OSM point (node) of the item, if any
        if not rings and pt and name in IP.SYNTH:
            rings = [clean(IP.SYNTH[name](pt) + [IP.SYNTH[name](pt)[0]])]
        if not rings:
            print('ICONIC skip (no footprint)', name)
            continue
        o = origin_of(rings)
        B = C.Builder(name, (o[0], o[1], 0.0))
        k = K(B, M)
        k.pt = (pt[0] - o[0], pt[1] - o[1]) if pt else None
        loc = local(rings, o)
        if name in MULTI:
            BUILDERS[name](k, loc)
        else:
            BUILDERS[name](k, max(loc, key=lambda r: len(r)))
        out.append(B)
    return out
