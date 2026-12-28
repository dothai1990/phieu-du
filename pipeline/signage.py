"""D28 street life for near_detail.glb: stacked shop signage, vertical blade signs, tarps and potted plants. NO people, NO vehicles, NO readable text (D25).

Called from neardetail.lot_detail for the front walls of far-city lots (Old Quarter tube houses first). Every part is plain geometry on the existing
materials (paint / iron / cloth), colours from the vertex colour: boards are single muted neutral colours with faint abstract marks (a border band,
1-2 soft blotches, a drip stain), never lettering, never brand-like colour pairs. Deterministic: own random stream per lot edge (the rest of
lot_detail and the window units never see these draws). Pots / shrubs stand on the pavement in front of the wall only where the street is wide enough.
"""
import contextlib, math, os, random
from prim import wquad, squad, hquad, strip, shade, col4, cyl, dome
import propgeo as PG
import propmodels as PM
import facadestyle as FS
import shopgoods as SHOP

OLD = os.environ.get("ND_OLD_PROPS") == "1"     # 1 = old flat sign rims/brackets/pots/hood (A/B compare)
from groundgen import ROADS

HALF = {}          # street name -> largest half carriageway width (m); filled by set_roads (build_city), else no pavement plants


def set_roads(roads):
    HALF.clear()
    for r in roads:
        if r["hw"] in ROADS and r["name"]:                  # unnamed roads get no entry (no shared None key)
            HALF[r["name"]] = max(HALF.get(r["name"], 0.0), ROADS[r["hw"]][0] / 2)


def mute(c, s=0.5, v=0.9):
    g = 0.30 * c[0] + 0.59 * c[1] + 0.11 * c[2]
    return tuple(max(0, min(255, int((g + (x - g) * s) * v))) for x in c[:3])


# 2026-12-28 lively Old Quarter: boards are the typical painted-sign colours (red, yellow, blue, white, green, orange; duplicates = weight). Still colour blocks
# only (marks() draws bands / blocks, never lettering - D25). Data colour (sign_colour of the facade file) wins for the main board.
BOARD = [(200, 38, 40), (200, 38, 40), (200, 38, 40), (176, 30, 48), (240, 200, 40), (240, 200, 40), (44, 96, 176), (44, 96, 176), (30, 72, 142),
         (236, 234, 226), (236, 234, 226), (34, 128, 78), (232, 112, 32), (46, 46, 50)]
ACCENT = [(236, 234, 226), (240, 200, 40), (200, 38, 40), (44, 96, 176)]
RUST = [mute(c, 0.55, 0.95) for c in ((110, 66, 44), (92, 52, 40), (60, 58, 56), (120, 84, 56), (74, 84, 78))]
CANVAS = [mute(c, 0.4, 0.92) for c in ((176, 168, 148), (130, 146, 150), (186, 180, 168))] + [mute(c, 0.8, 0.96) for c in ((44, 96, 176), (200, 60, 50), (232, 190, 50), (60, 130, 90), (232, 120, 40))]   # canvas + coloured tarps
POT = [mute(c, 0.5, 0.95) for c in ((150, 92, 70), (150, 148, 142), (200, 196, 186), (90, 112, 130), (60, 76, 66), (176, 120, 80))]
GREEN = [(72, 108, 60), (90, 124, 68), (60, 94, 56), (108, 136, 74), (80, 116, 84), (96, 120, 62), (66, 100, 70)]
BLOOM = [mute(c, 0.6, 0.95) for c in ((200, 120, 140), (210, 180, 120), (220, 214, 200))]


def _q8(c):
    return (min(255, ((c[0] >> 3) << 3) + 4), min(255, ((c[1] >> 3) << 3) + 4), min(255, ((c[2] >> 3) << 3) + 4), c[3] if len(c) > 3 else 255)


@contextlib.contextmanager
def qcolors(N):
    """While active, every triangle written to soup N gets its vertex colours snapped to 32 levels per channel (fewer distinct values -> smaller Draco; the
    muted palettes lose nothing visible)."""
    orig = N.tri

    def tri(mat, p, uv, col, ex=None):
        col = [_q8(c) for c in col] if isinstance(col, list) else _q8(col)
        return orig(mat, p, uv, col, ex)
    N.tri = tri
    try:
        yield
    finally:
        del N.tri


def pick(rs, lst):
    return lst[rs.randrange(len(lst))]


# ------------------------------------------------------------------ boards
def board(N, f, u0, u1, v0, v1, w, th, col, yaw=0.0):
    """Sign board with real depth: front, top and two ends (back/bottom stay hidden or unseen). `w` = gap between wall and its back at the middle,
    `yaw` turns it about the vertical axis. Returns front(u) -> plane distance of the front face, for marks."""
    s = (u1 - u0) / 2.0 * math.sin(yaw)
    wl, wr = max(0.04, w - s), max(0.04, w + s)
    c, cs = col4(col), col4(shade(col, 0.78))

    def wf(u):
        return wl + th + (wr - wl) * (u - u0) / (u1 - u0)
    N.quad("paint", f.P(u0, wf(u0), v0), f.P(u1, wf(u1), v0), f.P(u1, wf(u1), v1), f.P(u0, wf(u0), v1), f.dir(0, 1), None, c)
    N.quad("paint", f.P(u0, wl, v1), f.P(u1, wr, v1), f.P(u1, wf(u1), v1), f.P(u0, wf(u0), v1), (0, 0, 1), None, col4(shade(col, 1.12)))
    if th >= 0.075 or yaw:                                    # thin boards: ends are slivers, skipped (size budget)
        N.quad("paint", f.P(u0, wl, v0), f.P(u0, wf(u0), v0), f.P(u0, wf(u0), v1), f.P(u0, wl, v1), f.dir(-1, 0), None, cs)
        N.quad("paint", f.P(u1, wr, v0), f.P(u1, wf(u1), v0), f.P(u1, wf(u1), v1), f.P(u1, wr, v1), f.dir(1, 0), None, cs)
    return wf


def contrast(col, rs):
    """Accent colour that reads on `col`: light on dark boards, red / blue on light ones (colour blocks only)."""
    lum = 0.30 * col[0] + 0.59 * col[1] + 0.11 * col[2]
    if lum < 150:
        return (236, 234, 226) if rs.random() < 0.65 else (240, 200, 40)
    return (200, 38, 40) if rs.random() < 0.6 else (44, 96, 176)


def marks(N, f, wf, u0, u1, v0, v1, col, rs):
    """Abstract colour blocks on a board face (no lettering): an inset frame, or a logo-like square + stripe, or top / bottom stripes, or a two-tone
    split; sometimes one small extra block. Replaces the soft diamond blotches of the grey slabs (2026-12-28)."""
    e = 0.012
    h, w = v1 - v0, u1 - u0
    ac = contrast(col, rs)

    def blk(a0, a1, b0, b1, c):
        N.quad("paint", f.P(a0, wf(a0) + e, b0), f.P(a1, wf(a1) + e, b0), f.P(a1, wf(a1) + e, b1), f.P(a0, wf(a0) + e, b1), f.dir(0, 1), None, col4(c))
    if h < 0.28 or w < 0.6:
        blk(u0 + 0.03, u1 - 0.03, v0 + 0.03, v0 + 0.03 + min(0.07, h * 0.3), ac)
        return
    m = min(0.05, h * 0.12); b = min(0.04, h * 0.1)
    mode = rs.randrange(4)
    if mode == 0:                                             # inset frame
        blk(u0 + m, u1 - m, v0 + m, v0 + m + b, ac); blk(u0 + m, u1 - m, v1 - m - b, v1 - m, ac)
        blk(u0 + m, u0 + m + b, v0 + m + b, v1 - m - b, ac); blk(u1 - m - b, u1 - m, v0 + m + b, v1 - m - b, ac)
    elif mode == 1:                                           # logo square on the left + a stripe under it
        sq = min(h * 0.62, w * 0.3)
        blk(u0 + 0.1, u0 + 0.1 + sq, v0 + (h - sq) / 2, v0 + (h - sq) / 2 + sq, ac)
        blk(u0 + 0.1 + sq + 0.08, u1 - 0.1, v0 + h * 0.18, v0 + h * 0.18 + b, ac)
    elif mode == 2:                                           # top + bottom stripes
        blk(u0 + m, u1 - m, v0 + m, v0 + m + b * 1.4, ac); blk(u0 + m, u1 - m, v1 - m - b * 1.4, v1 - m, ac)
    else:                                                     # two-tone split
        c2 = pick(rs, BOARD)
        blk(u0 + w * 0.62, u1, v0, v1, c2)
    if rs.random() < 0.35:
        c3 = pick(rs, ACCENT); a = rs.uniform(u0 + 0.25, u1 - 0.55)
        blk(a, a + rs.uniform(0.2, 0.4), v0 + h * 0.3, v0 + h * 0.3 + min(0.16, h * 0.35), c3)


def rim(N, f, u0, u1, v0, v1, w, th, col, yaw=0.0):
    """Thin rusty/painted frame seen around a board: one iron quad slightly larger than the board, sunk into its depth."""
    s = (u1 - u0) / 2.0 * math.sin(yaw)
    wl, wr = max(0.04, w - s) + th * 0.5, max(0.04, w + s) + th * 0.5
    m = 0.045
    N.quad("iron", f.P(u0 - m, wl, v0 - m), f.P(u1 + m, wr, v0 - m), f.P(u1 + m, wr, v1 + m), f.P(u0 - m, wl, v1 + m), f.dir(0, 1), None, col4(col))


def brackets(N, f, us, v, w, col):
    for u in us[:1]:
        strip(N, "iron", f.P(u, 0.0, v), f.P(u, w, v), 0.035, col, (0, 0, 1))


def sign_stack(N, f, ua, ub, gh, clamp, rs, col_set, kind="board"):
    """2-5 boards in layers over one shopfront run [ua, ub]: wide fascia, a higher/lower second board overlapping it, an offset board that may overhang
    the neighbour, a small hanging board, sometimes an angled one. Returns the lowest board bottom (m)."""
    Lr = ub - ua
    top_max = gh + 0.95 if clamp is None else clamp
    n = rs.choices([1, 2, 3, 4, 5], [10, 30, 32, 20, 8])[0]
    if kind == "lightbox":
        n = rs.choice((1, 1, 2))
    elif kind == "vertical":
        n = rs.choice((1, 1, 2))                               # a vertical-sign shop keeps a small fascia
    low = 9.0
    first = [True]

    def put(u0, u1, vc, h, w, th, yaw=0.0, frame=False, mk=True, hang=0.0):
        nonlocal low
        v0, v1 = vc - h / 2, vc + h / 2
        if v1 > top_max:
            d = v1 - top_max; v0 -= d; v1 -= d
        if v0 < 2.45 or u1 - u0 < 0.5:
            return
        col = shade(col_set[0] if first[0] else pick(rs, col_set), rs.uniform(0.9, 1.06))
        lb = kind == "lightbox" and first[0] and yaw == 0.0
        first[0] = False
        if lb:
            th = max(th, 0.17); frame = False
        if frame:
            rc = pick(rs, RUST)
            if OLD or yaw:
                rim(N, f, u0, u1, v0, v1, w, th, rc, yaw)
        wf = board(N, f, u0, u1, v0, v1, w, th, col, yaw)
        if frame and not (OLD or yaw):                        # real edge frame standing proud of the face (was a flat quad behind)
            PM.sign_frame(N, f, u0, u1, v0, v1, wf, rc)
        if lb:                                                # light box: light face inside a coloured border, then colour blocks on the face
            m = 0.05
            N.quad("paint", f.P(u0 + m, wf(u0 + m) + 0.01, v0 + m), f.P(u1 - m, wf(u1 - m) + 0.01, v0 + m), f.P(u1 - m, wf(u1 - m) + 0.01, v1 - m),
                   f.P(u0 + m, wf(u0 + m) + 0.01, v1 - m), f.dir(0, 1), None, col4((250, 246, 226)))
            marks(N, f, lambda uu: wf(uu) + 0.01, u0 + m, u1 - m, v0 + m, v1 - m, (250, 246, 226), rs)
        elif mk:
            marks(N, f, wf, u0, u1, v0, v1, col, rs)
        if w >= 0.3:
            if OLD or yaw:
                brackets(N, f, (u0 + 0.18, u1 - 0.18), v1 - 0.06, w, (60, 58, 56))
            else:
                PM.sign_brackets(N, f, (u0 + 0.18, u1 - 0.18), v0 + 0.06, w, (60, 58, 56))
        if hang > 0:                                          # two chains from the board above
            for u in (u0 + 0.1, u1 - 0.1):
                strip(N, "iron", f.P(u, w + th * 0.5, v1), f.P(u, w + th * 0.5, v1 + hang), 0.02, (70, 68, 66), f.dir(1, 0))
        low = min(low, v0)

    wA = max(min(Lr * rs.uniform(0.72, 0.98), 7.5), min(Lr, 1.2))
    uA0 = ua + (Lr - wA) * rs.random()
    hA = rs.uniform(0.5, 0.9); vA = gh - 0.5 + rs.uniform(-0.22, 0.25)
    wA_d = rs.uniform(0.1, 0.2)
    put(uA0, uA0 + wA, vA, hA, wA_d, rs.uniform(0.06, 0.1), frame=rs.random() < 0.4)
    ov = 0.25 if ua < 0.1 and ub > 0.0 else 0.0            # boards may overhang the lot end (they sit over the neighbour's board)
    if n >= 2:                                                # second board: higher or lower, narrower, shifted to one side
        wB = max(0.9, wA * rs.uniform(0.35, 0.65)); hB = rs.uniform(0.4, 0.8)
        side = rs.choice((-1, 1)); uB0 = (ua - ov) if side < 0 else (ub + ov - wB)
        vB = vA + rs.choice((-1, 1)) * (hA / 2 + hB / 2 - rs.uniform(0.1, 0.3))
        put(uB0, uB0 + wB, vB, hB, wA_d + rs.uniform(0.1, 0.2), rs.uniform(0.05, 0.09), frame=rs.random() < 0.3)
    if n >= 3:                                                # upper banner board over the first-floor sill zone
        wC = max(1.0, Lr * rs.uniform(0.4, 0.85)); uC0 = ua + (Lr - wC) * rs.random()
        put(uC0, uC0 + wC, gh + rs.uniform(0.35, 0.65), rs.uniform(0.35, 0.6), wA_d + rs.uniform(0.2, 0.3), rs.uniform(0.04, 0.07), mk=rs.random() < 0.6)
    if n >= 4:                                                # small hanging board under the fascia
        wD = rs.uniform(0.5, 1.0); uD0 = rs.uniform(ua + 0.2, max(ua + 0.21, ub - wD - 0.2))
        put(uD0, uD0 + wD, vA - hA / 2 - rs.uniform(0.28, 0.4), rs.uniform(0.3, 0.45), wA_d + rs.uniform(0.25, 0.4), 0.05, hang=0.3, mk=False)
    if n >= 5 and Lr > 2.8:                                   # angled board near a corner
        wE = rs.uniform(0.9, 1.5); sd = rs.choice((0, 1))
        uE0 = (ua + 0.1) if sd == 0 else (ub - wE - 0.1)
        put(uE0, uE0 + wE, gh + rs.uniform(-0.1, 0.3), rs.uniform(0.4, 0.65), 0.34, 0.05, yaw=rs.choice((-1, 1)) * rs.uniform(0.2, 0.34), frame=rs.random() < 0.5)
    return low


# ------------------------------------------------------------------ vertical blade signs + tarps
def blade(N, f, u, v1, hb, p0, p1, th, col, rs, accent=False):
    """Vertical blade sign sticking out of the wall: a tall board in a plane perpendicular to the wall, held by an arm."""
    v0 = max(2.35, v1 - hb)
    if v1 - v0 < 0.6:
        return
    ua, ub = u - th / 2, u + th / 2
    c, cs = col4(col), col4(shade(col, 0.85))
    squad(N, f, "paint", p0, p1, v0, v1, ua, c, -1.0)
    squad(N, f, "paint", p0, p1, v0, v1, ub, cs, 1.0)
    N.quad("paint", f.P(ua, p1, v0), f.P(ub, p1, v0), f.P(ub, p1, v1), f.P(ua, p1, v1), f.dir(0, 1), None, cs)
    hquad(N, f, "paint", ua, ub, p0, p1, v1, shade(col, 1.12), True)
    if accent:                                                  # vertical Hanoi sign: contrasting blocks on both faces (a tall panel + a lower block), no lettering
        ac = contrast(col, rs); m = 0.06; hh = v1 - v0
        for uu, sg in ((ua - 0.008, -1.0), (ub + 0.008, 1.0)):
            squad(N, f, "paint", p0 + m, p1 - m, v0 + hh * 0.34, v1 - 0.12, uu, ac, sg)
            squad(N, f, "paint", p0 + m, p1 - m, v0 + 0.1, v0 + hh * 0.24, uu, shade(ac, 0.9) if rs.random() < 0.5 else pick(rs, ACCENT), sg)
    elif rs.random() < 0.25:                                    # lighter panel on both faces (layered look, no lettering)
        k = rs.choice((0.88, 1.12)); m = 0.07
        for uu, sg in ((ua - 0.008, -1.0), (ub + 0.008, 1.0)):
            squad(N, f, "paint", p0 + m, p1 - m, v0 + 0.15, v1 - 0.15, uu, shade(col, k), sg)
    ac = pick(rs, RUST)
    if OLD:
        strip(N, "iron", f.P(u, 0.0, v1 + 0.5), f.P(u, p1 - 0.05, v1 + 0.04), 0.035, ac, f.dir(1, 0))
    else:                                                       # arm with a real section + top/bottom wall plates
        X = PG.Xf.wall(f, 0.0, 0.0, 0.0)
        PM.beam(N, X, "paint", (u, 0.005, v1 + 0.5), (u, p1 - 0.05, v1 + 0.04), 0.022, 0.022, ac)
        PG.bbox(N, X, "paint", u - 0.025, u + 0.025, 0.0, p0 + 0.01, v1 - 0.05, v1 - 0.01, ac)
        PG.bbox(N, X, "paint", u - 0.025, u + 0.025, 0.0, p0 + 0.01, v0 + 0.05, v0 + 0.09, ac)
    return v0


def tarp(N, f, u0, u1, vtop, dep, drop, col, rs, poles):
    """Plain canvas sheet sloping out from the wall, sagging in the middle; optional poles to the pavement."""
    um = (u0 + u1) / 2
    sag = rs.uniform(0.06, 0.16)
    c = shade(col, rs.uniform(0.9, 1.05)); c2 = shade(col, rs.uniform(0.82, 0.95))
    N.quad("cloth", f.P(u0, 0, vtop), f.P(um, 0, vtop), f.P(um, dep, vtop - drop - sag), f.P(u0, dep, vtop - drop), (0, 0, 1), None, col4(c))
    N.quad("cloth", f.P(um, 0, vtop), f.P(u1, 0, vtop), f.P(u1, dep, vtop - drop), f.P(um, dep, vtop - drop - sag), (0, 0, 1), None, col4(c2))
    ed = 0.16
    N.quad("cloth", f.P(u0, dep, vtop - drop), f.P(um, dep, vtop - drop - sag), f.P(um, dep, vtop - drop - sag - ed), f.P(u0, dep, vtop - drop - ed), f.dir(0, 1), None, col4(shade(col, 0.75)))
    N.quad("cloth", f.P(um, dep, vtop - drop - sag), f.P(u1, dep, vtop - drop), f.P(u1, dep, vtop - drop - ed), f.P(um, dep, vtop - drop - sag - ed), f.dir(0, 1), None, col4(shade(col, 0.75)))
    if poles:
        for u in (u0 + 0.04, u1 - 0.04):
            if OLD:
                strip(N, "iron", f.P(u, dep - 0.03, 0.0), f.P(u, dep - 0.03, vtop - drop), 0.035, (86, 80, 72), f.dir(1, 0))
            else:                                               # round steel pole on a small base
                X = PG.Xf.wall(f, 0.0, 0.0, 0.0)
                PG.rod(N, X, "iron", (u, dep - 0.03, 0.0), (u, dep - 0.03, vtop - drop), 0.018, 5, (86, 80, 72))
                PG.bbox(N, X, "paint", u - 0.06, u + 0.06, dep - 0.09, dep + 0.03, 0.0, 0.04, (110, 108, 104), skip=("-z",))


def flap(N, f, u0, u1, vtop, ln, col, rs):
    """Tarp / cloth hanging straight down from a board (3 columns with an uneven hem and slight folds)."""
    nc = 3; w = rs.uniform(0.02, 0.1)
    xs = [u0 + (u1 - u0) * k / nc for k in range(nc + 1)]
    fold = [0.0] + [rs.uniform(-0.05, 0.05) for _ in range(nc - 1)] + [0.0]
    hem = [ln * rs.uniform(0.85, 1.12) for _ in range(nc + 1)]
    for k in range(nc):
        cl = shade(col, 0.88 + 0.2 * ((k + (1 if fold[k] > fold[k + 1] else 0)) % 2))
        N.quad("cloth", f.P(xs[k], w + fold[k], vtop), f.P(xs[k + 1], w + fold[k + 1], vtop), f.P(xs[k + 1], w + fold[k + 1], vtop - hem[k + 1]),
               f.P(xs[k], w + fold[k], vtop - hem[k]), f.dir(0, 1), None, col4(cl))


# ------------------------------------------------------------------ plants
def foliage(N, x, y, z0, r, h, rs, bloom=False, n=6, rings=2):
    col = pick(rs, BLOOM) if bloom else pick(rs, GREEN)
    dome(N, "cloth", x, y, z0, r, h, n, shade(col, rs.uniform(0.85, 1.05)), rings)


def pot(N, x, y, z0, r, h, col, n=6):
    """Tapered pot with a rolled lip and soil (was an open cone)."""
    if OLD:
        cyl(N, "paint", x, y, z0, r, h, n, col, r_top=r * 1.18, cap=False)
        return
    X = PG.Xf((x, y, z0))
    rt = r * 1.18
    PG.lathe(N, X, "paint", [(r, 0.0), (rt, h - 0.04), (rt + 0.02, h - 0.03), (rt + 0.02, h), (rt - 0.01, h)], n,
             [shade(col, 0.8), col, shade(col, 1.08), shade(col, 1.08), shade(col, 0.9)])
    PG.disc(N, X, "paint", 0, 0, h - 0.04, rt - 0.01, n, (66, 50, 38))


def plant(N, f, u, w, rs, kind=None):
    """One pavement plant at wall frame (u, w): potted bush / small tree in a tub / planter box with 3 shrubs."""
    x, y, _ = f.P(u, w, 0.0)
    z0 = 0.02
    k = kind or rs.choices(["pot", "tub", "box"], [55, 25, 20])[0]
    if k == "pot":
        r = rs.uniform(0.14, 0.26); h = rs.uniform(0.28, 0.55)
        pot(N, x, y, z0, r, h, pick(rs, POT))
        foliage(N, x, y, z0 + h - 0.04, r * rs.uniform(1.5, 2.2), rs.uniform(0.35, 0.65), rs, rs.random() < 0.12, n=6, rings=1)
    elif k == "tub":
        r = rs.uniform(0.26, 0.38); h = rs.uniform(0.4, 0.6)
        pot(N, x, y, z0, r, h, pick(rs, POT))
        th = rs.uniform(0.7, 1.3)
        strip(N, "iron", (x, y, z0 + h - 0.04), (x, y, z0 + h + th - 0.1), 0.05, (84, 70, 56), (1, 0, 0))
        foliage(N, x, y, z0 + h + th - 0.1, rs.uniform(0.38, 0.6), rs.uniform(0.4, 0.65), rs, rs.random() < 0.15)
    else:
        ln = rs.uniform(0.9, 1.7); d = 0.3; hh = 0.34
        c = pick(rs, POT)
        u0, u1 = u - ln / 2, u + ln / 2
        N.quad("paint", f.P(u0, w + d / 2, z0), f.P(u1, w + d / 2, z0), f.P(u1, w + d / 2, z0 + hh), f.P(u0, w + d / 2, z0 + hh), f.dir(0, 1), None, col4(c))
        N.quad("paint", f.P(u0, w - d / 2, z0 + hh), f.P(u1, w - d / 2, z0 + hh), f.P(u1, w + d / 2, z0 + hh), f.P(u0, w + d / 2, z0 + hh), (0, 0, 1), None, col4(shade(c, 0.7)))
        for e in (u0, u1):
            N.quad("paint", f.P(e, w - d / 2, z0), f.P(e, w + d / 2, z0), f.P(e, w + d / 2, z0 + hh), f.P(e, w - d / 2, z0 + hh), f.dir(1 if e == u1 else -1, 0), None, col4(shade(c, 0.85)))
        nb = max(2, int(ln / 0.4))
        for k2 in range(nb):
            ux = u0 + ln * (k2 + 0.5) / nb
            px, py, _ = f.P(ux, w, 0.0)
            foliage(N, px, py, z0 + hh - 0.02, rs.uniform(0.2, 0.3), rs.uniform(0.3, 0.55), rs, rs.random() < 0.15, n=5, rings=1)


def pavement_plants(N, f, ua, ub, wmax, rs):
    """0-3 plants along the foot of the wall, in the open parts between the shop sides (not blocking the middle)."""
    spots = []
    L = ub - ua
    if L < 2.0:
        return 0
    cand = [ua + rs.uniform(0.3, 0.9), ub - rs.uniform(0.3, 0.9)]
    if L > 5.0:
        cand.append(ua + L * rs.uniform(0.35, 0.65))
    rs.shuffle(cand)
    n = rs.choices([1, 2, 3], [55, 33, 12])[0]
    for u in cand[:n]:
        plant(N, f, u, rs.uniform(0.35, wmax), rs)
        spots.append(u)
    return len(spots)


def balcony_plants(N, f, u0, u1, base, d, rs):
    with qcolors(N):
        _balcony_plants(N, f, u0, u1, base, d, rs)


def _balcony_plants(N, f, u0, u1, base, d, rs):
    """On a slab balcony: 2-4 small pots on the floor + a few hanging green strands over the rail."""
    if d < 0.45:
        return
    n = rs.randint(2, 3)
    for k in range(n):
        u = u0 + 0.25 + (u1 - u0 - 0.5) * (k + rs.uniform(0.2, 0.8)) / n
        w = rs.uniform(0.18, d - 0.22)
        x, y, _ = f.P(u, w, 0.0)
        r = rs.uniform(0.09, 0.15); h = rs.uniform(0.14, 0.26)
        pot(N, x, y, base + 0.1, r, h, pick(rs, POT), n=4)
        foliage(N, x, y, base + 0.1 + h - 0.02, r * rs.uniform(1.6, 2.4), rs.uniform(0.2, 0.45), rs, rs.random() < 0.15, n=5, rings=1)
    for _ in range(rs.choice((0, 1, 2))):
        u = rs.uniform(u0 + 0.2, u1 - 0.2); top = base + 0.98; ln = rs.uniform(0.3, 0.8)
        col = shade(pick(rs, GREEN), rs.uniform(0.8, 1.0))
        N.quad("cloth", f.P(u - 0.1, d + 0.03, top), f.P(u + 0.1, d + 0.03, top), f.P(u + 0.07, d + 0.05, top - ln), f.P(u - 0.07, d + 0.05, top - ln * 0.8), f.dir(0, 1), None, col4(col))


# ------------------------------------------------------------------ per front wall
# ---- POI ground-floor classes (pipeline/poi_facade.py; lot["poi"] 1 glass, 2 shutter, 3 eatery, 4 office, 5 hotel, 6 civic). D25: generic
# fronts only — no text, no brand colour pairs, nothing that names a trade. Own rng `rp` so typical lots keep their exact look.
ALU = (176, 178, 176)                 # aluminium frames
GLASS_C = (60, 76, 90)                # same tone as window glass (M_glass)
PLASTIC = [mute(c, 0.55, 0.9) for c in ((170, 70, 62), (70, 96, 150), (120, 136, 120), (176, 156, 96), (150, 150, 150))]   # faded stools, mixed per stack
NEUTRAL = [mute(c, 0.6, 1.0) for c in ((196, 194, 188), (150, 154, 156), (92, 96, 100), (176, 168, 152))]               # plain office / hotel boards


def mullions(N, f, ua, ub, v0, v1, pitch, col, w=0.06):
    n = max(1, int(round((ub - ua) / pitch)))
    for k in range(n + 1):
        u = ua + (ub - ua) * k / n
        wquad(N, f, "iron", u - 0.03, v0, u + 0.03, v1, w, col)
        squad(N, f, "iron", 0.0, w, v0, v1, u - 0.03, shade(col, 0.8), -1.0)
    return n


def stool_stack(N, f, u, w, k, col):
    """k plastic stools stacked: one tapered box each, 2.5 cm higher per stool."""
    for i in range(k):
        v0 = 0.02 + 0.025 * i
        board(N, f, u - 0.16, u + 0.16, v0, v0 + 0.42, w, 0.3, col)


def class_front(N, f, ua, ub, gh, clamp_top, rp, pc, H):
    """Near geometry for a POI-classed tube / tập thể ground floor between ua..ub (frame w = outward)."""
    top = gh - 0.95                                           # opening top (the painted shop band uses ~gh-0.95 .. gh-1.9)
    if pc == 1:                                               # glass shopfront: framed display, transom glass, plinth, one plain board
        mullions(N, f, ua, ub, 0.3, top, rp.uniform(1.0, 1.5), ALU)
        wquad(N, f, "iron", ua, 2.12, ub, 2.2, 0.065, ALU)
        wquad(N, f, "glass", ua, 2.2, ub, top, 0.03, GLASS_C)
        wquad(N, f, "paint", ua, 0.0, ub, 0.3, 0.07, (74, 74, 76)); hquad(N, f, "paint", ua, ub, 0.0, 0.07, 0.3, (90, 90, 92))
        board(N, f, ua + 0.05, ub - 0.05, top + 0.2, min(top + 0.75, gh - 0.1 if clamp_top is None else clamp_top - 0.1), 0.05, 0.08, pick(rp, NEUTRAL))
    elif pc == 2:                                             # roller shutter: hood box over the opening
        if OLD:
            board(N, f, ua + 0.05, ub - 0.05, top, top + 0.26, 0.02, 0.22, (128, 128, 124))
        else:
            PM.shutter_hood(N, f, ua + 0.05, ub - 0.05, top)
    elif pc == 3:                                             # open eatery: stools stacked by the piers, a low table, a blank menu board
        for u in (ua + 0.25, ub - 0.25)[:1 + (rp.random() < 0.6)]:
            stool_stack(N, f, u, 0.12, rp.choice((3, 4, 5)), pick(rp, PLASTIC))
        tu = rp.uniform(ua + 0.7, max(ua + 0.71, ub - 1.3))
        board(N, f, tu, tu + 0.6, 0.44, 0.48, 0.15, 0.45, (150, 150, 146))          # table top (front face + top)
        for uu in (tu + 0.04, tu + 0.52):
            wquad(N, f, "iron", uu, 0.0, uu + 0.04, 0.44, 0.55, (96, 96, 96))
        mu = rp.choice((ua + 0.55, ub - 1.05))
        board(N, f, mu - 0.04, mu + 0.54, 0.1, 1.02, 0.95, 0.03, (88, 70, 52))        # wooden rim
        board(N, f, mu, mu + 0.5, 0.16, 0.96, 0.98, 0.02, (46, 52, 50))               # dark slate, nothing written
    elif pc == 4:                                             # office / bank-like: full glazing, regular frames, plain neutral band
        wquad(N, f, "glass", ua, 0.15, ub, top, 0.03, GLASS_C)
        mullions(N, f, ua, ub, 0.15, top, 1.1, ALU)
        wquad(N, f, "iron", ua, 0.1, ub, 0.15, 0.065, ALU)
        board(N, f, ua + 0.05, ub - 0.05, top + 0.25, top + 0.62, 0.04, 0.08, pick(rp, NEUTRAL[:3]))
    elif pc == 5:                                             # hotel: glass entrance door, flat canopy on tie rods, tall blank blade sign
        cu = (ua + ub) / 2; dw = min(0.85, (ub - ua) / 2 - 0.1)
        wquad(N, f, "glass", cu - dw, 0.0, cu + dw, 2.4, 0.03, GLASS_C)
        mullions(N, f, cu - dw, cu + dw, 0.0, 2.4, dw, ALU)
        cw = min(1.4, (ub - ua) / 2); cd = rp.uniform(1.1, 1.6); cv = min(2.95, top + 0.05)
        board(N, f, cu - cw, cu + cw, cv, cv + 0.14, 0.02, cd, (82, 82, 84))
        for uu in (cu - cw + 0.1, cu + cw - 0.1):
            strip(N, "iron", f.P(uu, 0.0, cv + 1.0), f.P(uu, cd - 0.05, cv + 0.14), 0.03, (70, 70, 72), f.dir(1, 0))
        vt = min(H - 0.4, gh + rp.uniform(3.2, 4.6))
        if clamp_top is None and vt - gh > 1.5:
            blade(N, f, rp.choice((ua + 0.2, ub - 0.2)), vt, vt - gh - 0.2, 0.25, 0.9, 0.09, pick(rp, NEUTRAL), rp)


def walk_of(e, rg):
    """(pavement width in front of edge e [m], street name): nearest named road within 18 m minus its half carriageway; 0 = unknown."""
    d, q, nm = rg.nearest(((e["a"][0] + e["b"][0]) / 2, (e["a"][1] + e["b"][1]) / 2), 18.0)
    return (d - HALF[nm] if (q is not None and nm in HALF) else 0.0), nm


def edge_life(N, lot, e, f, runs, oq, clamp_top, rg, rs, awn_done):
    with qcolors(N):
        _edge_life(N, lot, e, f, runs, oq, clamp_top, rg, rs, awn_done)


def _edge_life(N, lot, e, f, runs, oq, clamp_top, rg, rs, awn_done):
    """Everything D28 puts on one front wall (a shopfront): returns nothing. oq = density factor (1 in the Old Quarter core)."""
    from bldg import T_TUBE, T_OLD, T_TT, T_FR, GHT
    typ = lot["typ"]
    L = e["L"]
    gh = GHT[typ]
    if L < 2.6 or not runs:
        return
    ground = [(a, b, v0) for a, b, v0 in runs if v0 < 1.0 and b - a >= 2.2]
    if not ground:
        return
    ua, ub, _ = max(ground, key=lambda r: r[1] - r[0])
    ua, ub = max(ua, 0.0) + 0.12, min(ub, L) - 0.12
    if ub - ua < 2.0:
        return
    shop = typ in (T_TUBE, T_TT) or (typ == T_OLD and rs.random() < 0.4)
    pc = lot.get("poi", 0)
    spec = FS.shop_spec(lot, None, oq)                        # [shopfront] resolved shop / awning / signage + data colours (facadestyle.shop_spec)
    walk, _nm = walk_of(e, rg)
    top_op = gh - 0.95
    kind = spec["shop"] if (pc == 0 and typ in (T_TUBE, T_TT)) else None
    gr = random.Random(int(lot["seed"] * 1000) + 8101 + 17 * e["i"])      # goods / shutter stream (own: the rest of the street life does not move)
    if pc == 6:                                               # civic POI (school / temple / museum): plain front, no boards or tarps
        shop = False
    elif pc and typ in (T_TUBE, T_TT):
        class_front(N, f, ua, ub, gh, clamp_top, random.Random(int(lot["seed"] * 1000) + 6007 + 17 * e["i"]), pc, lot["H"])
        if pc in (1, 4, 5):                                   # glass / office / hotel: tidy front, no stacked boards / tarps / flaps
            shop = False
    elif kind == "open-goods" and clamp_top is None:
        SHOP.open_goods(N, f, ua, ub, top_op, gr, spec["goods"], walk, spec["hot"])
    elif kind == "closed-shutter" and clamp_top is None:
        SHOP.closed_shutter(N, f, ua, ub, top_op, gr, spec["shutter_colour"])
    elif kind == "cafe":
        class_front(N, f, ua, ub, gh, clamp_top, gr, 3, lot["H"])
    elif kind == "office":
        class_front(N, f, ua, ub, gh, clamp_top, gr, 4, lot["H"])
        shop = False
    elif kind == "none":
        shop = False
    sk = spec["signage"]
    want_sign = sk != "none" and pc not in (1, 4, 5, 6) and (typ in (T_TUBE, T_TT) or (typ == T_OLD and shop))
    dc = spec["sign_colour"]
    base = dc if dc else pick(rs, BOARD)
    col_set = [base, base, pick(rs, BOARD), base]
    low = 9.0
    if want_sign:
        low = sign_stack(N, f, ua, ub, gh, clamp_top, rs, col_set, sk)
        # vertical blade signs: a Hanoi tube shop's tall board (vertical) or 0-3 small ones along the wall, different heights and depths
        if sk == "vertical" and L >= 2.8:
            nb = rs.choice((1, 1, 2))
        else:
            nb = rs.choices([0, 1, 2, 3], [30, 40, 22, 8])[0] if L >= 2.8 else 0
        slots = [ua + rs.uniform(0.1, 0.25), ub - rs.uniform(0.1, 0.25), (ua + ub) / 2 + rs.uniform(-0.5, 0.5)]
        rs.shuffle(slots)
        for u in slots[:nb]:
            if sk == "vertical":
                top = min(gh + rs.uniform(1.8, 3.2), lot["H"] - 0.4); hb = rs.uniform(2.0, 3.2); p0 = rs.uniform(0.12, 0.2); p1 = p0 + rs.uniform(0.38, 0.6)
            else:
                top = gh + rs.uniform(-0.55, 1.5); hb = rs.uniform(1.0, 2.3); p0 = rs.uniform(0.2, 0.35); p1 = p0 + rs.uniform(0.3, 0.55)
            if clamp_top is not None:
                top = min(top, clamp_top - 0.1)
            blade(N, f, u, top, hb, p0, p1 + rs.uniform(0.0, 0.3), rs.uniform(0.05, 0.1), shade(pick(rs, col_set), rs.uniform(0.9, 1.05)), rs, accent=(sk == "vertical" or rs.random() < 0.5))
    # tarps at different heights (a lot with a striped awning keeps just that)
    ac_ok = not ("awning" in spec["explicit"] and spec["awning"] == "none")
    if shop and ac_ok and not awn_done and rs.random() < 0.5 * min(1.0, oq + 0.2):
        for k in range(rs.choice((1, 1, 2))):
            wd = rs.uniform(1.6, max(1.7, (ub - ua) * 0.8)); u0 = rs.uniform(ua, max(ua, ub - wd))
            vt = gh - rs.uniform(0.35, 1.5) - 0.5 * k
            if clamp_top is not None:
                vt = min(vt, clamp_top - 0.1)
            if vt > 2.4:
                tarp(N, f, u0, min(ub, u0 + wd), vt, min(rs.uniform(0.9, 1.7), max(0.5, walk - 0.3) if walk > 0 else 1.2), rs.uniform(0.3, 0.55), spec["awning_colour"] or pick(rs, CANVAS), rs, rs.random() < 0.5)
    if shop and low < 9.0 and rs.random() < 0.3:                   # cloth flap / banner hanging from the lowest board
        wf = rs.uniform(0.7, 1.6); u0 = rs.uniform(ua + 0.2, max(ua + 0.21, ub - wf - 0.2))
        if low - 1.0 > 1.9:
            flap(N, f, u0, u0 + wf, low, rs.uniform(0.5, 1.0), pick(rs, CANVAS), rs)
    # greenery on the pavement in front (needs a real pavement width)
    if walk >= 1.15 and typ != T_FR:
        if rs.random() < 0.3 * oq + 0.06:
            pavement_plants(N, f, ua, ub, min(1.0, walk - 0.6), rs)
