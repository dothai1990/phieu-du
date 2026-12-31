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
from groundgen import ROADS, road_w

HALF = {}          # street name -> largest half carriageway width (m); filled by set_roads (build_city), else no pavement plants


def set_roads(roads):
    HALF.clear()
    for r in roads:
        if r["hw"] in ROADS and r["name"]:                  # unnamed roads get no entry (no shared None key)
            HALF[r["name"]] = max(HALF.get(r["name"], 0.0), road_w(r) / 2)


def mute(c, s=0.5, v=0.9):
    g = 0.30 * c[0] + 0.59 * c[1] + 0.11 * c[2]
    return tuple(max(0, min(255, int((g + (x - g) * s) * v))) for x in c[:3])


# 2026-12-30 weathered signs: sun-faded paint / old decals (was saturated colour blocks, the biggest "fake" tell in the Old Quarter). Duplicates = weight.
# Still no lettering (D25): boards get a frame, a bleached-top / dirty-bottom gradient, drip streaks and rows of small abstract chips.
BOARD = [(164, 52, 44), (164, 52, 44), (150, 66, 50), (112, 42, 46), (202, 166, 72), (214, 194, 138), (60, 92, 136), (44, 60, 92),
         (146, 168, 180), (212, 208, 196), (212, 208, 196), (216, 204, 176), (216, 204, 176), (58, 104, 82), (108, 112, 80), (184, 108, 56),
         (62, 112, 110), (86, 62, 46), (54, 54, 56), (140, 142, 138)]
ACCENT = [(212, 208, 196), (202, 166, 72), (156, 50, 42), (58, 90, 132)]
TRIM = [(170, 172, 168), (170, 172, 168), (62, 60, 58), (108, 76, 56), (206, 202, 192)]   # aluminium / dark iron / rust / white frames
BLEACH = (228, 222, 204)
DIRT = (84, 72, 58)
RUST = [mute(c, 0.55, 0.95) for c in ((110, 66, 44), (92, 52, 40), (60, 58, 56), (120, 84, 56), (74, 84, 78))]
CANVAS = [mute(c, 0.4, 0.92) for c in ((176, 168, 148), (130, 146, 150), (186, 180, 168))] + [mute(c, 0.62, 0.9) for c in ((44, 96, 176), (200, 60, 50), (232, 190, 50), (60, 130, 90), (232, 120, 40))]   # canvas + faded tarps
POT = [mute(c, 0.6, 0.95) for c in ((168, 94, 66), (168, 94, 66), (150, 148, 142), (206, 202, 192), (62, 96, 132), (46, 46, 46), (176, 120, 80))]
GREEN = [(62, 96, 44), (80, 114, 50), (98, 126, 58), (50, 82, 40), (112, 134, 64), (70, 104, 58), (56, 90, 36)]
BLOOM = [mute(c, 0.8, 0.95) for c in ((206, 84, 120), (214, 70, 58), (232, 190, 70), (224, 214, 206))]


def mix(a, b, k):
    return tuple(int(a[i] + (b[i] - a[i]) * k) for i in range(3))


def fade(c, rs):
    """Sun / dust fade of one board colour (data colours come in saturated)."""
    g = 0.30 * c[0] + 0.59 * c[1] + 0.11 * c[2]
    s = rs.uniform(0.68, 0.86)
    return tuple(max(0, min(255, int((g + (x - g) * s) * 0.92 + 8))) for x in c[:3])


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


def lum(c):
    return 0.30 * c[0] + 0.59 * c[1] + 0.11 * c[2]


def contrast(col, rs):
    """Faded ink that reads on `col`: cream / mustard on dark boards, red / navy / green on light ones."""
    if lum(col) < 140:
        return (214, 206, 180) if rs.random() < 0.68 else (208, 176, 88)
    return pick(rs, ((150, 44, 38), (150, 44, 38), (44, 62, 100), (40, 84, 62)))


def chips(N, f, wf, u0, u1, v, ch, ink, rs, e=0.02):
    """A row of small irregular chips grouped like words (never letter shapes): reads as sign writing from the street, says nothing."""
    u, k, word = u0, 0, rs.randint(2, 4)
    while u < u1 - ch * 0.4:
        cw = min(ch * rs.uniform(0.5, 1.05), u1 - u)
        top = v + ch * rs.uniform(0.82, 1.0)
        sl = cw * rs.uniform(-0.12, 0.18)
        c = col4(shade(ink, rs.uniform(0.92, 1.06)))
        N.quad("paint", f.P(u, wf(u) + e, v), f.P(u + cw, wf(u + cw) + e, v), f.P(u + cw + sl, wf(u + cw) + e, top), f.P(u + sl, wf(u) + e, top), f.dir(0, 1), None, c)
        k += 1
        u += cw + ch * (0.55 if k % word == 0 else 0.2)


def marks(N, f, wf, u0, u1, v0, v1, col, rs):
    """Abstract sign layout on a panel: headline chips + a thin second line, or a logo diamond + chips, or a coloured foot band. No lettering (D25)."""
    h, w = v1 - v0, u1 - u0
    ink = mix(contrast(col, rs), col, rs.uniform(0.12, 0.36))      # worn paint: never a crisp contrast

    def blk(a0, a1, b0, b1, c, e=0.02):
        N.quad("paint", f.P(a0, wf(a0) + e, b0), f.P(a1, wf(a1) + e, b0), f.P(a1, wf(a1) + e, b1), f.P(a0, wf(a0) + e, b1), f.dir(0, 1), None, col4(c))
    if h < 0.28 or w < 0.6:
        chips(N, f, wf, u0 + w * 0.14, u1 - w * 0.14, v0 + h * 0.3, h * 0.38, ink, rs)
        return
    mode = rs.choices((0, 1, 2, 3), (45, 27, 18, 10))[0]
    a, b = u0 + w * 0.1, u1 - w * 0.1
    if mode == 1:                                             # logo diamond on the left, writing to its right
        r = min(h * 0.3, w * 0.12); cu, cv = u0 + 0.06 + r, v0 + h / 2
        c = col4(mix(pick(rs, ACCENT), col, 0.15))
        N.quad("paint", f.P(cu - r, wf(cu) + 0.02, cv), f.P(cu, wf(cu) + 0.02, cv - r), f.P(cu + r, wf(cu) + 0.02, cv), f.P(cu, wf(cu) + 0.02, cv + r), f.dir(0, 1), None, c)
        a = cu + r + 0.08
    elif mode == 2:                                           # coloured foot band with a thin light line on it
        band = mix(pick(rs, ACCENT), DIRT, 0.12)
        blk(u0 + 0.02, u1 - 0.02, v0 + 0.02, v0 + h * 0.27, band, 0.017)
        blk(u0 + w * rs.uniform(0.15, 0.3), u1 - w * rs.uniform(0.15, 0.35), v0 + h * 0.11, v0 + h * 0.16, mix(band, contrast(band, rs), 0.8), 0.024)
    if mode == 3:                                             # two plain lines
        for bv in (0.58, 0.28):
            x = a + w * rs.uniform(0.0, 0.2)
            blk(x, b - w * rs.uniform(0.0, 0.2), v0 + h * bv, v0 + h * (bv + 0.1), mix(ink, col, 0.1))
        return
    ch = min(h * rs.uniform(0.24, 0.38), 0.24)
    span = min((b - a) * rs.uniform(0.7, 0.98), ch * rs.uniform(11.0, 15.0))     # long fascias: the writing stops short
    s0 = a + (b - a - span) * 0.5
    vh = v0 + h * (0.46 if mode != 2 else 0.42)
    chips(N, f, wf, s0, s0 + span, vh, ch, ink, rs)
    if h >= 0.45 and mode != 2:                               # second line: thin broken bar
        x, end, vs = s0 + span * rs.uniform(0.0, 0.15), s0 + span * rs.uniform(0.75, 1.0), v0 + h * 0.2
        c = mix(ink, col, 0.22)
        for _ in range(rs.randint(2, 3)):
            seg = (end - x) * rs.uniform(0.35, 0.6)
            blk(x, x + seg, vs, vs + h * 0.075, c)
            x += seg + 0.05


def dress(N, f, wf, u0, u1, v0, v1, col, rs, lightbox=False, writing=True):
    """The printed face of a board over its frame (which is the board itself): inset panel with a bleached top and dirty foot (vertex colours, no extra
    triangles), abstract writing, sometimes rain / rust drip streaks."""
    h, w = v1 - v0, u1 - u0
    m = min(0.07 if lightbox else rs.uniform(0.02, 0.055), h * 0.14)
    if lightbox:                                              # backlit plastic face: milky, yellowed
        col = mix((226, 220, 200), col, rs.uniform(0.0, 0.14))
    top = [mix(col, BLEACH, rs.uniform(0.06, 0.3)) for _ in range(2)]
    foot = [mix(col, DIRT, rs.uniform(0.12, 0.42)) for _ in range(2)]
    a0, a1, b0, b1 = u0 + m, u1 - m, v0 + m, v1 - m
    N.quad("paint", f.P(a0, wf(a0) + 0.01, b0), f.P(a1, wf(a1) + 0.01, b0), f.P(a1, wf(a1) + 0.01, b1), f.P(a0, wf(a0) + 0.01, b1), f.dir(0, 1), None,
           [col4(foot[0]), col4(foot[1]), col4(top[1]), col4(top[0])])
    if writing:
        if lightbox:                                          # writing on a lightbox is in the board's own colour
            marks(N, f, lambda uu: wf(uu) + 0.004, a0, a1, b0, b1, (220, 214, 196), rs)
        else:
            marks(N, f, wf, a0, a1, b0, b1, col, rs)
    if rs.random() < 0.55 and w > 0.5:                        # drip streaks from the top edge
        for _ in range(rs.choice((1, 1, 2, 3))):
            x = rs.uniform(a0, a1 - 0.06); wd = rs.uniform(0.015, 0.045); ln = h * rs.uniform(0.3, 0.8)
            c = col4(mix(col, DIRT, rs.uniform(0.22, 0.45)))
            N.tri_hint("paint", [f.P(x, wf(x) + 0.026, v1 - m), f.P(x + wd, wf(x) + 0.026, v1 - m), f.P(x + wd * 0.6, wf(x) + 0.026, v1 - m - ln)],
                       [(0, 0)] * 3, [c, c, col4(mix(col, DIRT, 0.12))], f.dir(0, 1))


def rim(N, f, u0, u1, v0, v1, w, th, col, yaw=0.0):
    """Thin rusty/painted frame seen around a board: one iron quad slightly larger than the board, sunk into its depth."""
    s = (u1 - u0) / 2.0 * math.sin(yaw)
    wl, wr = max(0.04, w - s) + th * 0.5, max(0.04, w + s) + th * 0.5
    m = 0.045
    N.quad("iron", f.P(u0 - m, wl, v0 - m), f.P(u1 + m, wr, v0 - m), f.P(u1 + m, wr, v1 + m), f.P(u0 - m, wl, v1 + m), f.dir(0, 1), None, col4(col))


def brackets(N, f, us, v, w, col):
    for u in us[:1]:
        strip(N, "iron", f.P(u, 0.0, v), f.P(u, w, v), 0.035, col, (0, 0, 1))


def struts(N, f, us, v, w, col):
    """Flat-bar arm + diagonal under a board (8 triangles for two; the modelled L-brackets were ~70 and hardly seen)."""
    for u in us:
        strip(N, "iron", f.P(u, 0.0, v), f.P(u, w, v), 0.035, col, f.dir(1, 0))
        strip(N, "iron", f.P(u, 0.0, v - 0.3), f.P(u, w * 0.8, v - 0.01), 0.025, col, f.dir(1, 0))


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
        dr = random.Random(rs.getrandbits(32))              # weathering stream of this board (keeps the layout stream short)
        col = fade(col_set[0] if first[0] else pick(rs, col_set), dr)
        lb = yaw == 0.0 and h >= 0.45 and ((kind == "lightbox" and first[0]) or dr.random() < 0.14)
        first[0] = False
        if lb:
            th = max(th, 0.17); frame = False
        trim = pick(dr, TRIM) if (frame or lb or dr.random() < 0.45) else shade(col, 0.66)
        if OLD:
            trim = col
        wf = board(N, f, u0, u1, v0, v1, w, th, trim, yaw)
        dress(N, f, wf, u0, u1, v0, v1, col, dr, lightbox=lb, writing=mk or dr.random() < 0.5)
        if frame and not (OLD or yaw):                        # projecting top cap: a small rain lip that throws a shadow on the face
            X = PG.Xf.wall(f, 0.0, 0.0, 0.0)
            PG.bbox(N, X, "paint", u0 - 0.035, u1 + 0.035, min(wf(u0), wf(u1)) - 0.05, max(wf(u0), wf(u1)) + 0.075, v1, v1 + 0.035, shade(trim, 0.9), skip=("-y", "-z"))
        if w >= 0.3:
            if OLD or yaw:
                brackets(N, f, (u0 + 0.18, u1 - 0.18), v1 - 0.06, w, (60, 58, 56))
            else:
                struts(N, f, (u0 + 0.18, u1 - 0.18), v0 + 0.06, w, (60, 58, 56))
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
    dr = random.Random(rs.getrandbits(32))
    col = fade(col, dr)
    trim = pick(dr, TRIM) if dr.random() < 0.7 else shade(col, 0.66)
    c, cs = col4(trim), col4(shade(trim, 0.85))
    squad(N, f, "paint", p0, p1, v0, v1, ua, c, -1.0)
    squad(N, f, "paint", p0, p1, v0, v1, ub, cs, 1.0)
    N.quad("paint", f.P(ua, p1, v0), f.P(ub, p1, v0), f.P(ub, p1, v1), f.P(ua, p1, v1), f.dir(0, 1), None, cs)
    hquad(N, f, "paint", ua, ub, p0, p1, v1, shade(trim, 1.12), True)
    m, hh = 0.04, v1 - v0
    top, foot = mix(col, BLEACH, dr.uniform(0.08, 0.3)), mix(col, DIRT, dr.uniform(0.15, 0.4))
    ink = contrast(col, dr)
    q0, q1 = p0 + m, p1 - m
    n = max(2, min(5, int(hh / max(0.24, (q1 - q0) * 0.8))))            # one column of chips, top to bottom (vertical Hanoi sign)
    step = (hh - 0.24) / n
    rows = [(v1 - 0.12 - (k + 1) * step + step * 0.18, step * dr.uniform(0.55, 0.78), (q1 - q0) * dr.uniform(0.42, 0.7)) for k in range(n)]
    for uu, sg in ((ua - 0.008, -1.0), (ub + 0.008, 1.0)):
        worn = mix(ink, col, 0.1 if accent else 0.32)
        N.quad("paint", f.P(uu, q0, v0 + m), f.P(uu, q1, v0 + m), f.P(uu, q1, v1 - m), f.P(uu, q0, v1 - m), f.dir(sg, 0), None,
               [col4(foot), col4(foot), col4(top), col4(top)])
        x = uu + sg * 0.008
        for b0, bh, bw in rows:
            a0 = (q0 + q1 - bw) / 2 + dr.uniform(-0.02, 0.02)
            N.quad("paint", f.P(x, a0, b0), f.P(x, a0 + bw, b0), f.P(x, a0 + bw * dr.uniform(0.85, 1.08), b0 + bh), f.P(x, a0, b0 + bh * dr.uniform(0.85, 1.05)),
                   f.dir(sg, 0), None, col4(worn))
    ac = pick(rs, RUST)
    if OLD:
        strip(N, "iron", f.P(u, 0.0, v1 + 0.5), f.P(u, p1 - 0.05, v1 + 0.04), 0.035, ac, f.dir(1, 0))
    else:                                                       # stay wire from the wall + two flat arms into the sign
        strip(N, "iron", f.P(u, 0.0, v1 + 0.5), f.P(u, p1 - 0.05, v1 + 0.02), 0.03, ac, f.dir(1, 0))
        for v in (v1 - 0.03, v0 + 0.07):
            strip(N, "iron", f.P(u, 0.0, v), f.P(u, p0 + 0.01, v), 0.045, ac, f.dir(1, 0))
    return v0


def tarp(N, f, u0, u1, vtop, dep, drop, col, rs, poles):
    """Plain canvas sheet sloping out from the wall, sagging in the middle; optional poles to the pavement."""
    um = (u0 + u1) / 2
    sag = rs.uniform(0.06, 0.16)
    c = shade(col, rs.uniform(0.9, 1.05)); c2 = shade(col, rs.uniform(0.82, 0.95))
    N.quad("cloth", f.P(u0, 0, vtop), f.P(um, 0, vtop), f.P(um, dep, vtop - drop - sag), f.P(u0, dep, vtop - drop), (0, 0, 1), None, [col4(c), col4(c), col4(mix(c, DIRT, 0.3)), col4(mix(c, DIRT, 0.18))])
    N.quad("cloth", f.P(um, 0, vtop), f.P(u1, 0, vtop), f.P(u1, dep, vtop - drop), f.P(um, dep, vtop - drop - sag), (0, 0, 1), None, [col4(c2), col4(c2), col4(mix(c2, DIRT, 0.14)), col4(mix(c2, DIRT, 0.32))])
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
def leaves(N, x, y, z, rx, rz, n, size, rs, col=None, bloom=False, soil=None):
    """A crown of separate pointed leaves (one diamond each, 2 triangles, double-sided cloth) on an ellipsoid shell around a small dark core:
    ragged silhouette with gaps, light on top, dark inside. Replaces the green cone / dome "toy" foliage (2026-12-30)."""
    col = col or pick(rs, GREEN)
    bl = pick(rs, BLOOM) if bloom else None
    a0 = rs.uniform(0.0, 6.28)
    if soil is not None:                                       # three woody stems from the soil into the crown (no floating bush)
        for j in range(3):
            a = a0 + j * 2.1
            strip(N, "cloth", (x + math.cos(a) * 0.02, y + math.sin(a) * 0.02, soil), (x + math.cos(a) * rx * 0.5, y + math.sin(a) * rx * 0.5, z + rz * 0.15),
                  0.018, (88, 74, 52), (-math.sin(a), math.cos(a), 0))
    core = max(5, n // 3)                                      # broad dark leaves inside (volume without a solid shape)
    for j in range(n + core):
        inner = j >= n
        k, m = (j - n, core) if inner else (j, n)
        a = a0 + j * 2.39996 + rs.uniform(-0.3, 0.3)
        t = 1.0 - 1.55 * (k + 0.5) / m                          # +1 top .. -0.55 bottom
        ring = math.sqrt(max(0.0, 1.0 - t * t))
        rr = rs.uniform(0.2, 0.55) if inner else rs.uniform(0.6, 1.08)
        dx, dy = math.cos(a) * ring, math.sin(a) * ring
        px, py, pz = x + dx * rx * rr, y + dy * rx * rr, z + t * rz * rr
        ax, ay, az = dx + rs.uniform(-0.5, 0.5), dy + rs.uniform(-0.5, 0.5), rs.uniform(-0.55, 0.75)     # leaf axis
        L = math.sqrt(ax * ax + ay * ay + az * az) or 1.0
        ln = size * rs.uniform(0.75, 1.3) * (1.3 if inner else 1.0) / L
        ax, ay, az = ax * ln, ay * ln, az * ln
        sx, sy = -ay, ax
        sl = math.sqrt(sx * sx + sy * sy) or 1.0
        wd = size * (0.55 if inner else 0.4)
        sx, sy, sz = sx / sl * wd, sy / sl * wd, rs.uniform(-0.6, 0.6) * wd
        if bl and not inner and k < n * 0.6 and rs.random() < 0.3:
            c = bl
        elif inner:
            c = shade(col, rs.uniform(0.5, 0.7))
        else:
            c = shade(col, 0.72 + 0.42 * max(0.0, t) + rs.uniform(-0.1, 0.16))
        N.quad("cloth", (px - ax * 0.5, py - ay * 0.5, pz - az * 0.5), (px + sx, py + sy, pz + sz), (px + ax * 0.5, py + ay * 0.5, pz + az * 0.5),
               (px - sx, py - sy, pz - sz), (dx, dy, 0.6), None, col4(c))


def blades(N, x, y, z, n, ln, rs):
    """Strap leaves arching out of the soil (snake plant / dracaena look): 2 triangles per leaf."""
    col = pick(rs, GREEN)
    a0 = rs.uniform(0.0, 6.28)
    for k in range(n):
        a = a0 + k * 2.39996
        lk = ln * rs.uniform(0.6, 1.15); out = rs.uniform(0.15, 0.7)
        dx, dy = math.cos(a), math.sin(a)
        mx, my, mz = x + dx * lk * out * 0.45, y + dy * lk * out * 0.45, z + lk * 0.62
        tip = (x + dx * lk * out, y + dy * lk * out, z + lk * (1.0 - out * 0.45))
        sx, sy = -dy * 0.028, dx * 0.028
        c = col4(shade(col, rs.uniform(0.85, 1.25)))
        N.quad("cloth", (x, y, z), (mx + sx, my + sy, mz), tip, (mx - sx, my - sy, mz), (dx, dy, 0.5), None, c)


def pot(N, x, y, z0, r, h, col, n=6):
    """Tapered pot with a rim and soil."""
    if OLD:
        cyl(N, "paint", x, y, z0, r, h, n, col, r_top=r * 1.18, cap=False)
        return
    X = PG.Xf((x, y, z0))
    rt = r * 1.18
    PG.lathe(N, X, "paint", [(r, 0.0), (rt + 0.012, h), (rt - 0.02, h)], n, [shade(col, 0.66), shade(col, 1.04), shade(col, 1.12)])
    PG.disc(N, X, "paint", 0, 0, h - 0.035, rt - 0.015, n, (66, 50, 38))


def plant(N, f, u, w, rs, kind=None):
    """One pavement plant at wall frame (u, w): potted bush / strap-leaf pot / small tree in a tub / planter or foam box with shrubs."""
    x, y, _ = f.P(u, w, 0.0)
    z0 = 0.02
    k = kind or rs.choices(["pot", "strap", "tub", "box"], [42, 18, 22, 18])[0]
    if k == "pot":
        r = rs.uniform(0.13, 0.22); h = rs.uniform(0.26, 0.5)
        pot(N, x, y, z0, r, h, pick(rs, POT))
        cr = r * rs.uniform(1.4, 2.0); ch = rs.uniform(0.18, 0.34)
        leaves(N, x, y, z0 + h + ch * 0.4, cr, ch, 32, 0.15, rs, bloom=rs.random() < 0.14, soil=z0 + h - 0.05)
    elif k == "strap":
        r = rs.uniform(0.12, 0.2); h = rs.uniform(0.25, 0.45)
        pot(N, x, y, z0, r, h, pick(rs, POT))
        blades(N, x, y, z0 + h - 0.05, rs.randint(14, 18), rs.uniform(0.4, 0.75), rs)
    elif k == "tub":
        r = rs.uniform(0.24, 0.34); h = rs.uniform(0.36, 0.55)
        pot(N, x, y, z0, r, h, pick(rs, POT))
        th = rs.uniform(0.6, 1.2)
        col = pick(rs, GREEN)
        lean = rs.uniform(-0.1, 0.1)
        strip(N, "iron", (x, y, z0 + h - 0.04), (x + lean, y, z0 + h + th), 0.045, (92, 76, 58), (1, 0, 0))
        strip(N, "iron", (x, y, z0 + h - 0.04), (x + lean, y, z0 + h + th), 0.045, (92, 76, 58), (0, 1, 0))
        cr = rs.uniform(0.3, 0.46); ch = rs.uniform(0.24, 0.38)
        leaves(N, x + lean, y, z0 + h + th + ch * 0.2, cr, ch, 34, 0.17, rs, col, rs.random() < 0.15)
        leaves(N, x + lean * 0.5 + rs.uniform(-0.15, 0.15), y + rs.uniform(-0.1, 0.1), z0 + h + th * 0.55, cr * 0.6, ch * 0.6, 12, 0.14, rs, col)
    else:
        ln = rs.uniform(0.8, 1.5); d = 0.3; hh = rs.uniform(0.24, 0.34)
        foam = rs.random() < 0.45                             # white styrofoam box, a Hanoi pavement garden
        c = (214, 214, 206) if foam else pick(rs, POT)
        u0, u1 = u - ln / 2, u + ln / 2
        low = shade(c, 0.66)
        N.quad("paint", f.P(u0, w + d / 2, z0), f.P(u1, w + d / 2, z0), f.P(u1, w + d / 2, z0 + hh), f.P(u0, w + d / 2, z0 + hh), f.dir(0, 1), None,
               [col4(low), col4(low), col4(c), col4(c)])
        N.quad("paint", f.P(u0, w - d / 2, z0 + hh), f.P(u1, w - d / 2, z0 + hh), f.P(u1, w + d / 2, z0 + hh), f.P(u0, w + d / 2, z0 + hh), (0, 0, 1), None, col4((66, 50, 38)))
        for e in (u0, u1):
            N.quad("paint", f.P(e, w - d / 2, z0), f.P(e, w + d / 2, z0), f.P(e, w + d / 2, z0 + hh), f.P(e, w - d / 2, z0 + hh), f.dir(1 if e == u1 else -1, 0), None, col4(shade(c, 0.85)))
        nb = max(2, int(ln / 0.42))
        for k2 in range(nb):
            ux = u0 + ln * (k2 + 0.5) / nb + rs.uniform(-0.05, 0.05)
            px, py, _ = f.P(ux, w, 0.0)
            if rs.random() < 0.3:
                blades(N, px, py, z0 + hh - 0.02, 7, rs.uniform(0.25, 0.45), rs)
            else:
                ch = rs.uniform(0.1, 0.24)
                leaves(N, px, py, z0 + hh + ch * 0.35, rs.uniform(0.15, 0.24), ch, 16, 0.125, rs, bloom=rs.random() < 0.15)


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
        ch = rs.uniform(0.1, 0.22)
        leaves(N, x, y, base + 0.1 + h + ch * 0.35, r * rs.uniform(1.4, 2.0), ch, 11, 0.11, rs, bloom=rs.random() < 0.15)
    for _ in range(rs.choice((0, 1, 2))):
        u = rs.uniform(u0 + 0.2, u1 - 0.2); top = base + 0.98; ln = rs.uniform(0.3, 0.8)
        col = shade(pick(rs, GREEN), rs.uniform(0.8, 1.0))
        n2 = max(4, int(ln / 0.09))                            # hanging vine: small leaves zig-zagging down, not a flat strip
        for k in range(n2):
            uu = u + rs.uniform(-0.09, 0.09); v = top - ln * k / n2; sd = 1 if k % 2 else -1
            N.quad("cloth", f.P(uu, d + 0.04, v), f.P(uu + sd * 0.05, d + 0.06, v - 0.03), f.P(uu + sd * 0.03, d + 0.05, v - 0.12), f.P(uu - sd * 0.025, d + 0.04, v - 0.055),
                   f.dir(0, 1), None, col4(shade(col, rs.uniform(0.85, 1.3))))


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


def plain_board(N, f, u0, u1, v0, v1, w, th, col):
    """Office / glass shopfront board: metal frame, weathered face, writing only as two thin lines."""
    if v1 - v0 < 0.15 or u1 - u0 < 0.4:
        return
    dr = random.Random(int((u0 * 7.0 + v0 * 131.0 + (u1 - u0) * 977.0) * 1000))
    wf = board(N, f, u0, u1, v0, v1, w, th, pick(dr, TRIM))
    dress(N, f, wf, u0, u1, v0, v1, col, dr, writing=dr.random() < 0.6)


def class_front(N, f, ua, ub, gh, clamp_top, rp, pc, H):
    """Near geometry for a POI-classed tube / tập thể ground floor between ua..ub (frame w = outward)."""
    top = gh - 0.95                                           # opening top (the painted shop band uses ~gh-0.95 .. gh-1.9)
    if pc == 1:                                               # glass shopfront: framed display, transom glass, plinth, one plain board
        mullions(N, f, ua, ub, 0.3, top, rp.uniform(1.0, 1.5), ALU)
        wquad(N, f, "iron", ua, 2.12, ub, 2.2, 0.065, ALU)
        wquad(N, f, "glass", ua, 2.2, ub, top, 0.03, GLASS_C)
        wquad(N, f, "paint", ua, 0.0, ub, 0.3, 0.07, (74, 74, 76)); hquad(N, f, "paint", ua, ub, 0.0, 0.07, 0.3, (90, 90, 92))
        plain_board(N, f, ua + 0.05, ub - 0.05, top + 0.2, min(top + 0.75, gh - 0.1 if clamp_top is None else clamp_top - 0.1), 0.05, 0.08, pick(rp, NEUTRAL))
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
        plain_board(N, f, ua + 0.05, ub - 0.05, top + 0.25, top + 0.62, 0.04, 0.08, pick(rp, NEUTRAL[:3]))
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
