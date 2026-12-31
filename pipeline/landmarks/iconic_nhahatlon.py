"""Nhà hát Lớn Hà Nội (Hanoi Opera House, node NhaHatLon), hand model from the OSM footprint (w37933050) + Commons photos.

Run inside Blender: iconic.py BUILDERS['NhaHatLon'] imports this lazily (no circular import), same kit (iconic.K) and materials.
Photo facts (data/raw/landmarks/refs/opera_1229/NhaHatLon/, refs.json; frontal 06/07, oblique 01/02/05/08, dome 04):
- West front ~34 m wide: two corner pavilions (one window per storey, white corner pilasters, bell-shaped slate dome with a white
  lantern + finial), between them a giant colonnade (5 bays, paired columns at the ends) on a podium reached by a full-width flight
  of steps; behind it 5 tall arched openings below, arched windows + balcony rail above; white entablature, balustrade attic, a
  raised central crest.
- Walls golden yellow, every column / pilaster / cornice / balustrade white; roofs dark blue-grey slate.
- Sides/rear: two storeys of arched windows between giant white pilasters, balustrade on top; side entrances with a small slate
  dome and a slate canopy on iron posts.
- Behind the front: big slate "imperial" dome over the auditorium with a lantern; stage block at the rear. Top ~34 m (Wikipedia
  87 x 30 m, 34 m high). Main cornice 17 m (frontal photo proportion 34 m wide : ~17 m to cornice).
"""
import math

import iconic as I

H = 17.0            # main cornice
POD = 2.04          # podium = 12 steps x 0.17
PW = 6.4            # corner pavilion width


def _col(k, F, u, d, z0, z1, r=0.42):
    B, m = k.B, k.M['trim']
    c = I.P(F, u, 0, d)
    B.cyl(m, (c[0], c[1], z0), r * 1.4, r * 1.4, 0.45, seg=4, cap_bot=False)
    B.cyl(m, (c[0], c[1], z0 + 0.45), r, r * 0.9, z1 - z0 - 1.05, seg=10, cap_bot=False, cap_top=False)
    B.cyl(m, (c[0], c[1], z1 - 0.6), r * 1.0, r * 1.45, 0.6, seg=4, cap_bot=False)


def _balustrade(k, F, u0, u1, d, z, step=0.75):
    L = u1 - u0
    if L < 0.8:
        return
    m = k.M['trim']
    k.obox(m, F, (u0 + u1) / 2, d, z, L, 0.4, 0.16)
    k.obox(m, F, (u0 + u1) / 2, d, z + 0.82, L, 0.44, 0.16)
    n = max(1, int(L / step))
    for b in range(n):
        k.obox(m, F, u0 + (b + 0.5) * L / n, d, z + 0.16, 0.16, 0.16, 0.66, sides_only=True)


def _dome(k, F, u, d, z, w, h, top_w):
    """Bell-ish square slate dome + white lantern + gold finial (pavilion domes, photo 04)."""
    B, M = k.B, k.M
    I.sq_dome(B, M['slate'], F, u, d, z, w, h, top_w=top_w)
    c = I.P(F, u, 0, d)
    B.cyl(M['trim'], (c[0], c[1], z + h - 0.05), top_w * 0.45, top_w * 0.32, 1.1, seg=8)
    B.cyl(M['gold'], (c[0], c[1], z + h + 1.05), 0.16, 0.0, 1.8, seg=6)


def nha_hat_lon(k, pts):
    M, B = k.M, k.B
    yel, wh = M['yellow'], M['trim']
    F = I.axis_frame(pts, (-1.0, 0.27))        # main front faces west down Tràng Tiền (photos 06/07)
    W = F[3]
    u0, u1, d0, d1 = I.extent(pts, F)          # d1 = 0 at the front, d0 = rear (negative)
    nF = F[2]
    # ---- body, podium, cornices, roof balustrade
    B.prism(yel, pts, 0, H, bottom=False, top=False)
    B.prism(M['stone'], I.offset(pts, 0.15), -0.3, POD, bottom=False)
    B.prism(wh, I.offset(pts, 0.22), 7.5, 7.95)                  # storey band
    B.prism(wh, I.offset(pts, 0.35), H - 0.55, H)                # architrave
    B.prism(wh, I.offset(pts, 0.75), H, H + 0.5)                 # cornice
    B.prism(M['flat'], pts, H + 0.5, H + 0.52, bottom=False, sides=False)
    side = []
    for E in I.edges(pts, 2.5):
        dot = E[2][0] * nF[0] + E[2][1] * nF[1]
        _balustrade(k, E, 0.2, E[3] - 0.2, 0.25, H + 0.5)
        if dot > 0.9:
            continue                           # front: own composition below
        L = E[3]
        nb = max(1, int(L / 4.3))
        for b in range(nb):
            u = (b + 0.5) * L / nb
            k.window(E, u, POD + 0.6, 1.5, 3.2, 'round', wh)
            k.window(E, u, 9.0, 1.6, 4.4, 'round', wh)
        for b in range(nb + 1):                # giant white pilasters between bays (side photos 01/08)
            u = min(max(b * L / nb, 0.4), L - 0.4)
            k.obox(wh, E, u, 0.2, POD, 0.75, 0.4, H - 0.55 - POD, sides_only=True)
        mid = (E[0][0] + E[1][0] * L / 2, E[0][1] + E[1][1] * L / 2)
        dm = (mid[0] - F[0][0]) * nF[0] + (mid[1] - F[0][1]) * nF[1]
        if abs(dot) < 0.35 and 5.0 <= L <= 10.0 and d0 + 15 < dm < -15:
            side.append(E)                     # side-entrance projection (OSM jog)
    for E in side:                             # side entrances: small slate dome + canopy on iron posts (photo 01)
        L = E[3]
        k.obox(yel, E, L / 2, -2.0, H, L, 4.0, 1.4, sides_only=True)
        k.obox(wh, E, L / 2, -2.0, H + 1.4, L + 0.4, 4.4, 0.35)
        _dome(k, E, L / 2, -2.0, H + 1.75, min(L * 0.8, 6.0), 4.2, 0.9)
        k.obox(M['slate'], E, L / 2, 2.6, 4.6, L + 1.5, 5.0, 0.35)
        for s in (-1, 1):
            k.obox(M['iron'], E, L / 2 + s * (L / 2 + 0.4), 4.8, 0, 0.18, 0.18, 4.6, sides_only=True)
    # ---- front corner pavilions
    for u in (PW / 2, W - PW / 2):
        k.obox(yel, F, u, 0.3, 0, PW, 1.6, H + 1.6, sides_only=True)
        Fp = (I.P(F, u - PW / 2, 0, 1.1)[:2], F[1], F[2], PW)
        for s in (-1, 1):
            k.obox(wh, Fp, PW / 2 + s * (PW / 2 - 0.45), 0.12, POD, 0.9, 0.3, H - POD, sides_only=True)
        k.window(Fp, PW / 2, POD + 0.4, 1.8, 3.4, 'round', wh)
        k.window(Fp, PW / 2, 9.0, 1.6, 4.0, 'rect', wh)
        k.obox(wh, Fp, PW / 2, 0.25, 13.3, 2.6, 0.5, 0.35)                  # window cornice
        k.panel(M['glass'], Fp, PW / 2, [(0.8 * math.cos(a), H + 0.85 + 0.6 * math.sin(a))
                                         for a in (i * math.pi / 5 for i in range(10))], 0.02)  # attic oculus
        k.obox(wh, F, u, 0.3, H + 1.6, PW + 0.6, 2.2, 0.45)
        k.obox(yel, F, u, 0.3, H + 2.05, PW - 0.6, 1.4, 0.9, sides_only=True)
        _dome(k, F, u, 0.3, H + 2.95, PW - 0.8, 6.2, 1.1)
    # ---- central colonnade (5 bays, paired end columns) on the podium
    c0, c1 = PW, W - PW
    bw = (c1 - c0) / 5
    k.obox(M['stone'], F, W / 2, 1.0, 0, c1 - c0, 2.2, POD)
    for b in range(5):
        u = c0 + (b + 0.5) * bw
        k.window(F, u, POD + 0.2, 2.2, 3.6, 'round', wh)
        k.window(F, u, 9.1, 1.9, 3.8, 'round', wh)
        _balustrade(k, F, u - bw / 2 + 0.6, u + bw / 2 - 0.6, 1.15, 7.95)
    for i in range(6):
        u = c0 + i * bw + (0.5 if i == 0 else -0.5 if i == 5 else 0.0)
        _col(k, F, u, 1.25, POD, H - 1.25)
        if i in (0, 5):
            _col(k, F, u + (0.95 if i == 0 else -0.95), 1.25, POD, H - 1.25)
    k.obox(wh, F, W / 2, 0.95, H - 1.25, c1 - c0, 2.1, 1.25)                # entablature over the columns
    I.stairs(k, F, W / 2, 2.1, c1 - c0 + 1.0, 12)
    # raised central crest on the attic (frontal photos)
    k.obox(wh, F, W / 2, 0.5, H + 0.5, 9.0, 1.2, 2.2)
    a, b_, t = I.P(F, W / 2 - 4.8, H + 2.7, 1.12), I.P(F, W / 2 + 4.8, H + 2.7, 1.12), I.P(F, W / 2, H + 3.9, 1.12)
    B.oriented(wh, [a, b_, t], (nF[0], nF[1], 0))
    for s in (-1, 1):
        B.cyl(M['iron'], I.P(F, W / 2 + s * 3.0, H + 2.7, 0.6), 0.06, 0.06, 5.0, seg=4)  # flag poles
    # ---- auditorium dome behind the front + stage block at the rear
    _dome(k, F, W / 2, -15.0, H + 0.5, min(21.0, W * 0.62), 9.0, 5.0)
    for s in (-1, 1):                          # oval dormers on the big dome
        k.obox(wh, F, W / 2 + s * 5.2, -5.6, H + 3.0, 1.6, 1.2, 1.8)
    sc = d0 + 11.0
    k.obox(yel, F, W / 2, sc, H, min(24.0, W * 0.7), 18.0, 6.0, sides_only=True)
    k.obox(wh, F, W / 2, sc, H + 6.0, min(24.0, W * 0.7) + 0.6, 18.6, 0.5)
    c = I.P(F, W / 2, 0, sc)
    from mathutils import Matrix
    Mx = Matrix.Translation((c[0], c[1], 0)) @ Matrix.Rotation(math.atan2(F[1][1], F[1][0]), 4, 'Z')
    ws = min(24.0, W * 0.7)
    B.frustum(M['slate'], (0, 0, H + 6.5), ws, 18.0, ws * 0.55, 4.0, 6.5, M=Mx)   # hipped stage roof, ridge ~30 m
