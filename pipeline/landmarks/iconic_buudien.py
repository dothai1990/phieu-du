"""Bưu điện Hà Nội (Hanoi Post Office, 1970s block on Đinh Tiên Hoàng facing the lake, node BuuDienHN), from Commons photos
(2026-12-29).

Run inside Blender: iconic.py BUILDERS['BuuDienHN'] calls buu_dien(k, pts) (lazy import). Refs: data/work/lm_cathedral_1229/README.md.
Photo facts: long off-white block, tall dark ground floor behind square brown-stone columns under a projecting canopy slab, 4
upper floors of strip windows framed by continuous sill bands and vertical fins (egg-crate rhythm, ~3.4 m bays); a central bay
~14 m wide filled with a square white lattice screen over all 4 floors; on the roof a long setback penthouse, a big sign plate on
legs (~31 x 4.2 m; D25: blank plate, no letters) and behind it a slim square clock tower: 4 open legs, wide light-grey frame
head, dark square faces with white numerals + thick white hands (rebuilt 2026-12-29 per Commons 05/27), flagpole, total ~34 m;
antenna masts at both ends. Entrances: steps + two big light pillars under the lattice,
and a double-height portal at the south end (Đinh Lễ corner, verify).
"""
import math

import bl_common as C


def _mats(k):
    M = k.M
    if 'pd_wall' not in M:
        kw = dict(size=256, nsize=256)
        M['pd_wall'] = C.mat('M_PdWall', 'Plaster003', tint=(0.96, 0.93, 0.85), rough=0.92, tile=3.0, **kw)
        M['pd_fin'] = C.mat('M_PdFin', 'Plaster003', tint=(1.03, 1.01, 0.96), rough=0.88, tile=2.0, **kw)
        M['pd_base'] = C.mat('M_PdBaseStone', 'Concrete034', tint=(0.72, 0.60, 0.48), rough=0.8, tile=2.0, **kw)
        M['pd_pillar'] = C.mat('M_PdPillar', 'Concrete034', tint=(1.0, 0.97, 0.92), rough=0.6, tile=2.0, **kw)
        M['pd_plate'] = C.mat('M_PdSignPlate', color=(0.86, 0.87, 0.86), rough=0.5)
        M['pd_clock'] = C.mat('M_PdClockFace', color=(0.03, 0.03, 0.035), rough=0.4)
    return M


_SEG = {'1': 'bc', '2': 'abged', '3': 'abgcd', '6': 'afgedc', '9': 'abcdfg'}


def _bar(k, Fb, u, x0, z0, x1, z1, th, m, d=0.16):
    """Flat quad (a thick line) from (x0,z0) to (x1,z1) on face frame Fb, centred on u."""
    dx, dz = x1 - x0, z1 - z0
    ln = math.hypot(dx, dz) or 1.0
    px, pz = -dz / ln * th / 2, dx / ln * th / 2
    k.panel(m, Fb, u, [(x0 - px, z0 - pz), (x1 - px, z1 - pz), (x1 + px, z1 + pz), (x0 + px, z0 + pz)], d)


def _digit(k, Fb, u, ch, cx, cz, hh, ww, sw, m):
    """Seven-segment numeral (flat quads) centred on (cx, cz): readable bold white digits on the dark face."""
    hx, hz = ww / 2, hh / 2
    seg = {'a': (-hx, hz, hx, hz), 'g': (-hx, 0, hx, 0), 'd': (-hx, -hz, hx, -hz),
           'f': (-hx, 0, -hx, hz), 'b': (hx, 0, hx, hz), 'e': (-hx, -hz, -hx, 0), 'c': (hx, -hz, hx, 0)}
    for sg in _SEG[ch]:
        x0, z0, x1, z1 = seg[sg]
        ex = sw / 2 if sg in 'adg' else 0.0
        ez = 0.0 if sg in 'adg' else sw / 2
        _bar(k, Fb, u, cx + x0 - ex, cz + z0 - ez, cx + x1 + ex, cz + z1 + ez, sw, m)


def _clock_tower(k, F, uc, dT, z0, t, n):
    """Clock tower per photos (Commons 05/27): square light-grey frame head with a dark face, white bar markers + bold numerals
    12/3/6/9 and thick white hands, standing on 4 slim open legs (ring beams) above the roof penthouse."""
    import iconic as I
    from iconic_nhatholon import faces
    M, B = k.M, k.B
    if 'pd_frame' not in M:
        M['pd_frame'] = C.mat('M_PdClockFrame', color=(0.50, 0.52, 0.52), rough=0.6)
    fr, iron, wh = M['pd_frame'], M['iron'], M['clock']
    LEG, HEAD = 6.4, 4.6
    zh = z0 + LEG                                     # head bottom
    for sx in (-1, 1):
        for sy in (-1, 1):
            k.obox(fr, F, uc + sx * 1.55, dT + sy * 1.55, z0, 0.55, 0.55, LEG, sides_only=True)
    for zb in (z0 + 2.2, zh - 0.5):                   # ring beams between the legs
        for s in (-1, 1):
            k.obox(fr, F, uc, dT + s * 1.55, zb, 3.6, 0.3, 0.35)
            k.obox(fr, F, uc + s * 1.55, dT, zb, 0.3, 3.6, 0.35)
    k.obox(fr, F, uc, dT, zh, HEAD, HEAD, HEAD)       # head block
    k.obox(fr, F, uc, dT, zh + HEAD, 2.6, 2.6, 0.9)   # louvred cap
    c = I.P(F, uc, 0, dT)
    B.cyl(iron, (c[0], c[1], zh + HEAD + 0.9), 0.07, 0.04, 5.5, seg=5)
    zc = zh + HEAD / 2
    hu = HEAD / 2
    for Fb in faces(c, t, n, hu, hu):
        k.panel(M['pd_clock'], Fb, hu, I.arch(HEAD - 1.0, HEAD - 1.0, zc - (HEAD - 1.0) / 2, 'rect'), 0.12)
        for s in (-1, 1):                              # proud grey rim around the dark face
            k.obox(fr, Fb, hu + s * (HEAD / 2 - 0.25), 0.15, zc - HEAD / 2, 0.5, 0.3, HEAD)
            k.obox(fr, Fb, hu, 0.15, zc + s * (HEAD / 2 - 0.25) - 0.25, HEAD, 0.3, 0.5)
        for i in range(12):                            # hour markers; the four numerals below replace 12/3/6/9
            if i % 3 == 0:
                continue
            a = math.pi / 2 - 2 * math.pi * i / 12
            x, z = 1.45 * math.cos(a), zc + 1.45 * math.sin(a)
            _bar(k, Fb, hu, x - 0.2 * math.cos(a), z - 0.2 * math.sin(a), x + 0.2 * math.cos(a), z + 0.2 * math.sin(a), 0.16, wh, 0.16)
        _digit(k, Fb, hu, '1', -0.33, zc + 1.2, 0.8, 0.46, 0.15, wh)
        _digit(k, Fb, hu, '2', 0.33, zc + 1.2, 0.8, 0.46, 0.15, wh)
        _digit(k, Fb, hu, '3', 1.2, zc, 0.8, 0.46, 0.15, wh)
        _digit(k, Fb, hu, '6', 0.0, zc - 1.2, 0.8, 0.46, 0.15, wh)
        _digit(k, Fb, hu, '9', -1.2, zc, 0.8, 0.46, 0.15, wh)
        # hands at about ten past ten: hour hand to 10, minute hand to 2
        for ang, ln, th in ((math.radians(150), 0.8, 0.2), (math.radians(30), 1.05, 0.14)):
            _bar(k, Fb, hu, 0, zc, ln * math.cos(ang), zc + ln * math.sin(ang), th, wh, 0.2)
        k.panel(wh, Fb, hu, [(0.16 * math.cos(q * math.pi / 4), zc + 0.16 * math.sin(q * math.pi / 4)) for q in range(8)], 0.23)


def buu_dien(k, pts):
    import iconic as I
    M = _mats(k)
    B = k.B
    wall, fin, base, glass, iron = M['pd_wall'], M['pd_fin'], M['pd_base'], M['glass'], M['iron']
    GH, FH, NF = 5.0, 3.6, 4
    H = GH + FH * NF                                  # 19.4 m roof
    F = I.front_edge(pts, (-1.0, 0.0))               # the long lake front (west)
    L, t, n = F[3], F[1], F[2]
    uc, LW = L / 2, 14.0                             # lattice bay centred on the front

    B.prism(wall, pts, 0, H, bottom=False, top=False)
    B.prism(base, I.offset(pts, 0.08), -0.3, 0.5, bottom=False)
    B.prism(M['flat'], pts, H, H + 0.05, bottom=False, sides=False)
    for E in I.edges(pts, 0.5):                       # solid parapet + coping
        k.obox(wall, E, E[3] / 2, 0.15, H, E[3] + 0.3, 0.3, 1.0)
        k.obox(fin, E, E[3] / 2, 0.15, H + 1.0, E[3] + 0.5, 0.5, 0.15)
    for E in I.edges(pts, 2.5):
        El = E[3]
        front = abs(E[0][0] - F[0][0]) + abs(E[0][1] - F[0][1]) < 1e-6
        nb = max(1, round(El / 3.4))
        bw = El / nb

        def lat(u):
            return front and abs(u - uc) < LW / 2 + 0.2
        # ground floor: dark glazing between square brown-stone columns, canopy slab above
        for b in range(nb):
            k.panel(glass, E, (b + 0.5) * bw, I.arch(bw - 0.9, GH - 1.6, 0.6, 'rect'), 0.02)
        for b in range(nb + 1):
            k.obox(base, E, min(max(b * bw, 0.4), El - 0.4), 0.4, 0, 0.75, 0.8, GH - 0.4, sides_only=True)
        k.obox(fin, E, El / 2, 0.7 if front else 0.45, GH - 0.45, El, 1.4 if front else 0.9, 0.45)
        # upper floors: strip windows, sill bands, vertical fins (skipped across the lattice bay)
        for f in range(NF):
            z = GH + f * FH
            for b in range(nb):
                u = (b + 0.5) * bw
                if not lat(u):
                    k.panel(glass, E, u, I.arch(bw - 0.9, FH * 0.56, z + FH * 0.26, 'rect'), 0.02)
            k.obox(fin, E, El / 2, 0.22, z + 0.6, El, 0.44, 0.2)
        for b in range(nb + 1):
            u = min(max(b * bw, 0.2), El - 0.2)
            if not lat(u):
                k.obox(fin, E, u, 0.3, GH, 0.3, 0.6, FH * NF - 0.2, sides_only=True)
    # central lattice screen (claustra): dark backing + white square grid
    zt = H - 0.4
    k.panel(glass, F, uc, I.arch(LW, zt - GH, GH, 'rect'), 0.03)
    nv = int(LW / 1.0)
    for i in range(nv + 1):
        k.obox(fin, F, uc - LW / 2 + i * LW / nv, 0.25, GH, 0.2, 0.5, zt - GH, sides_only=True)
    nh = int((zt - GH) / 1.0)
    for j in range(nh + 1):
        k.obox(fin, F, uc, 0.25, GH + j * (zt - GH) / nh - 0.08, LW, 0.5, 0.16)
    for s in (-1, 1):                                 # thick frame posts of the lattice bay
        k.obox(fin, F, uc + s * (LW / 2 + 0.4), 0.4, GH, 0.8, 0.8, zt - GH)
    # main entrance under the lattice: two big light pillars, steps
    for s in (-1, 1):
        k.obox(M['pd_pillar'], F, uc + s * 3.2, 1.6, 0, 1.1, 1.1, GH)
    I.stairs(k, F, uc, 0.0, 9.0, 4)
    # south-end double-height portal (Đinh Lễ corner)
    us = L - 6.0
    for s in (-1, 1):
        k.obox(M['pd_pillar'], F, us + s * 3.0, 1.0, 0, 1.2, 1.2, GH + FH)
    k.obox(fin, F, us, 1.0, GH + FH, 7.4, 1.6, 0.5)
    k.panel(glass, F, us, I.arch(4.8, GH + FH - 1.0, 0.3, 'rect'), 0.05)
    I.stairs(k, F, us, 0.0, 6.0, 3)
    # roof: setback penthouse, sign plate on legs (blank, D25), clock tower, antenna masts
    PH = 2.4                                          # low setback penthouse behind the sign (thin sign on legs stays visible)
    k.obox(wall, F, uc, -9.0, H, 30.0, 8.0, PH)
    k.panel(glass, F, uc, I.arch(28.0, 1.0, H + 0.9, 'rect'), -5.0 + 0.02)
    k.obox(iron, F, uc, -1.75, H + 1.5, 31.4, 0.2, 4.4)
    k.obox(M['pd_plate'], F, uc, -1.55, H + 1.6, 31.0, 0.2, 4.2)
    for i in range(6):
        k.obox(iron, F, uc - 15.0 + i * 6.0, -1.8, H, 0.2, 0.2, 1.6)
    _clock_tower(k, F, uc, -6.5, H + PH, t, n)
    for u in (6.0, L - 6.0):
        p = I.P(F, u, H, -4.0)
        B.cyl(iron, p, 0.09, 0.04, 6.0, seg=5)
