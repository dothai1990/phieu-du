"""Shop interiors for the near-detail layer (2026-12-28 "cua hang / bien / ban cong"): what a Hanoi shopfront shows instead of a dark hole.

Pure vertex-coloured geometry on the existing materials (paint / cloth / iron), NO textures and NO lettering (D25). Everything stands IN FRONT of the
painted wall (frame w >= 0): the shader paints the opening as a dark band, so a lit back wall at w = 0.035 plus shelves / racks / goods up to w ~ 0.6
read as an open shop with depth. Called from signage.edge_life for ground-floor runs of tube / tap the lots whose facade spec (facadestyle.shop_spec)
says shop = open-goods or closed-shutter.
  open_goods(N, f, ua, ub, top, rs, goods, walk, hot)   goods = clothes | fabric | boxes | household | food | paper | jewel | souvenir
  closed_shutter(N, f, ua, ub, top, rs, col)             roller shutter (slats, bottom bar, hood)
Deterministic from the stream `rs` handed by the caller. Budget ~120-260 triangles per open shop."""
import math
from prim import wquad, squad, hquad, strip, shade, col4
import propmodels as PM

W_BACK = 0.035
def _fade(lst, s=0.66, v=0.9):
    """Dust / shade fade: goods seen from the street are never pure paint colours (2026-12-30)."""
    out = []
    for c in lst:
        g = 0.30 * c[0] + 0.59 * c[1] + 0.11 * c[2]
        out.append(tuple(max(0, min(255, int((g + (x - g) * s) * v + 6))) for x in c))
    return out


VIVID = _fade([(205, 45, 45), (235, 195, 40), (45, 95, 175), (236, 234, 226), (60, 140, 80), (232, 120, 40), (180, 60, 120), (40, 160, 170)])
CARTON = [(176, 140, 96), (160, 126, 86), (190, 156, 110), (150, 118, 80)]
SILK = _fade([(190, 40, 60), (230, 180, 40), (40, 110, 170), (60, 150, 90), (140, 70, 150), (232, 120, 50), (236, 232, 222), (30, 60, 110)], 0.68, 0.92) + [(196, 180, 156), (72, 70, 70), (206, 196, 184)]
PLASTIC = _fade([(205, 55, 50), (50, 110, 200), (235, 200, 50), (60, 160, 90), (236, 236, 230), (232, 125, 45)], 0.74, 0.94)
FOOD = _fade([(205, 60, 40), (225, 170, 50), (96, 140, 70), (150, 100, 60), (236, 232, 218), (170, 40, 50)], 0.8, 0.94)
PAPER = _fade([(200, 35, 40), (232, 190, 50), (200, 35, 40), (240, 200, 90), (60, 120, 70), (40, 80, 160)], 0.74, 0.94)
JEWEL = [(206, 174, 80), (196, 198, 202), (206, 174, 80), (164, 50, 62)]
PALS = {"clothes": SILK, "fabric": SILK, "boxes": CARTON + _fade([(45, 95, 175), (205, 45, 45)]), "household": PLASTIC, "food": FOOD, "paper": PAPER,
        "jewel": JEWEL, "souvenir": PAPER + SILK[:3]}
WALLS = [(236, 226, 196), (226, 232, 214), (216, 226, 236), (240, 220, 210), (232, 232, 226), (226, 214, 180)]   # lit interior walls (cream / pale green / blue / pink)
KINDS = tuple(PALS)


def _pick(rs, lst):
    return lst[rs.randrange(len(lst))]


def _blk(N, f, u0, u1, w0, w1, v0, v1, col, deep=False):
    """Goods block: front + top (+ both ends when `deep`)."""
    wquad(N, f, "paint", u0, v0, u1, v1, w1, col)
    hquad(N, f, "paint", u0, u1, w0, w1, v1, shade(col, 1.15))
    if deep:
        squad(N, f, "paint", w0, w1, v0, v1, u1, shade(col, 0.78), 1.0)
        squad(N, f, "paint", w0, w1, v0, v1, u0, shade(col, 0.7), -1.0)


def backdrop(N, f, ua, ub, top, rs):
    wall = _pick(rs, WALLS)
    wquad(N, f, "paint", ua, 0.1, ub, top, W_BACK, wall)
    hquad(N, f, "paint", ua, ub, 0.0, 0.6, top - 0.03, (250, 246, 226), False)        # lit ceiling strip (tube light)
    hquad(N, f, "paint", ua, ub, 0.0, 0.6, 0.1, (96, 88, 80))                          # shop floor


def shelf_unit(N, f, u0, u1, top, rs, pal, rows=4, packed=True):
    """Standing shelf unit (depth 0.32) full of goods blocks; a gap or two so it does not read as a solid slab."""
    d = 0.32
    vt = top - 0.25
    step = (vt - 0.12) / rows
    wood = (126, 102, 76)
    for k in range(rows + 1):
        hquad(N, f, "paint", u0, u1, W_BACK, d, 0.12 + k * step, wood)
    for uu in (u0, u1 - 0.03):
        wquad(N, f, "paint", uu, 0.12, uu + 0.03, vt, d, wood)
    for k in range(rows):
        v = 0.12 + k * step
        u = u0 + 0.05
        nrun = 0
        while u < u1 - 0.12 and nrun < 4:
            wd = rs.uniform(0.28, 0.62) if packed else rs.uniform(0.15, 0.3)
            wd = min(wd, u1 - 0.05 - u)
            if rs.random() < 0.9:
                _blk(N, f, u, u + wd, W_BACK + 0.02, d - rs.uniform(0.01, 0.07), v + 0.01, v + step * rs.uniform(0.55, 0.88), _pick(rs, pal))
            u += wd + rs.uniform(0.0, 0.08); nrun += 1


def rack(N, f, ua, ub, rs, pal, w=0.34, v=1.85):
    """Clothes rack: rail + uprights + hanging garments (double-sided cloth quads, two depths)."""
    strip(N, "iron", f.P(ua, w, v), f.P(ub, w, v), 0.025, (80, 78, 76), (0, 0, 1))
    for u in (ua + 0.03, ub - 0.03):
        strip(N, "iron", f.P(u, w, 0.0), f.P(u, w, v), 0.03, (80, 78, 76), f.dir(1, 0))
    u = ua + 0.1
    k = 0
    while u < ub - 0.18:
        gw = rs.uniform(0.2, 0.32); ln = rs.uniform(0.6, 1.05)
        ww = w + (0.05 if k % 2 else -0.04)
        c = _pick(rs, pal)
        inset = gw * 0.18                                       # narrow shoulders, wider hem, darker folds at the bottom: a garment, not a colour tile
        N.quad("cloth", f.P(u + inset, ww, v - 0.04), f.P(u + gw - inset, ww, v - 0.04), f.P(u + gw + 0.02, ww, v - ln), f.P(u - 0.02, ww, v - ln * 0.93), f.dir(0, 1), None,
               [col4(shade(c, 1.08)), col4(c), col4(shade(c, 0.68)), col4(shade(c, 0.8))])
        u += gw * 0.78; k += 1


def rolls(N, f, u0, u1, v, rs, pal):
    """Row of standing fabric rolls (thin boxes) on a shelf plank at height v."""
    hquad(N, f, "paint", u0, u1, W_BACK, 0.34, v, (126, 102, 76))
    u = u0 + 0.04
    while u < u1 - 0.1:
        wd = rs.uniform(0.1, 0.16); hh = rs.uniform(0.7, 1.05)
        _blk(N, f, u, u + wd, 0.12, 0.26, v + 0.005, v + hh, _pick(rs, pal))
        u += wd + 0.01


def goods_table(N, f, u0, u1, rs, pal, w0=0.34, w1=0.78, v=0.85):
    """Trestle table at the front line (goods spill onto the pavement edge in goods streets) with a heap of blocks."""
    hquad(N, f, "paint", u0, u1, w0, w1, v, (150, 120, 84))
    wquad(N, f, "paint", u0, v - 0.1, u1, v, w1, (120, 96, 70))
    for u in (u0 + 0.05, u1 - 0.09):
        wquad(N, f, "iron", u, 0.0, u + 0.04, v - 0.1, w1 - 0.04, (84, 82, 80))
    u = u0 + 0.05
    while u < u1 - 0.15:
        wd = rs.uniform(0.2, 0.4)
        wd = min(wd, u1 - 0.05 - u)
        hh = rs.uniform(0.12, 0.34)
        _blk(N, f, u, u + wd, w0 + 0.04, w1 - 0.04, v, v + hh, _pick(rs, pal), True)
        u += wd + rs.uniform(0.0, 0.05)


def open_goods(N, f, ua, ub, top, rs, goods, walk, hot):
    """Open shop: lit back wall, goods layout by kind, optional goods table at the front line (only where the pavement is wide enough)."""
    W = ub - ua
    if W < 1.6:
        return
    pal = PALS.get(goods, VIVID)
    backdrop(N, f, ua, ub, top, rs)
    if goods in ("clothes", "souvenir") or (goods == "fabric" and rs.random() < 0.4):
        cu = max(1.0, min(W * 0.62, 2.4))
        u0 = ua + (W - cu) * rs.random()
        rack(N, f, u0, u0 + cu, rs, pal)
        if W - cu > 1.1:                                          # folded stock on a side shelf
            if u0 - ua > W - cu - (u0 - ua):
                shelf_unit(N, f, ua + 0.02, u0 - 0.05, top, rs, pal, 3)
            else:
                shelf_unit(N, f, u0 + cu + 0.05, ub - 0.02, top, rs, pal, 3)
    elif goods == "fabric":
        mid = ua + W * rs.uniform(0.35, 0.6)
        for v in (0.12 + 0.01, 1.25):
            rolls(N, f, ua + 0.02, mid - 0.1, v, rs, pal)
        shelf_unit(N, f, mid + 0.05, ub - 0.02, top, rs, pal, 4)
    else:
        sw = min(W * 0.4, 1.5)
        shelf_unit(N, f, ua + 0.02, ua + 0.02 + sw, top, rs, pal, 4)
        shelf_unit(N, f, ub - 0.02 - sw, ub - 0.02, top, rs, pal, 4)
        if W - 2 * sw > 0.9 and goods in ("jewel", "paper"):    # glass counter in the middle
            cu = ua + W / 2
            _blk(N, f, cu - 0.55, cu + 0.55, 0.1, 0.5, 0.0, 0.9, (96, 86, 74), True)
            wquad(N, f, "glass", cu - 0.5, 0.15, cu + 0.5, 0.85, 0.505, (150, 190, 200))
    if hot and walk >= 1.35 and W >= 2.2 and rs.random() < 0.55:
        wd = min(W * 0.5, 1.5)
        u0 = ua + (W - wd) * rs.random()
        goods_table(N, f, u0, u0 + wd, rs, pal if goods != "jewel" else VIVID, w1=min(0.78, max(0.5, walk - 0.7)))


SHUT_COLS = [(150, 154, 156), (196, 190, 176), (96, 130, 112), (86, 116, 150), (140, 110, 84), (176, 80, 66), (210, 206, 196)]


def closed_shutter(N, f, ua, ub, top, rs, col=None):
    """Roller shutter pulled down: slatted panel (alternating bands), bottom bar, small hood. `col` = data colour (else grey / cream / green / blue)."""
    c = col if col else _pick(rs, SHUT_COLS)
    vt = top - 0.2
    nb = 8
    for k in range(nb):
        v0 = k * vt / nb
        wquad(N, f, "paint", ua + 0.02, v0, ub - 0.02, v0 + vt / nb, 0.05, shade(c, (1.06 if k % 2 == 0 else 0.9) * min(1.0, 0.66 + 0.11 * k)))   # grime at the foot
    wquad(N, f, "iron", ua + 0.02, 0.0, ub - 0.02, 0.07, 0.075, (74, 72, 70))
    if rs.random() < 0.6:                                     # a rolled-up stripe of a poster / painted number: plain colour block, no text
        wd = rs.uniform(0.25, 0.5); u0 = rs.uniform(ua + 0.2, max(ua + 0.21, ub - wd - 0.2))
        wquad(N, f, "paint", u0, vt * 0.35, u0 + wd, vt * 0.35 + rs.uniform(0.2, 0.45), 0.055, _pick(rs, VIVID))
    PM.shutter_hood(N, f, ua + 0.05, ub - 0.05, top)
