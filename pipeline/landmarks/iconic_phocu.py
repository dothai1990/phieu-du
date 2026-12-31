"""Gallery places that were only automatic massing (procedural.py) - hand models from the gallery photos (2026-12-29, lm_1229b B).

Run inside Blender: iconic.py BUILDERS[...] calls these (lazy import). Refs: web/assets/places/<id>/, docs/research/landmarks.md
"Nhóm B (2026-12-29)". Front edge per building = the street/lake side seen in the gallery photo (direction vectors below are in
footprint metres: +x east, +y north). D25: no lettering anywhere (sign bands are blank).
- HoaLo        Nhà tù Hỏa Lò: long ochre-yellow 2-storey prison wing, red tile hip roof; on Hỏa Lò street (east) the gate block:
               cream pilasters, rubble-stone panels both sides, round-arched black gate under a dark curved band, cornice + attic.
- RapCongNhan  Rạp Công Nhân (42 Tràng Tiền, faces north): cream 5-storey neo-classical front, central bay with a teal glass wall,
               big semicircular glazed fanlight on top, curved dark-green canopy over the entrance, balustrade roof line.
- BaoTangPhuNu Bảo tàng Phụ nữ VN (Lý Thường Kiệt): white modern block, central tower bay with a grid of coloured window panes,
               flat entrance canopy on two columns + wide steps.
- ChoHangDa    Chợ Hàng Da / Hàng Da Galleria (faces east, Đường Thành side): grey concrete + glass mall, big dark cantilevered
               canopy slab, red decorated lower front band (blank), wide steps to the entrance.
- NhaHatHongHa Nhà hát Hồng Hà (Đường Thành, faces west): cream-yellow colonial theatre, arched ground floor, tall arched upper
               windows, pilasters, central bay with segmental pediment + flagpole, balustrade.
- NhaThuyTa    Nhà hàng Thủy Tạ (north-west lake shore, faces the lake east): long curved 2-storey cream-yellow pavilion, arcaded
               ground floor, terrace deck over the water with a railing, low brown tile hip roof.
"""
import math
import random

import bl_common as C


def _mats(k):
    M = k.M
    if 'pc_rubble' not in M:
        kw = dict(size=256, nsize=256)
        M['pc_rubble'] = C.mat('M_PcRubble', 'Concrete034', tint=(0.66, 0.62, 0.55), rough=0.97, tile=1.2, **kw)
        M['pc_rubble_d'] = C.mat('M_PcRubbleDark', 'Concrete034', tint=(0.45, 0.42, 0.38), rough=0.97, tile=1.2, **kw)
        M['pc_band'] = C.mat('M_PcBandBlack', color=(0.035, 0.035, 0.04), rough=0.6)
        M['pc_teal'] = C.mat('M_PcGlassTeal', color=(0.10, 0.28, 0.30), rough=0.15, metal=0.4)
        M['pc_green'] = C.mat('M_PcCanopyGreen', color=(0.06, 0.24, 0.20), rough=0.4, metal=0.3)
        M['pc_conc'] = C.mat('M_PcConcrete', 'Concrete034', tint=(0.80, 0.79, 0.76), rough=0.9, tile=3.0, **kw)
        for nm, col in (('red', (0.62, 0.08, 0.07)), ('yel', (0.85, 0.62, 0.08)), ('blu', (0.08, 0.22, 0.55)),
                        ('grn', (0.12, 0.45, 0.18)), ('pnk', (0.75, 0.25, 0.40))):
            M['pc_' + nm] = C.mat('M_PcPane_' + nm, color=col, rough=0.25, metal=0.1)
    return M


def _I():
    import iconic as I
    return I


def _front(I, F, u, wu, dp):
    """Frame on the face of a block that projects dp in front of edge F, centred at u, width wu (u = 0 at its left end).
    The blocks are oboxes of depth dp + 0.2 centred at dp / 2, so the visible face is at dp + 0.1 (2026-12-29: with the frame at dp
    every panel < 0.1 was buried inside the block: rubble, arch band, teal glass, coloured panes)."""
    return (I.P(F, u - wu / 2, 0, dp + 0.1)[:2], F[1], F[2], wu)


def _rect(lo, hi, z0, z1):
    return [(lo, z0), (hi, z0), (hi, z1), (lo, z1)]


def hoa_lo(k, pts):
    I, M = _I(), _mats(k)
    rng = random.Random(1896)
    H, top = I.facade(k, pts, dict(wall='yellow', floors=[(4.6, 'rect'), (4.0, 'rect')], shutter='shutter_g', bay=4.2, plinth=1.0,
                                   plinth_mat='pc_rubble_d', roof=dict(type='mansard', mat='roof', h=2.6, inset=3.0, dormers=False,
                                                                       flat_top=False)))
    F = I.front_edge(pts, (0.96, -0.28))           # Hỏa Lò street
    u, wu, dp, GH = F[3] / 2, 15.0, 1.0, H + 2.2
    k.obox(M['yellow'], F, u, dp / 2, 0, wu, dp + 0.2, GH)
    G = _front(I, F, u, wu, dp)
    for lo, hi in ((0.9, 5.2), (wu - 5.2, wu - 0.9)):          # rubble-stone panels + a few darker / lighter stones
        k.panel(M['pc_rubble'], G, 0, _rect(lo, hi, 0.3, 6.6), 0.02)
        for _ in range(26):
            w, h = rng.uniform(0.35, 0.8), rng.uniform(0.25, 0.5)
            x, z = rng.uniform(lo + w / 2, hi - w / 2), rng.uniform(0.4 + h / 2, 6.5 - h / 2)
            k.panel(M['pc_rubble_d'] if rng.random() < 0.6 else M['stone'], G, x, _rect(-w / 2, w / 2, z - h / 2, z + h / 2), 0.035)
    for x in (0.45, 5.6, wu - 5.6, wu - 0.45):                 # cream pilasters
        k.obox(M['cream'], G, x, 0.15, 0, 0.9, 0.3, GH - 0.6, sides_only=True)
    k.window(G, wu / 2, 0.25, 3.8, 3.3, 'round', M['pc_band'], frame=0.75, relief=0.18)   # black gate under the curved band
    k.panel(M['pc_band'], G, wu / 2, I.arch(3.8, 3.3, 0.25, 'round'), 0.03)
    k.obox(M['trim'], G, wu / 2, 0.25, 6.7, wu - 0.4, 0.5, 0.35)                       # cornice + attic
    k.obox(M['yellow'], G, wu / 2, 0.15, 7.05, 7.0, 0.3, GH - 7.05 + 0.8)
    k.obox(M['trim'], G, wu / 2, 0.2, GH + 0.8, 7.6, 0.4, 0.3)
    k.obox(M['trim'], F, u, dp / 2, GH - 0.4, wu + 0.4, dp + 0.6, 0.4)


def rap_cong_nhan(k, pts):
    I, M = _I(), _mats(k)
    H, top = I.facade(k, pts, dict(wall='cream', floors=[(5.0, 'arcade'), (3.8, 'rect'), (3.8, 'rect'), (3.8, 'rect'), (3.8, 'rect')],
                                   bay=3.6, plinth=0.5, pilasters=True, roof=dict(type='flat', parapet='balustrade')))
    F = I.front_edge(pts, (0.33, 0.94))            # Tràng Tiền street (north)
    u, wu, dp = F[3] / 2, min(11.0, F[3] * 0.5), 0.8
    k.obox(M['cream'], F, u, dp / 2, 0, wu, dp + 0.2, H + 1.6)
    G = _front(I, F, u, wu, dp)
    k.panel(M['trim'], G, wu / 2, I.arch(wu - 1.2, H - 9.0, 5.4, 'round', n=10), 0.02)      # light frame of the glass bay
    k.panel(M['pc_teal'], G, wu / 2, I.arch(wu - 2.2, H - 9.4, 5.6, 'round', n=10), 0.045)
    R = (wu - 2.2) / 2
    zc = 5.6 + H - 9.4
    k.obox(M['trim'], G, wu / 2, 0.07, zc - 0.12, wu - 2.0, 0.1, 0.24)                      # spring line of the fanlight
    for i in range(1, 6):                                                                  # fanlight radial bars
        a = math.pi * i / 6
        c, s = math.cos(a), math.sin(a)
        p0, p1 = (wu / 2 + 0.6 * c, zc + 0.6 * s), (wu / 2 + c * R, zc + s * R)
        k.panel(M['trim'], G, 0, [(p0[0] - 0.06, p0[1]), (p0[0] + 0.06, p0[1]), (p1[0] + 0.06, p1[1]), (p1[0] - 0.06, p1[1])], 0.06)
    for x in range(1, 4):                                                                  # mullions of the glass wall
        k.obox(M['trim'], G, 1.1 + x * (wu - 2.2) / 4, 0.06, 5.6, 0.12, 0.1, zc - 5.6)
    for zz in (9.4, 13.2):
        k.obox(M['trim'], G, wu / 2, 0.06, zz, wu - 2.2, 0.1, 0.14)
    k.panel(M['pc_band'], G, wu / 2, _rect(-wu / 2 + 1.4, wu / 2 - 1.4, 0.0, 4.2), 0.03)   # dark glazed entrance
    for i in range(5):                                                                     # curved green canopy (arc in section)
        a0 = math.radians(10 + i * 16)
        k.obox(M['pc_green'], G, wu / 2, 0.3 + 2.6 * math.sin(a0), 4.3 + 1.0 * math.cos(a0) - 0.4, wu - 1.0, 0.7, 0.18)
    k.obox(M['trim'], G, wu / 2, 0.2, H + 1.6, wu + 0.4, 0.5, 0.35)


# OSM way 704147279 (building=yes): the L-shaped museum inside the compound way 704147278, Blender metres. The compound
# outline (what iconic_osm.json holds) includes the front courtyard; extruding it gave one huge slab up to the street.
PTN_RING = [(-66.16, -570.01), (-72.33, -590.73), (-93.55, -584.49), (-92.9, -582.33), (-95.8, -581.47), (-105.51, -614.06),
            (-118.11, -610.35), (-113.53, -595.02), (-109.12, -596.32), (-99.57, -564.33), (-97.34, -564.98), (-96.2, -561.17),
            (-93.21, -562.05), (-89.97, -563.0)]


def bao_tang_phu_nu(k, pts):
    """Gallery photo 01 (taken from the courtyard, camera GPS inside it): main front = south face of the north block, set back
    behind the courtyard from Lý Thường Kiệt; flat canopy on 2 round columns over a wide stair, narrow coloured windows in two
    rows, a tall glazed strip each side, red roof behind; the west wing runs along the courtyard with a salmon ground floor."""
    I, M = _I(), _mats(k)
    B = k.B
    if 'pc_salmon' not in M:
        M['pc_salmon'] = C.mat('M_PcSalmon', 'Plaster003', tint=(0.86, 0.52, 0.45), rough=0.9, tile=3.0, size=256, nsize=256)
        M['pc_maroon'] = C.mat('M_PcMaroon', color=(0.16, 0.025, 0.05), rough=0.7)
    body = I.offset(I.clean([(x - B.origin.x, y - B.origin.y) for x, y in PTN_RING]), 0.18)    # 0.18 out: hides the city tile's copy
    H, top = I.facade(k, body, dict(wall='white', floors=[(4.6, 'rect'), (3.6, 'rect'), (3.6, 'rect'), (3.6, 'rect'), (3.6, 'rect')],
                                    bay=3.4, plinth=0.6, roof=dict(type='flat', parapet='solid')))
    F = I.front_edge(body, (-0.29, -0.96))
    wu, dp = F[3] - 3.3, 0.6
    u = F[3] - 0.5 - wu / 2
    k.obox(M['white'], F, u, dp / 2, 0, wu, dp + 0.2, H + 1.2)
    G = _front(I, F, u, wu, dp)
    mid = wu / 2

    def pane(m, x, w, z0, z1, frame=0.12, d=0.02):
        k.panel(M['trim'], G, x, _rect(-w / 2 - frame, w / 2 + frame, z0 - frame, z1 + frame), d)
        k.panel(m, G, x, _rect(-w / 2, w / 2, z0, z1), d + 0.02)

    for x in (1.5, wu - 1.5):                                                       # tall glazed strips
        pane(M['glass'], x, 1.5, 6.4, H - 0.4, frame=0.18)
        k.panel(M['trim'], G, x, _rect(-0.04, 0.04, 6.4, H - 0.4), 0.06)
        z = 7.8
        while z < H - 1.0:
            k.panel(M['trim'], G, x, _rect(-0.75, 0.75, z, z + 0.09), 0.065)
            z += 1.4
    red, yel, blu, grn, pnk = (M['pc_' + n] for n in ('red', 'yel', 'blu', 'grn', 'pnk'))
    for i, m in enumerate((red, pnk, pnk, grn, blu, red)):                          # lower row: 6 single panes
        pane(m, mid - 4.75 + 1.9 * i, 0.7, 8.9, 11.3)
    for g, group in enumerate(((blu, yel, pnk), (pnk, red, yel), (pnk, red, grn))):  # upper row: 3 groups of 3
        for i, m in enumerate(group):
            pane(m, mid + (g - 1) * 3.9 + (i - 1) * 0.85, 0.6, 12.5, 14.8, frame=0.1)
    for g in (-1, 0, 1):                                                            # top floor windows
        pane(M['glass'], mid + g * 3.9, 2.3, 16.9, 18.4)
    for z, hz in ((15.55, 0.2), (16.45, 0.14)):                                     # balustrade under them
        k.obox(M['trim'], G, mid, 0.3, z, 12.0, 0.25, hz)
    for i in range(25):
        k.obox(M['trim'], G, mid - 6.0 + i * 0.5, 0.3, 15.75, 0.14, 0.14, 0.7, sides_only=True)

    c0, c1 = 2.6, wu - 0.6                                                          # entrance: canopy, columns, stair, doors
    cm, cw = (c0 + c1) / 2, c1 - c0
    outline = [(c0, -0.05), (c1, -0.05), (c1, 3.9), (c1 - 0.9, 4.8), (c0 + 0.9, 4.8), (c0, 3.9)]
    B.prism(M['trim'], C.ccw([I.P(G, x, 0, d)[:2] for x, d in outline]), 5.9, 7.3)
    for x in (c0 + 1.7, c1 - 1.7):
        p = I.P(G, x, 0, 4.0)
        B.cyl(M['trim'], (p[0], p[1], 0), 0.36, 0.32, 5.9, seg=12, cap_bot=False)
    k.panel(M['pc_maroon'], G, cm, _rect(-cw / 2 + 0.6, cw / 2 - 0.6, 1.7, 5.9), 0.02)
    for x in (-3.0, 0.0, 3.0):
        k.panel(M['glass'], G, cm + x, _rect(-1.1, 1.1, 1.72, 4.6), 0.04)
    k.obox(M['stone'], G, cm, 1.0, 0, cw - 1.0, 2.0, 1.7)                           # landing + 10 steps
    I.stairs(k, G, cm, 2.0, cw - 1.0, 10)
    rng = random.Random(36)
    for i in range(14):                                                             # creepers along the canopy top
        p = I.P(G, c0 + 0.8 + i * (cw - 1.6) / 13, 0, 4.55)
        I.leaf_clump(k, (p[0], p[1], 7.4), 0.55, 0.22, 7, 0.28, rng)
    for x, r, z in ((c0 + 0.2, 1.1, 2.6), (c1 - 0.2, 0.9, 2.0)):                     # potted trees beside the stair
        p = I.P(G, x, 0, 6.3)
        B.cyl(M['stone'], (p[0], p[1], 0), 0.65, 0.8, 0.7, seg=12)
        B.cyl(I.leaf_mats(k)[1], (p[0], p[1], 0.7), 0.11, 0.07, z - 0.7, seg=6)
        I.leaf_clump(k, (p[0], p[1], z), r, r * 0.8, 70, 0.38, rng)

    # red hip roof behind the parapet
    def P3(x, d, z):
        p = I.P(G, x, 0, d)
        return (p[0], p[1], z)

    base = [P3(mid - 5.5, -3.0, top), P3(mid + 5.5, -3.0, top), P3(mid + 5.5, -10.0, top), P3(mid - 5.5, -10.0, top)]
    ridge = [P3(mid - 3.0, -6.5, top + 3.2), P3(mid + 3.0, -6.5, top + 3.2)]
    n, t = F[2], F[1]
    B.oriented(M['roof'], [base[0], base[1], ridge[1], ridge[0]], (n[0], n[1], 0.7))
    B.oriented(M['roof'], [base[2], base[3], ridge[0], ridge[1]], (-n[0], -n[1], 0.7))
    B.oriented(M['roof'], [base[1], base[2], ridge[1]], (t[0], t[1], 0.7))
    B.oriented(M['roof'], [base[3], base[0], ridge[0]], (-t[0], -t[1], 0.7))

    W = I.front_edge(body, (0.96, -0.29))                                           # west wing: salmon ground floor
    k.obox(M['pc_salmon'], W, W[3] / 2, 0.15, 3.9, W[3], 0.3, 0.7)
    nb = max(1, int(W[3] / 3.4))
    for i in range(nb + 1):
        k.obox(M['pc_salmon'], W, min(max(i * W[3] / nb, 0.3), W[3] - 0.3), 0.15, 0, 0.6, 0.3, 3.9, sides_only=True)

    S = I.front_edge(pts, (-0.29, -0.96))                                           # street wall of the compound, gate at the drive
    gu = (-95.3 - B.origin.x - S[0][0]) * S[1][0] + (-629.5 - B.origin.y - S[0][1]) * S[1][1]
    for u0, u1 in ((0.0, gu - 3.2), (gu + 3.2, S[3])):
        k.obox(M['trim'], S, (u0 + u1) / 2, -0.3, 0, u1 - u0, 0.35, 0.6)
        for z in (1.2, 2.0):
            k.obox(M['iron'], S, (u0 + u1) / 2, -0.3, z, u1 - u0, 0.06, 0.06)
        m = int((u1 - u0) / 0.9)
        for i in range(m + 1):
            k.obox(M['iron'], S, u0 + i * (u1 - u0) / max(1, m), -0.3, 0.6, 0.05, 0.05, 1.6, sides_only=True)
    for s in (-1, 1):
        k.obox(M['white'], S, gu + s * 3.6, -0.3, 0, 0.8, 0.8, 3.0)


def cho_hang_da(k, pts):
    I, M = _I(), _mats(k)
    H, top = I.facade(k, pts, dict(wall='pc_conc', floors=[(5.0, 'pillar'), (4.2, 'fin'), (4.2, 'fin')], bay=4.2, plinth=0.9,
                                   fin='pc_conc', roof=dict(type='flat', parapet='solid')))
    F = I.front_edge(pts, (0.93, 0.36))            # Đường Thành / Hàng Điếu side
    u, wu = F[3] / 2, min(22.0, F[3] * 0.6)
    # 2026-12-30 (r5, photo ChoHangDa/01): the street front is a block of its own: warm tan granite piers + pink-lit display
    # windows under a red banner band, a red arched entrance frame, a thin dark canopy slab at ~7.6 m, glass curtain wall above.
    if 'pc_tan' not in M:
        M['pc_tan'] = C.mat('M_PcGraniteTan', 'Concrete034', tint=(0.80, 0.70, 0.56), rough=0.6, tile=1.6, size=256, nsize=256)
        M['pc_show'] = C.mat('M_PcShowPink', color=(0.86, 0.56, 0.62), rough=0.3)
        M['pc_mull'] = C.mat('M_PcMullion', color=(0.62, 0.64, 0.64), rough=0.4, metal=0.6)
    dp = 0.8
    k.obox(M['pc_tan'], F, u, dp / 2, 0, wu, dp + 0.2, H + 0.6)
    G = _front(I, F, u, wu, dp)
    zc = 7.6
    k.panel(M['glass'], G, wu / 2, _rect(-wu / 2 + 0.8, wu / 2 - 0.8, zc + 1.0, H - 0.3), 0.02)     # curtain wall + mullions
    nm = int((wu - 1.6) / 1.6)
    for i in range(nm + 1):
        k.obox(M['pc_mull'], G, 0.8 + i * (wu - 1.6) / nm, 0.05, zc + 1.0, 0.1, 0.1, H - 1.3 - zc, sides_only=True)
    for zz in (zc + 3.2, zc + 5.4):
        if zz < H - 0.5:
            k.obox(M['pc_mull'], G, wu / 2, 0.05, zz, wu - 1.6, 0.1, 0.1)
    k.obox(M['pc_band'], G, wu / 2, 2.4, zc, wu + 0.6, 4.8, 0.45)                          # thin dark canopy slab
    k.obox(M['iron'], G, wu / 2, 4.75, zc - 0.25, wu + 0.6, 0.12, 0.7)
    k.panel(M['redstrip'], G, wu / 2, _rect(-wu / 2 + 1.6, wu / 2 - 1.6, 4.8, 6.9), 0.04)    # red banner band (blank)
    for x in (-wu / 2 + 0.6, -3.4, 3.4, wu / 2 - 0.6):                                    # granite piers
        k.obox(M['pc_tan'], G, wu / 2 + x, 0.25, 0, 1.0, 0.5, 4.7)
    for s in (-1, 1):                                                                      # pink display windows
        a, b = (3.9, wu / 2 - 1.1)
        k.panel(M['pc_show'], G, wu / 2 + s * (a + b) / 2, _rect(-(b - a) / 2, (b - a) / 2, 1.0, 4.2), 0.03)
        k.obox(M['pc_tan'], G, wu / 2 + s * (a + b) / 2, 0.1, 2.6, b - a, 0.2, 0.12)
        k.panel(M['white'], G, wu / 2 + s * 2.6, _rect(-0.55, 0.55, 1.2, 4.4), 0.08)       # white banner panels (blank)
    k.panel(M['pc_red'], G, wu / 2, I.arch(3.6, 1.8, 0.9, 'round', n=8), 0.05)             # red arched entrance frame
    k.panel(M['pc_band'], G, wu / 2, I.arch(2.8, 1.7, 0.9, 'round', n=8), 0.07)
    I.stairs(k, F, u, dp + 0.1, wu, 6)


def nha_hat_hong_ha(k, pts):
    I, M = _I(), _mats(k)
    if 'pc_cream' not in M:
        M['pc_cream'] = C.mat('M_PcCreamYellow', 'Plaster003', tint=(1.0, 0.86, 0.58), rough=0.92, tile=3.0, size=256, nsize=256)
    # 2026-12-30 (r5, photo NhaHatHongHa/01): 3 storeys (arched ground floor, tall arched windows, low top floor) and a red
    # tile lean-to awning along the ground floor of the street front.
    H, top = I.facade(k, pts, dict(wall='pc_cream', floors=[(4.8, 'arch'), (4.6, 'tall_arch'), (3.4, 'rect')], bay=3.6, plinth=0.6,
                                   pilasters=True, roof=dict(type='flat', parapet='balustrade')))
    F = I.front_edge(pts, (-0.91, -0.42))          # Đường Thành (west)
    n = F[2]
    for u0, u1 in ((0.3, F[3] / 2 - min(12.0, F[3] * 0.7) / 2 - 0.2), (F[3] / 2 + min(12.0, F[3] * 0.7) / 2 + 0.2, F[3] - 0.3)):
        if u1 - u0 < 1.5:
            continue
        q = [I.P(F, u0, 4.3, 0.2), I.P(F, u1, 4.3, 0.2), I.P(F, u1, 3.3, 2.6), I.P(F, u0, 3.3, 2.6)]
        k.B.oriented(M['roof'], q, (n[0], n[1], 2.4))
        k.B.oriented(M['roof'], q[::-1], (-n[0], -n[1], -2.4))
        k.obox(M['trim'], F, (u0 + u1) / 2, 2.6, 3.15, u1 - u0, 0.12, 0.18)
    u, wu, dp = F[3] / 2, min(12.0, F[3] * 0.7), 0.7
    k.obox(M['pc_cream'], F, u, dp / 2, 0, wu, dp + 0.2, H + 1.4)
    G = _front(I, F, u, wu, dp)
    for x in (0.4, wu - 0.4):
        k.obox(M['trim'], G, x, 0.15, 0, 0.8, 0.3, H + 1.4, sides_only=True)
    k.obox(M['trim'], G, wu / 2, 0.25, H + 1.4, wu + 0.6, 0.5, 0.35)
    seg = [(wu / 2 * math.cos(a), H + 1.75 + 2.4 * math.sin(a)) for a in [math.pi * i / 10 for i in range(11)]]
    k.panel(M['pc_cream'], G, wu / 2, seg, 0.1)                                         # segmental pediment
    k.panel(M['trim'], G, wu / 2, I.arch(2.4, 0.6, H + 2.0, 'round'), 0.14)                # oculus frame (blank)
    for x in (-3.6, 0.0, 3.6):                                                             # bay windows (block hides the wall's)
        k.window(G, wu / 2 + x, 5.6, 1.7, 2.4, 'round', M['trim'])
        k.window(G, wu / 2 + x, 0.7, 1.9 if x == 0 else 1.35, 2.6, 'round', M['trim'])
    c = I.P(G, wu / 2, 0, -1.0)
    k.B.cyl(M['iron'], (c[0], c[1], H + 4.1), 0.06, 0.05, 5.0, seg=6)                      # flagpole + red flag (no emblem)
    k.panel(M['pc_red'], (I.P(G, wu / 2, 0, -1.0)[:2], G[1], G[2], 1.0), 0, _rect(0.05, 2.2, H + 7.5, H + 9.0), 0.0)


def nha_thuy_ta(k, pts):
    I, M = _I(), _mats(k)
    H, top = I.facade(k, pts, dict(wall='cream', floors=[(4.2, 'arcade'), (3.8, 'rect')], shutter='shutter_g', bay=3.4, plinth=0.6,
                                   roof=dict(type='mansard', mat='roof', h=2.0, inset=2.6, dormers=False, flat_top=False)))
    dl = (0.9, -0.42)                              # the lake (east)
    for F in I.edges(pts, 4.0):
        if F[2][0] * dl[0] + F[2][1] * dl[1] < 0.5:
            continue
        L = F[3]
        k.obox(M['stone'], F, L / 2, 1.8, -0.4, L + 0.4, 3.6, 0.9)                      # terrace deck over the water
        k.obox(M['trim'], F, L / 2, 3.5, 0.5, L + 0.4, 0.15, 0.12)
        k.obox(M['trim'], F, L / 2, 3.5, 1.4, L + 0.4, 0.2, 0.1)
        for b in range(int(L / 1.2) + 1):
            k.obox(M['trim'], F, min(max(b * 1.2, 0.1), L - 0.1), 3.5, 0.5, 0.1, 0.1, 0.9, sides_only=True)
        k.obox(M['trim'], F, L / 2, 1.1, 4.2, L, 2.2, 0.22)                              # first-floor gallery slab
        # 2026-12-30 (r5, photo NhaThuyTa/01): the lake side is an open upper gallery: slim posts, balustrade, a deep eave
        k.obox(M['trim'], F, L / 2, 2.15, 4.42, L, 0.12, 0.16)
        k.obox(M['trim'], F, L / 2, 2.15, 5.3, L, 0.16, 0.14)
        for b in range(int(L / 0.45) + 1):
            k.obox(M['trim'], F, min(max(b * 0.45, 0.1), L - 0.1), 2.15, 4.58, 0.09, 0.09, 0.72, sides_only=True)
        npst = max(2, int(L / 3.4))
        for b in range(npst + 1):
            k.obox(M['trim'], F, min(max(b * L / npst, 0.2), L - 0.2), 2.05, 4.42, 0.28, 0.28, H - 4.42)
        k.obox(M['roof'], F, L / 2, 1.2, H - 0.05, L + 0.6, 2.6, 0.22)                    # eave over the gallery
        k.obox(M['trim'], F, L / 2, 2.45, H - 0.25, L + 0.6, 0.12, 0.3)


BUILDERS = {'HoaLo': hoa_lo, 'RapCongNhan': rap_cong_nhan, 'BaoTangPhuNu': bao_tang_phu_nu, 'ChoHangDa': cho_hang_da,
            'NhaHatHongHa': nha_hat_hong_ha, 'NhaThuyTa': nha_thuy_ta}
