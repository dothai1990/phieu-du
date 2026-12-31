"""Nhà thờ Lớn Hà Nội (St. Joseph's Cathedral, node NhaThoLon), modelled from Commons photos (2026-12-29).

Run inside Blender: iconic.py BUILDERS['NhaThoLon'] calls nha_tho_lon(k, pts) (lazy import, no cycle). Uses the facade kit of
iconic.py (K.window/obox/panel, axis_frame, rose_window). Refs + measurements: data/work/lm_cathedral_1229/README.md.
Photo facts: facade ~21 m wide = 3 equal bays (two square towers + centre); towers 31.5 m, FLAT tops with an open-arcade parapet
and four corner pinnacles (no spires); 3 lancet stages per tower face (2 lancets each), tall louvred belfry lancets; centre: steep
gable 17.3-22.2 m with a cross, clock at ~19.4 m inside the gable, statue niche, small rose window at ~11.9 m, deep pointed portal
with a gablet; side portals in the towers. Mid-grey stone with dark rain streaks + lighter patches (geometry overlays in 3 stone
tints: glTF export here has no vertex colours). Nave sides lighter grey plaster with stone-framed lancets and buttresses; roofs
red-brown tile (OSM roof:colour #B28174); apse = half-octagon.
"""
import math
import random

import bl_common as C


def _mats(k):
    M = k.M
    if 'ntl_stone' not in M:
        kw = dict(size=256, nsize=256)
        M['ntl_stone'] = C.mat('M_NtlStone', 'Concrete034', tint=(0.55, 0.51, 0.46), rough=0.95, tile=2.0, **kw)
        M['ntl_dark'] = C.mat('M_NtlStoneStreak', 'Concrete034', tint=(0.20, 0.19, 0.18), rough=0.97, tile=2.0, **kw)
        M['ntl_mid'] = C.mat('M_NtlStoneSoot', 'Concrete034', tint=(0.36, 0.34, 0.31), rough=0.96, tile=2.0, **kw)
        M['ntl_light'] = C.mat('M_NtlStoneLight', 'Concrete034', tint=(0.76, 0.72, 0.65), rough=0.95, tile=2.0, **kw)
        M['ntl_side'] = C.mat('M_NtlSidePlaster', 'Plaster003', tint=(0.80, 0.79, 0.76), rough=0.95, tile=3.0, **kw)
        M['ntl_door'] = C.mat('M_NtlDoor', 'Planks012', tint=(0.30, 0.22, 0.17), rough=0.7, tile=1.0, **kw)
    return M


def faces(c, t, n, hu, hd):
    """4 outward edge frames (a, t, n, L) of a box centred at c (front = +n, then right, back, left)."""
    def fr(a, tt, L):
        return (a, tt, (tt[1], -tt[0]), L)
    return [fr((c[0] + n[0] * hd - t[0] * hu, c[1] + n[1] * hd - t[1] * hu), t, 2 * hu),
            fr((c[0] + t[0] * hu + n[0] * hd, c[1] + t[1] * hu + n[1] * hd), (-n[0], -n[1]), 2 * hd),
            fr((c[0] - n[0] * hd + t[0] * hu, c[1] - n[1] * hd + t[1] * hu), (-t[0], -t[1]), 2 * hu),
            fr((c[0] - t[0] * hu - n[0] * hd, c[1] - t[1] * hu - n[1] * hd), n, 2 * hd)]


def gablet(k, m, F, u, z0, w, h, d):
    """Triangular gable (wimperg) over a portal: front triangle at depth d + two slanted top faces back to the wall."""
    I = k.I
    a, b, c = I.P(F, u - w / 2, z0, d), I.P(F, u + w / 2, z0, d), I.P(F, u, z0 + h, d)
    n = F[2]
    k.B.oriented(m, [a, b, c], (n[0], n[1], 0))
    for p, s in ((a, -1), (b, 1)):
        k.B.oriented(m, [p, c, I.P(F, u, z0 + h, 0), I.P(F, u + s * w / 2, z0, 0)], (F[1][0] * s, F[1][1] * s, 1.0))


def streak(k, m, F, u, ztop, length, w, d=0.008, rng=None):
    """Rain streak: ragged 3-segment strip just in front of the wall plane (d < window glass 0.015, so it runs behind windows),
    wide under the ledge, thinning and wandering downwards."""
    I = k.I
    n = F[2]
    rng = rng or random.Random(0)
    zs = [ztop, ztop - length * rng.uniform(0.2, 0.35), ztop - length * rng.uniform(0.55, 0.75), ztop - length]
    ws = [w, w * rng.uniform(0.6, 0.9), w * rng.uniform(0.35, 0.6), w * 0.12]
    us = [u, u + rng.uniform(-0.08, 0.08), u + rng.uniform(-0.12, 0.12), u + rng.uniform(-0.15, 0.15)]
    for i in range(3):
        k.B.oriented(m, [I.P(F, us[i] - ws[i] / 2, zs[i], d), I.P(F, us[i] + ws[i] / 2, zs[i], d),
                         I.P(F, us[i + 1] + ws[i + 1] / 2, zs[i + 1], d), I.P(F, us[i + 1] - ws[i + 1] / 2, zs[i + 1], d)], (n[0], n[1], 0))


def nha_tho_lon(k, pts):
    import iconic as I
    k.I = I
    M = _mats(k)
    B = k.B
    st, dk, mid, lt, side, door = M['ntl_stone'], M['ntl_dark'], M['ntl_mid'], M['ntl_light'], M['ntl_side'], M['ntl_door']
    roof = M['roof']
    rng = random.Random(1229)
    sills = []                                      # (frame, u, z, w): rain streaks go under these

    def win(Fx, u, z0, w, h, m=st, **kw):
        k.window(Fx, u, z0, w, h, 'pointed', m, **kw)
        sills.append((Fx, u, z0 - 0.2, w))

    F = I.axis_frame(pts, (1.0, -0.1))              # facade faces ENE (Nhà Chung square); body runs to -n (apse at the back)
    _, _, d0, _ = I.extent(pts, F)
    L, t, n = F[3], F[1], F[2]
    uc, depth = L / 2, -d0
    W = min(L, 21.0)
    tw = W / 3.0                                    # photo: towers and centre bay equally wide
    TD = 7.0                                        # tower depth
    AH, CH, RIDGE = 10.0, 16.5, 21.5               # aisle wall, clerestory, nave ridge
    TH = 30.0                                       # tower body (parapet to 31.5, pinnacles above)

    # ---- aisles: footprint walls in light plaster, stone-framed lancets + buttresses (not on the front edge)
    B.prism(side, pts, 0, AH, bottom=False, top=False)
    B.prism(dk, I.offset(pts, 0.1), -0.3, 0.9, bottom=False)            # dark damp plinth
    B.prism(st, I.offset(pts, 0.25), AH - 0.4, AH + 0.05)
    B.prism(roof, pts, AH + 0.05, AH + 0.1, bottom=False, sides=False)
    for E in I.edges(pts, 2.0):
        if E[2][0] * n[0] + E[2][1] * n[1] > 0.85:
            continue
        nb = max(1, int(E[3] / 4.6))
        for b in range(nb):
            u = (b + 0.5) * E[3] / nb
            p = I.P(E, u, 0, 0)
            if (p[0] - F[0][0]) * n[0] + (p[1] - F[0][1]) * n[1] > -TD - 0.8:
                continue                            # inside the tower block
            win(E, u, 2.2, 1.5, 4.2)
        for b in range(1, nb):
            u = b * E[3] / nb
            k.obox(st, E, u, 0.5, 0, 0.9, 1.0, 6.5)
            k.obox(st, E, u, 0.35, 6.5, 0.75, 0.7, 3.2)
    # ---- lean-to aisle roofs along the straight part, clerestory, nave roof, half-octagon apse
    dA, dB = -TD + 0.3, -(depth - 10.0)
    nw = 11.0
    for s in (-1, 1):
        ui, uo = uc + s * nw / 2, uc + s * (W / 2 + 0.3)
        q = [I.P(F, uo, AH + 0.1, dA), I.P(F, ui, CH - 3.6, dA), I.P(F, ui, CH - 3.6, dB), I.P(F, uo, AH + 0.1, dB)]
        B.oriented(roof, q, (t[0] * s, t[1] * s, 1.0))
    k.obox(side, F, uc, (dA + dB) / 2, AH, nw, dA - dB, CH - AH)
    cc = I.P(F, uc, 0, (dA + dB) / 2)
    for Fs in faces(cc, t, n, nw / 2, (dA - dB) / 2)[1::2]:            # the two long sides
        nb = int(Fs[3] / 4.6)
        for b in range(nb):
            win(Fs, (b + 0.5) * Fs[3] / nb, AH + 2.6, 1.2, 2.2)
        for b in range(1, nb):
            k.obox(st, Fs, b * Fs[3] / nb, 0.3, AH, 0.6, 0.6, CH - AH - 0.2, sides_only=True)
    ov = 0.6
    for s in (-1, 1):
        B.oriented(roof, [I.P(F, uc + s * (nw / 2 + ov), CH, dA), I.P(F, uc, RIDGE, dA), I.P(F, uc, RIDGE, dB),
                          I.P(F, uc + s * (nw / 2 + ov), CH, dB)], (t[0] * s, t[1] * s, 1.0))
    r = nw / 2
    apse = [I.P(F, uc + r * math.cos(a), 0, dB - r * math.sin(a))[:2] for a in [math.pi * i / 4 for i in range(5)]]
    B.prism(side, C.ccw(apse), AH, CH, bottom=False, top=False)
    ro = [I.P(F, uc + (r + ov) * math.cos(a), CH, dB - (r + ov) * math.sin(a)) for a in [math.pi * i / 4 for i in range(5)]]
    top = I.P(F, uc, RIDGE, dB)
    for i in range(4):
        B.oriented(roof, [ro[i], ro[i + 1], top], (ro[i][0] + ro[i + 1][0] - 2 * top[0], ro[i][1] + ro[i + 1][1] - 2 * top[1], 2.0))

    # ---- centre bay: wall to 17.3 m, steep gable to 22.2 m, cross
    wc = W - 2 * tw
    GE, GA = 17.3, 22.2
    k.obox(st, F, uc, -TD / 2, 0, wc + 0.2, TD, GE)
    for dd, sgn in ((0.0, 1), (-TD, -1)):
        B.oriented(st, [I.P(F, uc - wc / 2, GE, dd), I.P(F, uc + wc / 2, GE, dd), I.P(F, uc, GA, dd)], (n[0] * sgn, n[1] * sgn, 0))
    for s in (-1, 1):
        B.oriented(st, [I.P(F, uc + s * wc / 2, GE, 0.0), I.P(F, uc, GA, 0.0), I.P(F, uc, GA, -TD), I.P(F, uc + s * wc / 2, GE, -TD)],
                   (t[0] * s, t[1] * s, 1.0))
    cx = I.P(F, uc, GA - 0.2, 0.15)
    B.cyl(st, cx, 0.17, 0.17, 3.8, seg=4)                                # cross
    k.obox(st, F, uc, 0.15, GA + 2.3, 1.7, 0.32, 0.32)
    for s in (-1, 1):                                                    # gable-foot pinnacles
        p = I.P(F, uc + s * (wc / 2 - 0.3), GE, 0.2)
        B.cyl(st, p, 0.35, 0.0, 2.6, seg=4)
    Ff = (I.P(F, uc, 0, 0)[:2], t, n, 1.0)                               # centre facade frame, u = 0 at the axis
    k.panel(M['clock'], Ff, 0, [(0.85 * math.cos(2 * math.pi * i / 20), 19.4 + 0.85 * math.sin(2 * math.pi * i / 20)) for i in range(20)], 0.06)
    k.obox(M['iron'], Ff, 0, 0.09, 19.35, 0.08, 0.03, 0.62)             # hands, no numerals (D25)
    k.obox(M['iron'], Ff, 0.22, 0.09, 19.35, 0.45, 0.03, 0.08)
    win(Ff, 0, 14.0, 0.95, 1.7)                                          # statue niche
    for s in (-1, 1):
        win(Ff, s * 1.6, 13.6, 0.55, 2.0)
    I.rose_window(k, Ff, 11.9, 1.35, st)
    for i in range(5):                                                   # blind gallery above the portal
        win(Ff, (i - 2) * 1.2, 8.5, 0.55, 0.55)
    k.obox(st, Ff, 0, 0.15, 8.15, wc, 0.3, 0.25)
    k.window(Ff, 0, 0.3, 4.0, 4.0, 'pointed', st, frame=0.3, relief=0.42)     # deep portal: outer order
    k.window(Ff, 0, 0.3, 3.2, 4.2, 'pointed', st, frame=0.3, relief=0.22)
    k.panel(door, Ff, 0, I.arch(3.0, 4.2, 0.3, 'pointed'), 0.03)
    gablet(k, st, Ff, 0, 6.9, 5.0, 2.6, 0.5)
    I.stairs(k, F, uc, 0.0, W * 0.85, 4)

    # ---- twin towers
    for s in (-1, 1):
        uT = uc + s * (W / 2 - tw / 2)
        c = I.P(F, uT, 0, -TD / 2)
        k.obox(st, F, uT, -TD / 2, 0, tw, TD, TH)
        FB = faces(c, t, n, tw / 2, TD / 2)
        ring = C.ccw([fb[0] for fb in FB])
        B.prism(dk, I.offset(ring, 0.04), 0, 1.4, bottom=False, top=False)          # grime at the foot
        for z in (8.2, 14.1, 20.4):
            B.prism(st, I.offset(ring, 0.2), z, z + 0.3)
        B.prism(st, I.offset(ring, 0.35), TH - 0.4, TH)
        for fi, Fb in enumerate(FB):
            inner = (fi == 1 and s < 0) or (fi == 3 and s > 0)
            Lb = Fb[3]
            for zz, h, w in ((8.8, 3.4, 0.95), (14.6, 3.8, 0.95), (21.0, 6.2, 1.25)):
                if (inner and zz < GE) or (fi == 2 and zz < CH):
                    continue
                for du in (-1.45, 1.45):
                    win(Fb, Lb / 2 + du, zz, w, h, relief=0.12)
                    if zz > 20:
                        for j in range(4):                                  # belfry louvres
                            k.obox(dk, Fb, Lb / 2 + du, 0.05, zz + 0.9 + j * 1.25, w, 0.1, 0.12)
            if fi == 0:                                                     # side portal + gablet
                k.window(Fb, Lb / 2, 0.3, 2.2, 3.2, 'pointed', st, frame=0.25, relief=0.22)
                k.panel(door, Fb, Lb / 2, I.arch(2.0, 3.2, 0.3, 'pointed'), 0.03)
                gablet(k, st, Fb, Lb / 2, 5.3, 3.0, 1.8, 0.3)
            if fi in (0, 3 if s < 0 else 1):                                # slim central buttress, outer faces
                k.obox(st, Fb, Lb / 2, 0.25, 6.0 if fi == 0 else 1.0, 0.5, 0.5, TH - (6.0 if fi == 0 else 1.0), sides_only=True)
            # open-arcade parapet
            k.obox(st, Fb, Lb / 2, 0.15, TH, Lb + 0.3, 0.4, 0.25)
            k.obox(st, Fb, Lb / 2, 0.15, TH + 1.2, Lb + 0.3, 0.4, 0.3)
            for b in range(9):
                k.obox(st, Fb, (b + 0.5) * Lb / 9, 0.15, TH + 0.25, 0.22, 0.22, 0.95, sides_only=True)
            # weathering: long rain streaks + lighter patches (photo: black streaks below ledges, pale washed areas)
            for zl in (TH - 0.4, 20.4, 14.1, 8.2):                         # streaks hang from every ledge, longest from the top
                for _ in range(5 if zl > 25 else 3):
                    streak(k, dk, Fb, rng.uniform(0.5, Lb - 0.5), zl, rng.uniform(2.5, 9.0 if zl > 25 else 5.5),
                           rng.uniform(0.18, 0.55), rng=rng)
            for _ in range(2):                                             # broad soot washes under the parapet
                streak(k, mid, Fb, rng.uniform(1.2, Lb - 1.2), TH - 0.4, rng.uniform(5, 10), rng.uniform(1.2, 2.6), d=0.005, rng=rng)
            for _ in range(2):
                u, z, ww, hh = rng.uniform(1, Lb - 1), rng.uniform(3, 26), rng.uniform(0.8, 2.2), rng.uniform(1.2, 3.5)
                k.panel(lt, Fb, u, [(-ww / 2, z), (ww / 2, z), (ww / 2, z + hh), (-ww / 2, z + hh)], 0.004)
        for su in (-1, 1):                                                  # stepped corner buttresses + pyramid pinnacles
            for sd in (-1, 1):
                u, d = uT + su * (tw / 2 + 0.05), -TD / 2 + sd * (TD / 2 + 0.05)
                for z0, z1, sz in ((0, 12, 1.5), (12, 22, 1.3), (22, TH, 1.1)):
                    k.obox(st, F, u, d, z0, sz, sz, z1 - z0)
                p = I.P(F, u, TH, d)
                B.cyl(st, p, 0.6, 0.0, 3.2, seg=4)
                B.cyl(st, I.P(F, u, TH + 3.2, d), 0.06, 0.0, 0.6, seg=4)
        k.obox(M['flat'], F, uT, -TD / 2, TH, tw - 0.4, TD - 0.4, 0.05)
    # streaks under the sills/ledges of every opening
    for Fx, u, z, w in sills:
        if z > 1.5:
            for _ in range(2):
                streak(k, dk, Fx, u + rng.uniform(-0.4, 0.4) * w, z, rng.uniform(1.0, 3.5), w * rng.uniform(0.25, 0.5), rng=rng)
    for zl in (GE, 8.15, 14.0):                                            # centre bay
        for _ in range(4):
            streak(k, dk, Ff, rng.uniform(-wc / 2 + 0.4, wc / 2 - 0.4), zl, rng.uniform(2.0, 6.0), rng.uniform(0.2, 0.5), rng=rng)
    streak(k, mid, Ff, 0, GE, 7.0, wc * 0.8, d=0.005, rng=rng)
    statue_square(k, F, uc)


def statue_square(k, F, uc, d=22.0):
    """Đức Mẹ (Regina Pacis) statue on the square in front of the portal (gallery 01): stepped grey base, tall plinth with a
    cornice, white robed figure with a veil; a low iron rail and four potted bonsai at the corners (2026-12-29)."""
    I, B, M = k.I, k.B, k.M
    if 'ntl_white' not in M:
        M['ntl_white'] = C.mat('M_NtlStatueWhite', color=(0.86, 0.86, 0.84), rough=0.6)
        M['ntl_pot'] = C.mat('M_NtlPot', color=(0.42, 0.36, 0.30), rough=0.8)
    st, wh = M['ntl_light'], M['ntl_white']
    c = I.P(F, uc, 0, d)
    x, y = c[0], c[1]
    rng = __import__('random').Random(1886)
    k.obox(M['ntl_mid'], F, uc, d, 0, 4.2, 4.2, 0.35)
    k.obox(st, F, uc, d, 0.35, 3.0, 3.0, 0.45)
    k.obox(st, F, uc, d, 0.8, 1.7, 1.7, 2.6)
    k.obox(st, F, uc, d, 3.4, 2.1, 2.1, 0.3)
    k.obox(st, F, uc, d, 3.7, 1.3, 1.3, 0.35)
    z = 4.05
    B.cyl(wh, (x, y, z), 0.12, 0.42, 0.3, seg=10)                      # globe / cloud base
    B.cyl(wh, (x, y, z + 0.3), 0.46, 0.30, 1.55, seg=12, cap_bot=False)  # robe
    B.cyl(wh, (x, y, z + 1.85), 0.30, 0.34, 0.35, seg=12, cap_bot=False)  # shoulders + open arms (mantle)
    B.cyl(wh, (x, y, z + 2.2), 0.34, 0.12, 0.18, seg=12, cap_bot=False)
    B.cyl(wh, (x, y, z + 2.32), 0.13, 0.16, 0.3, seg=10)                # veiled head
    for s in (-1, 1):                                                   # arms held low, palms out
        p = I.P(F, uc + s * 0.42, z + 1.95, d)
        B.cyl(wh, (p[0], p[1], z + 1.2), 0.07, 0.11, 0.8, seg=6)
    for su in (-1, 1):                                                  # rail + potted bonsai at the corners
        k.obox(M['iron'], F, uc + su * 3.2, d, 0.0, 0.06, 6.4, 0.7)
        k.obox(M['iron'], F, uc, d + su * 3.2, 0.0, 6.4, 0.06, 0.7)
        for sd in (-1, 1):
            p = I.P(F, uc + su * 2.6, 0, d + sd * 2.6)
            B.cyl(M['ntl_pot'], (p[0], p[1], 0), 0.45, 0.6, 0.7, seg=12)
            B.cyl(I.leaf_mats(k)[1], (p[0], p[1], 0.7), 0.09, 0.05, 0.5, seg=6)
            I.leaf_clump(k, (p[0], p[1], 1.25), 0.62, 0.55, 46, 0.34, rng)    # leaf-card shrub (flat cones read as green gems)
