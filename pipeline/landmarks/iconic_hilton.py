"""Khách sạn Hilton Hanoi Opera (node HiltonOpera, OSM w37933051, 1999): curved neoclassical hotel wrapping the south-east of the
Opera. Run inside Blender: iconic.py BUILDERS['HiltonOpera'] imports this lazily. Same kit (iconic.facade / K) and materials.

Refs (docs/research/landmarks.md "Khách sạn Hilton Opera"): Commons File:Hilton_Hanoi_Opera_hotel.JPG (PD),
File:Khách_sạn_Hilton_Hanoi_Opera,_Hà_Nội_002.JPG (CC BY-SA 4.0), File:Bride&Bridegroom_at_HiltonHanoiOpera.PNG (CC BY-SA 3.0),
File:Nhà_hát_Lớn_Hà_Nội_-_2022-09-02_03.jpg (CC BY-SA 4.0).
- Pale butter-yellow render, white trim, 7 storeys (tall arched ground floor + 6), grey roof storey; long curved wings.
- Corner entrance tower on the NW tip facing the Opera square: projecting block taller than the wings, one giant round-arched
  niche (white frame) over storeys 2-6, paired white giant columns each side, white entablature + triangular pediment,
  black granite base/fountain at its foot. Blank oval where the sign hangs (no text, D25).
- Smaller pedimented pavilion on the east end (Lý Thái Tổ side).
"""
import math

import iconic as I

FLOORS = [(5.2, 'arch')] + [(3.3, 'rect')] * 6


def hilton(k, pts):
    M = k.M
    C = I.C
    M['hilton'] = M.get('hilton') or C.mat('M_IcoHiltonYellow', 'Plaster003', tint=(1.03, 0.89, 0.60), rough=0.92, tile=3.0,
                                           size=256, nsize=256)
    M['granite'] = M.get('granite') or C.mat('M_IcoGraniteDark', color=(0.05, 0.05, 0.055), rough=0.35)
    H, top = I.facade(k, pts, dict(wall='hilton', trim='trim', floors=FLOORS, bay=3.8, plinth=1.0, pilasters=True,
                                   roof=dict(type='mansard', h=3.2, inset=1.8, dormers=False)))
    _tower(k, I.front_edge(pts, (-0.72, 0.69)), H, big=True)
    _tower(k, I.front_edge(pts, (1.0, -0.1)), H, big=False)


def _tower(k, F, H, big):
    """Pedimented entrance block on edge F (centre of the edge): projecting, taller than the wings."""
    M = k.M
    # 2026-12-30 (r5, photo HiltonOpera/01): the corner tower is a paler cream than the butter-yellow wings
    M['hilton_t'] = M.get('hilton_t') or I.C.mat('M_IcoHiltonCream', 'Plaster003', tint=(1.02, 0.95, 0.80), rough=0.9, tile=3.0,
                                                 size=256, nsize=256)
    L = F[3]
    u = L / 2
    wu = min(L - 0.4, 15.0 if big else 11.0)
    dp = 2.4 if big else 1.2                   # projection in front of the wall line
    Ht = H + (5.5 if big else 2.0)
    k.obox(M['hilton_t'], F, u, dp / 2 - 4.0, 0, wu, 8.0 + dp, Ht)            # block (runs 4 m into the building)
    k.obox(M['hilton'], F, u, dp / 2 - 4.0, Ht, wu, 8.0 + dp, 0.02)          # roof lid
    Ft = (I.P(F, u - wu / 2, 0, dp)[:2], F[1], F[2], wu)                    # front face frame of the block
    c = wu / 2
    # giant round-arched niche with a white frame; inside: a column of small windows + a blank oval sign plate
    aw, z0 = wu * 0.46, 5.4
    ah = Ht - 6.0 - z0 - aw / 2
    k.panel(M['trim'], Ft, c, I.arch(aw + 1.2, ah + 0.6, z0 - 0.6, 'round', 10), 0.02)
    k.panel(M['hilton_t'], Ft, c, I.arch(aw, ah, z0, 'round', 10), 0.05)
    zz = z0 + 1.0
    Fn = (I.P(Ft, 0, 0, 0.05)[:2], Ft[1], Ft[2], Ft[3])          # niche face: on Ft the fill panel hid glass + sashes
    while zz + 2.0 < z0 + ah:
        k.window(Fn, c, zz, 1.3, 1.9, 'rect', M['trim'], frame=0.14, relief=0.08)
        zz += 3.3
    if big:
        k.panel(M['trim'], Ft, c, [(1.3 * math.cos(2 * math.pi * i / 16), z0 + ah + aw * 0.22 + 0.8 * math.sin(2 * math.pi * i / 16))
                                   for i in range(16)], 0.09)
    # paired giant columns on pedestals, entablature, pediment (gable cap with its ridge running into the building)
    for s in (-1, 1):
        for du in ((wu / 2 - 0.9), (wu / 2 - 2.3)) if big else ((wu / 2 - 0.9),):
            p = I.P(Ft, c + s * du, 0, 0.7)
            k.obox(M['trim'], Ft, c + s * du, 0.7, 0, 1.3, 1.3, 2.2)
            k.B.cyl(M['trim'], (p[0], p[1], 2.2), 0.5, 0.44, Ht - 1.6 - 2.2, seg=12, cap_bot=False)
    k.obox(M['trim'], Ft, c, 0.55, Ht - 1.6, wu + 0.6, 1.5, 1.6)
    k.obox(M['trim'], Ft, c, 0.6, Ht, wu + 1.0, 1.7, 0.3)
    k.tent(M['slate'], F, u, dp / 2 - 3.0, Ht + 0.3, wu + 0.6, 6.0 + dp, 3.6 if big else 2.6)
    k.panel(M['trim'], Ft, c, [(-wu / 2 - 0.3, Ht + 0.3), (wu / 2 + 0.3, Ht + 0.3), (0, Ht + (3.6 if big else 2.6))], 0.62)
    k.panel(M['hilton_t'], Ft, c, [(-wu / 2 + 1.0, Ht + 0.7), (wu / 2 - 1.0, Ht + 0.7), (0, Ht + (3.0 if big else 2.1))], 0.66)
    # entrance at the foot: dark glazed doors; black granite base / fountain basin in front of the big tower (photo)
    k.obox(M['glass'], Ft, c, 0.05, 1.0, aw * 0.8, 0.1, 3.6)
    if big:
        k.obox(M['granite'], Ft, c, 2.2, 0, wu - 0.6, 3.6, 1.5)
        k.obox(M['granite'], Ft, c, 0.4, 1.5, aw + 1.4, 0.8, 1.6)
