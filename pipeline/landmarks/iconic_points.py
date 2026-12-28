"""Hand models for inventory items that OSM maps as POINTS (round 3, 2026-12-25): Lý Thái Tổ statue, Lê Thái Tổ monument,
Nhà 48 Hàng Ngang, Chùa Lý Triều Quốc Sư. Imported by iconic.py (BUILDERS); run inside Blender.

A point has no footprint. Where the city already draws an OSM way on that spot (statue plinth w704153598, tube-house lot
w1510707032) the way is in the inventory (zone.py drops it) and is used as footprint. Otherwise SYNTH makes a plausible
footprint from photos + OSM context (docs/research/landmarks.md "Vòng 3"). Builders get (k, pts) like iconic.py;
k.pt = the OSM point in local coords. Local frame (frame()): x along the front, +y = front direction, z up.
Refs: data/raw/landmarks/refs/iconic/<Node>*.jpg (refs.json). No readable text anywhere (D25).
"""
import math
import os
import sys

from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bl_common as C  # noqa: E402
import geom2d as G  # noqa: E402

# front directions (x east, y north); verify = guessed from the map, not seen on a photo
FRONT = {
    'LyThaiToStatue': (-1.0, 0.0),        # faces the lake (west) - verify
    'LeThaiToMonument': (1.0, 0.0),       # faces the lake (east) - verify
    'ChuaLyTrieu': (0.92, 0.39),          # gate on phố Lý Quốc Sư, centreline 11.8 m ENE of the point (OSM highways)
}


def _rect(c, n, u0, u1, d0, d1):
    t = (n[1], -n[0])
    return [(c[0] + t[0] * u + n[0] * d, c[1] + t[1] * u + n[1] * d) for u, d in ((u0, d0), (u1, d0), (u1, d1), (u0, d1))]


# synthetic footprints (world x, y) for points with no OSM way: (point) -> ring
SYNTH = {
    # terrace 7 x 7 m, shifted 2 m east so it clears Đình Nam Hương (w701882971, 4 m west of the point)
    'LeThaiToMonument': lambda p: _rect((p[0] + 2.0, p[1]), FRONT['LeThaiToMonument'], -3.5, 3.5, -3.5, 3.5),
    # gate on the street side (+6 m) + courtyard + main hall (to -8.5 m); clear of w1355430144 (NW)
    'ChuaLyTrieu': lambda p: _rect(p, FRONT['ChuaLyTrieu'], -5.5, 5.5, -8.5, 6.8),
}


def mats(M):
    M['bronze'] = C.mat('M_IcoBronze', color=(0.24, 0.165, 0.09), rough=0.42, metal=0.9)
    M['bronze_d'] = C.mat('M_IcoBronzeDark', color=(0.15, 0.105, 0.065), rough=0.5, metal=0.65)
    M['dark'] = C.mat('M_Dark', color=(0.02, 0.018, 0.016), rough=1.0)
    M['tile_moss'] = C.mat('M_IcoTileMoss', 'RoofingTiles006', tint=(0.44, 0.38, 0.26), rough=0.85, tile=1.4, size=256, nsize=256)
    M['paving'] = C.mat('M_Paving', 'PavingStones092', tint=(0.6, 0.6, 0.6), rough=0.9, tile=2.0, size=512, nsize=256)
    return M


def frame(c, n):
    t = (n[1], -n[0])
    return Matrix.Translation((c[0], c[1], 0.0)) @ Matrix.Rotation(math.atan2(t[1], t[0]), 4, 'Z')


def limb(B, m, Mx, p0, p1, r0, r1, seg=8):
    d = Vector(p1) - Vector(p0)
    q = Vector((0, 0, 1)).rotation_difference(d.normalized())
    B.cyl(m, (0, 0, 0), r0, r1, d.length, seg=seg, M=Mx @ Matrix.Translation(p0) @ q.to_matrix().to_4x4())


def figure(B, m, Mx, z0, h, pose):
    """Standing robed figure facing +y, feet at z0, height h. Design units: a 6.45 m statue (8 heads).
    pose 'scroll': right hand raised palm out, scroll in the left arm, flat-board crown (Lý Thái Tổ, photos).
    pose 'sword': both hands on a sword planted in front, winged hat (Lê Thái Tổ, verify)."""
    s = h / 6.45
    M = Mx @ Matrix.Translation((0, 0, z0)) @ Matrix.Scale(s, 4)
    cyl = lambda base, r0, r1, hh, rz=None, seg=14: B.cyl(m, base, r0, r1, hh, seg=seg, M=M, rz=rz)  # noqa: E731
    cyl((0, 0, 0), 1.05, 0.98, 0.25, (1, 0.8))                 # hem
    cyl((0, 0, 0.25), 0.98, 0.66, 3.05, (1, 0.78))             # robe skirt
    B.box(m, (0, 0.52, 1.9), (0.42, 0.1, 2.7), M=M)              # front sash panel
    cyl((0, 0, 3.3), 0.70, 0.70, 0.22, (1, 0.8))               # belt
    cyl((0, 0, 3.52), 0.66, 0.78, 1.38, (1, 0.66))             # torso
    cyl((0, 0, 4.9), 0.78, 0.42, 0.36, (1, 0.7))               # shoulders
    cyl((0, 0, 5.26), 0.2, 0.2, 0.18, seg=8)                   # neck
    cyl((0, 0.02, 5.4), 0.27, 0.33, 0.32, seg=10)              # head
    cyl((0, 0.02, 5.72), 0.33, 0.29, 0.3, seg=10)
    cyl((0, 0.2, 5.12), 0.13, 0.22, 0.34, seg=8)               # beard
    if pose == 'scroll':
        cyl((0, 0, 6.0), 0.34, 0.37, 0.34, seg=10)             # crown
        B.box(m, (0, 0.05, 6.38), (0.95, 0.62, 0.06), M=M)       # flat board (mũ bình thiên)
        limb(B, m, M, (0.70, 0, 4.95), (0.95, 0.35, 4.15), 0.30, 0.26)      # right upper arm
        limb(B, m, M, (0.95, 0.35, 4.15), (0.78, 0.78, 5.05), 0.25, 0.2)    # forearm raised
        limb(B, m, M, (0.95, 0.32, 4.2), (1.0, 0.3, 3.3), 0.26, 0.48, 10)   # hanging sleeve
        limb(B, m, M, (0.77, 0.80, 5.0), (0.76, 0.84, 5.45), 0.11, 0.09, 6)  # open hand
        limb(B, m, M, (-0.70, 0, 4.95), (-0.86, 0.25, 4.1), 0.30, 0.26)     # left upper arm
        limb(B, m, M, (-0.86, 0.25, 4.1), (-0.38, 0.62, 4.25), 0.25, 0.2)   # forearm across the chest
        limb(B, m, M, (-0.86, 0.22, 4.15), (-0.98, 0.2, 3.2), 0.26, 0.5, 10)  # hanging sleeve
        limb(B, m, M, (-0.45, 0.68, 3.8), (-0.6, 0.78, 4.95), 0.1, 0.1, 8)   # rolled scroll
    else:
        cyl((0, 0, 6.0), 0.34, 0.30, 0.42, seg=10)             # hat
        for sx in (-1, 1):                                       # side wings of the hat
            B.box(m, (sx * 0.52, -0.1, 6.25), (0.55, 0.05, 0.22), M=M)
        for sx in (-1, 1):
            limb(B, m, M, (sx * 0.70, 0, 4.95), (sx * 0.8, 0.35, 4.1), 0.30, 0.26)
            limb(B, m, M, (sx * 0.8, 0.35, 4.1), (sx * 0.12, 0.78, 3.75), 0.25, 0.2)
            limb(B, m, M, (sx * 0.8, 0.33, 4.15), (sx * 0.95, 0.3, 3.0), 0.26, 0.48, 10)
        B.box(m, (0, 0.86, 3.85), (0.16, 0.16, 0.42), M=M)       # hilt in both hands
        B.box(m, (0, 0.86, 3.6), (0.6, 0.12, 0.08), M=M)         # guard
        B.box(m, (0, 0.9, 1.9), (0.13, 0.04, 3.3), M=M)          # blade down to the plinth


def balustrade(k, Mx, half, z, h, m, gap=1.6, post=1.8):
    """Low square balustrade around a platform (half = half side), open in the middle of the front (+y) side."""
    B = k.B
    for side in range(4):
        R = Mx @ Matrix.Rotation(side * math.pi / 2, 4, 'Z')
        spans = [(-half, -gap), (gap, half)] if side == 0 else [(-half, half)]
        for a, b in spans:
            B.box(m, ((a + b) / 2, half, z + h - 0.06), (b - a, 0.22, 0.12), M=R)
            B.box(m, ((a + b) / 2, half, z + 0.08), (b - a, 0.26, 0.16), M=R)
            n = max(1, int((b - a) / post))
            for i in range(n + 1):
                B.box(m, (a + (b - a) * i / n, half, z + h / 2), (0.24, 0.24, h), M=R)


# ------------------------------------------------------------------ builders
def ly_thai_to(k, pts):
    """Photos LyThaiToStatue*.jpg (Commons CC BY-SA 4.0 / CC BY-SA 2.0 / CC BY 2.0): bronze king, right hand raised, scroll in
    the left arm, flat-board crown; tall dark-bronze block on a stepped base (OSM w704153598 = 5.5 m square, height 3.3);
    paved platform with a low white stone balustrade. Statue 10.1 m incl. plinth (OSM height tag)."""
    M = mats(k.M)
    B = k.B
    cc, t, n, L, W = G.obb(pts)
    f = FRONT['LyThaiToStatue']
    ax = max([t, n, (-t[0], -t[1]), (-n[0], -n[1])], key=lambda a: a[0] * f[0] + a[1] * f[1])
    Mx = frame(cc, ax)
    side = max(L, W)
    B.frustum(M['stone'], (0, 0, -0.3), 12.0, 12.0, 12.0, 12.0, 0.5, M=Mx)          # platform
    balustrade(k, Mx, 5.9, 0.2, 0.75, M['white'])
    z = 0.2
    for w, h in ((side, 0.35), (side - 0.5, 0.35), (side - 1.1, 0.3)):             # stepped base
        B.frustum(M['bronze_d'], (0, 0, z), w, w, w, w, h, M=Mx)
        z += h
    B.frustum(M['bronze_d'], (0, 0, z), 3.6, 3.2, 3.45, 3.05, 2.1, M=Mx)            # block
    z += 2.1
    B.frustum(M['bronze_d'], (0, 0, z), 3.9, 3.5, 3.9, 3.5, 0.2, M=Mx)              # cornice
    z += 0.2
    B.frustum(M['bronze'], (0, 0, z), 2.4, 2.1, 2.3, 2.0, 0.15, M=Mx)               # foot slab
    B.box(M['bronze'], (0, 1.62, z - 1.25), (1.5, 0.05, 0.6), M=Mx)                  # blank name plate (D25)
    figure(B, M['bronze'], Mx, z + 0.15, 6.4, 'scroll')


def le_thai_to(k, pts):
    """No free photo found (verify all): bronze king leaning on a sword, on a light stone plinth, raised terrace with steps
    facing the lake. OSM: steps ways around the point, Đình Nam Hương 4 m west."""
    M = mats(k.M)
    B = k.B
    c = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
    Mx = frame(c, FRONT['LeThaiToMonument'])
    B.frustum(M['stone'], (0, 0, -0.3), 7.0, 7.0, 7.0, 7.0, 1.2, M=Mx)               # terrace (top 0.9)
    for i in range(3):                                                               # front steps
        B.box(M['stone'], (0, 3.5 + 0.35 * (i + 0.5), 0.15 * (5 - 2 * i) - 0.15), (2.8, 0.36, 0.3 * (3 - i)), M=Mx)
    balustrade(k, Mx, 3.35, 0.9, 0.6, M['white'], gap=1.5)
    z = 0.9
    for w, h in ((2.6, 0.3), (2.3, 0.25)):
        B.frustum(M['stone'], (0, 0, z), w, w, w, w, h, M=Mx)
        z += h
    B.frustum(M['stone'], (0, 0, z), 1.8, 1.8, 1.7, 1.7, 2.2, M=Mx)
    z += 2.2
    B.frustum(M['stone'], (0, 0, z), 2.1, 2.1, 2.1, 2.1, 0.2, M=Mx)
    z += 0.2
    figure(B, M['bronze'], Mx, z, 3.4, 'sword')


def nha_48_hang_ngang(k, pts):
    """Old-Quarter tube house on OSM lot w1510707032 (~42 x 3.3 m, front on phố Hàng Ngang to the ENE). No free photo found
    (verify): two-storey limewashed front with wooden panel doors, balcony with iron railing, two shuttered windows, cornice
    and small parapet; deep lot = front house, courtyard, middle house, courtyard, rear house, tile roofs."""
    M = mats(k.M)
    B = k.B
    cc, t, n, L, W = G.obb(pts)
    if L < W:
        t, n, L, W = n, t, W, L
    p = k.pt or (cc[0] + t[0], cc[1] + t[1])
    if (p[0] - cc[0]) * t[0] + (p[1] - cc[1]) * t[1] < 0:
        t = (-t[0], -t[1])
    Mx = frame((cc[0] + t[0] * L / 2, cc[1] + t[1] * L / 2), t)                     # origin = middle of the street front
    wall, trim, roof = M['cream'], M['trim'], M['roof']
    sc = L / 42.0
    for y0, y1, H, gable in ((0, 11, 7.6, True), (11, 15, 3.4, False), (15, 27, 7.0, True), (27, 30, 3.4, False), (30, 42, 6.6, True)):
        y0, y1 = y0 * sc, y1 * sc
        d = y1 - y0
        B.frustum(wall, (0, -(y0 + y1) / 2, 0), W, d, W, d, H, M=Mx, cap=not gable)
        if gable:
            B.frustum(roof, (0, -(y0 + y1) / 2, H), W + 0.2, d + 0.5, W + 0.2, 0.25, 1.7, M=Mx)
    w = W
    B.box(M['stone'], (0, 0.2, 0.12), (w, 0.4, 0.24), M=Mx)                         # door step
    B.box(M['shutter_d'], (0, 0.04, 1.6), (w - 0.9, 0.08, 2.7), M=Mx)               # panel doors
    for sx in (-1, 1):
        B.box(trim, (sx * (w / 2 - 0.2), 0.08, 1.8), (0.4, 0.16, 3.6), M=Mx)        # pillars
    B.box(trim, (0, 0.18, 3.72), (w + 0.1, 0.36, 0.26), M=Mx)                       # first-floor cornice
    B.box(trim, (0, 0.38, 3.9), (w - 0.1, 0.76, 0.12), M=Mx)                        # balcony slab
    B.box(M['iron'], (0, 0.74, 4.86), (w - 0.1, 0.05, 0.05), M=Mx)                  # railing
    for i in range(9):
        B.box(M['iron'], (-w / 2 + 0.15 + i * (w - 0.3) / 8, 0.74, 4.4), (0.03, 0.03, 0.92), M=Mx)
    for sx in (-1, 1):                                                               # shuttered windows
        x = sx * w * 0.24
        B.box(M['glass'], (x, 0.03, 5.15), (0.7, 0.06, 1.9), M=Mx)
        B.box(trim, (x, 0.07, 6.2), (0.95, 0.14, 0.18), M=Mx)
        B.box(M['shutter_g'], (x - 0.36, 0.06, 5.15), (0.3, 0.06, 1.9), M=Mx)
        B.box(M['shutter_g'], (x + 0.36, 0.06, 5.15), (0.3, 0.06, 1.9), M=Mx)
    B.box(trim, (0, 0.2, 7.3), (w + 0.2, 0.4, 0.32), M=Mx)                          # top cornice
    B.box(wall, (0, 0.06, 7.9), (w, 0.12, 0.9), M=Mx)                               # parapet
    B.frustum(trim, (0, 0.06, 8.35), w * 0.5, 0.16, 0.3, 0.16, 0.45, M=Mx)          # small pediment


def chua_ly_trieu(k, pts):
    """Photos ChuaLyTrieu*.jpg (Commons CC BY-SA 3.0 / 4.0): yellow three-bay gate (tam quan) on the street with two tall
    pillars topped by lotus finials, arched centre opening, small upper storey with a curled tile roof, yellow walls with tile
    caps; paved courtyard; yellow main hall with red lacquer doors and columns under a dark curled tile roof."""
    M = mats(k.M)
    B = k.B
    p = k.pt or (0.0, 0.0)
    Mx = frame(p, FRONT['ChuaLyTrieu'])
    y, wall, trim, tile = 6.0, M['yellow'], M['trim'], M['tile_moss']
    G0 = Mx @ Matrix.Translation((0, y, 0))
    B.frustum(wall, (0, 0, 0), 3.6, 1.2, 3.6, 1.2, 4.2, M=G0)                       # gate body
    B.box(M['dark'], (0, 0, 1.35), (1.7, 1.3, 2.7), M=G0)                            # opening
    B.cyl(M['dark'], (0, 0.66, 2.7), 0.85, 0.85, 0.02, seg=10, M=G0 @ Matrix.Rotation(-math.pi / 2, 4, 'X'))  # arch head
    B.frustum(trim, (0, 0, 4.0), 3.9, 1.4, 3.9, 1.4, 0.2, M=G0)
    B.frustum(wall, (0, 0, 4.2), 2.6, 1.0, 2.6, 1.0, 1.4, M=G0)                     # upper storey
    B.box(M['red'], (0, 0.52, 4.9), (1.3, 0.05, 0.5), M=G0)                          # blank plaque (D25)
    B.roof(tile, 4.4, 1.9, 0.6, over=0.4, flare=0.25, curl=0.35, ridge=1.4, thick=0.12, M=G0, nx=10, ny=6, z0=4.05)
    B.roof(tile, 3.0, 1.5, 0.9, over=0.4, flare=0.3, curl=0.4, ridge=0.9, thick=0.12, M=G0, nx=10, ny=6, z0=5.6)
    for sx in (-1, 1):
        for x, h in ((2.3, 6.2), (4.3, 4.6)):                                        # pillars + lotus finials
            B.frustum(wall, (sx * x, 0.1, 0), 0.75, 0.75, 0.6, 0.6, h, M=G0)
            B.frustum(trim, (sx * x, 0.1, h), 0.8, 0.8, 0.8, 0.8, 0.18, M=G0)
            B.cyl(trim, (sx * x, 0.1, h + 0.18), 0.22, 0.4, 0.35, seg=8, M=G0)
            B.cyl(trim, (sx * x, 0.1, h + 0.53), 0.4, 0.0, 0.55, seg=8, M=G0)
        B.frustum(wall, (sx * 3.3, 0, 0), 1.6, 0.6, 1.6, 0.6, 3.4, M=G0)            # side bays
        B.box(M['dark'], (sx * 3.3, 0, 1.2), (0.9, 0.7, 1.9), M=G0)
        B.frustum(wall, (sx * 6.0, 0, 0), 2.6, 0.3, 2.6, 0.3, 2.6, M=G0)            # street wall
        B.frustum(tile, (sx * 6.0, 0, 2.6), 2.8, 0.6, 2.8, 0.1, 0.3, M=G0)
    B.box(M['paving'], (0, 2.6, 0.03), (9.0, 6.4, 0.06), M=Mx)                       # courtyard
    B.cyl(M['bronze'], (0, 2.8, 0.06), 0.42, 0.5, 0.75, seg=10, M=Mx)                # incense urn
    B.cyl(M['bronze'], (0, 2.8, 0.81), 0.55, 0.45, 0.12, seg=10, M=Mx)
    H0 = Mx @ Matrix.Translation((0, -4.0, 0))                                      # main hall 9 x 8 m
    B.frustum(M['stone'], (0, 0, -0.2), 9.6, 8.6, 9.6, 8.6, 0.5, M=H0)
    B.frustum(wall, (0, 0, 0.3), 9.0, 7.0, 9.0, 7.0, 3.7, M=H0, cap=False)
    for x in (-2.4, 0.0, 2.4):
        B.box(M['red'], (x, 3.52, 1.6), (1.7, 0.06, 2.6), M=H0)                      # lacquer doors
    for x in (-4.2, -1.5, 1.5, 4.2):
        B.cyl(M['red'], (x, 4.0, 0.3), 0.18, 0.17, 3.7, seg=8, M=H0)                 # porch columns
    B.roof(tile, 9.0, 8.0, 2.8, over=1.0, flare=0.35, curl=0.45, ridge=1.0, thick=0.15, M=H0, nx=14, ny=10, z0=4.0, under=M['red'])
    B.frustum(trim, (0, 0, 6.72), 3.0, 0.35, 3.0, 0.35, 0.45, M=H0)                  # ridge beam
    for sx in (-1, 1):                                                               # curled ridge ends
        limb(B, trim, H0, (sx * 1.4, 0, 6.9), (sx * 2.0, 0, 7.6), 0.16, 0.06, 6)


BUILDERS = {'LyThaiToStatue': ly_thai_to, 'LeThaiToMonument': le_thai_to, 'Nha48HangNgang': nha_48_hang_ngang,
            'ChuaLyTrieu': chua_ly_trieu}
