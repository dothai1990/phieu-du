"""Hanoi tube-house facade kit (SPEC D15). Pure Python on top of citygen.Soup; two soups per building:
  S = body (collides): walls, recessed shopfront shell, slabs, parapets, roof, set-back floor
  D = detail (Detail_<cell>_NoCol, no collision): sprites from the shared atlas (signs, shutters, gates, windows, cages, AC, plants,
      laundry, awnings, tanks...) mapped on thin quads/boxes. All generic Vietnamese words; no brand or shop names.
Sprite texture does the visual work, geometry only gives silhouette/depth. Facade frame: u along the edge, v up, w outward.
"""
import json, math, os, random

WHITE = (255, 255, 255, 255)
ATLAS_JSON = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "work", "tex", "atlas.json")
_AT = None
GH = 3.9      # ground (shop) floor height
UH = 3.3      # upper floor pitch (= wallbay tile height)
OPEN_H = 2.75  # shop opening height


def R(name):
    global _AT
    if _AT is None:
        _AT = json.load(open(ATLAS_JSON))
    return _AT[name]


def shade(c, f, a=255):
    return (min(255, int(c[0] * f)), min(255, int(c[1] * f)), min(255, int(c[2] * f)), a)


def spr(S, name, f, u0, u1, v0, v1, w, col=WHITE, flip=False):
    """Sprite quad in the facade plane (bottom-left u0,v0 -> top-right u1,v1) at depth w."""
    U0, V0, U1, V1 = R(name)[:4]
    if flip:
        U0, U1 = U1, U0
    S.quad("atlas", f.P(u0, v0, w), f.P(u1, v0, w), f.P(u1, v1, w), f.P(u0, v1, w), (f.n[0], f.n[1], 0), [(U0, V0), (U1, V0), (U1, V1), (U0, V1)], col)


def spr_side(S, name, f, u, v0, v1, w0, w1, hint, col=WHITE):
    """Sprite quad perpendicular to the facade (spans depth w0..w1) at u."""
    U0, V0, U1, V1 = R(name)[:4]
    S.quad("atlas", f.P(u, v0, w0), f.P(u, v0, w1), f.P(u, v1, w1), f.P(u, v1, w0), hint, [(U0, V0), (U1, V0), (U1, V1), (U0, V1)], col)


def probe(name="white", dx=0.0):
    U0, V0, U1, V1 = R(name)[:4]
    return ((U0 + U1) / 2 + dx, (V0 + V1) / 2)


def abox(S, f, u0, u1, v0, v1, w0, w1, col, front=None, top=True, bottom=False, flip=False):
    """Atlas box: `front` sprite on the outer face, plain vertex colour elsewhere (white probe)."""
    P = f.P; nn = (f.n[0], f.n[1], 0); tu = (f.t[0], f.t[1], 0)
    p = probe(); uvp = [p] * 4
    dk = shade(col, .8)
    if front:
        spr(S, front, f, u0, u1, v0, v1, w1, col, flip)
    else:
        S.quad("atlas", P(u0, v0, w1), P(u1, v0, w1), P(u1, v1, w1), P(u0, v1, w1), nn, uvp, col)
    if top:
        S.quad("atlas", P(u0, v1, w0), P(u1, v1, w0), P(u1, v1, w1), P(u0, v1, w1), (0, 0, 1), uvp, col)
    if bottom:
        S.quad("atlas", P(u0, v0, w0), P(u1, v0, w0), P(u1, v0, w1), P(u0, v0, w1), (0, 0, -1), uvp, dk)
    S.quad("atlas", P(u0, v0, w0), P(u0, v1, w0), P(u0, v1, w1), P(u0, v0, w1), (-tu[0], -tu[1], 0), uvp, dk)
    S.quad("atlas", P(u1, v0, w0), P(u1, v1, w0), P(u1, v1, w1), P(u1, v0, w1), tu, uvp, dk)


def tube(S, a, b, r, col, n=3):
    """Thin n-sided prism between 3D points a,b (cable / pole part), vertex-coloured white probe."""
    d = (b[0] - a[0], b[1] - a[1], b[2] - a[2]); L = math.sqrt(d[0] ** 2 + d[1] ** 2 + d[2] ** 2) or 1e-6
    d = (d[0] / L, d[1] / L, d[2] / L)
    up = (0, 0, 1) if abs(d[2]) < .9 else (1, 0, 0)
    s = (d[1] * up[2] - d[2] * up[1], d[2] * up[0] - d[0] * up[2], d[0] * up[1] - d[1] * up[0]); sl = math.sqrt(sum(x * x for x in s)) or 1
    s = (s[0] / sl, s[1] / sl, s[2] / sl)
    t = (d[1] * s[2] - d[2] * s[1], d[2] * s[0] - d[0] * s[2], d[0] * s[1] - d[1] * s[0])
    ring = []
    for i in range(n):
        ang = 2 * math.pi * i / n; c, sn = math.cos(ang) * r, math.sin(ang) * r
        ring.append((s[0] * c + t[0] * sn, s[1] * c + t[1] * sn, s[2] * c + t[2] * sn))
    p = probe(); uvp = [p] * 4
    for i in range(n):
        o0, o1 = ring[i], ring[(i + 1) % n]
        mid = (o0[0] + o1[0], o0[1] + o1[1], o0[2] + o1[2])
        S.quad("atlas", (a[0] + o0[0], a[1] + o0[1], a[2] + o0[2]), (b[0] + o0[0], b[1] + o0[1], b[2] + o0[2]),
               (b[0] + o1[0], b[1] + o1[1], b[2] + o1[2]), (a[0] + o1[0], a[1] + o1[1], a[2] + o1[2]), mid, uvp, col)


def cyl(S, cx, cy, r, z0, z1, n, col, sprite="tank_0", cap=True):
    U0, V0, U1, V1 = R(sprite)[:4]
    for i in range(n):
        a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        p0 = (cx + r * math.cos(a0), cy + r * math.sin(a0)); p1 = (cx + r * math.cos(a1), cy + r * math.sin(a1))
        ua, ub = U0 + (U1 - U0) * i / n, U0 + (U1 - U0) * (i + 1) / n
        S.quad("atlas", (p0[0], p0[1], z0), (p1[0], p1[1], z0), (p1[0], p1[1], z1), (p0[0], p0[1], z1),
               (math.cos((a0 + a1) / 2), math.sin((a0 + a1) / 2), 0), [(ua, V0), (ub, V0), (ub, V1), (ua, V1)], col)
    if cap:
        p = probe(); verts = [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n), z1) for i in range(n)]
        for i in range(1, n - 1):
            S.tri("atlas", [verts[0], verts[i], verts[i + 1]], [p] * 3, shade(col, .9))


# ------------------------------------------------------------------ body helpers (wallbay material)
def bwall(S, f, u0, u1, v0, v1, w, bu0, mw, flip, col0, col1):
    """Wall quad with the bay texture: u across the bay (bu0..bu0+mw -> 0..1), v = floors above the first floor line."""
    def uu(u):
        t = (u - bu0) / mw
        return 1 - t if flip else t
    uv = [(uu(u0), (v0 - GH) / UH), (uu(u1), (v0 - GH) / UH), (uu(u1), (v1 - GH) / UH), (uu(u0), (v1 - GH) / UH)]
    S.quad("wallbay", f.P(u0, v0, w), f.P(u1, v0, w), f.P(u1, v1, w), f.P(u0, v1, w), (f.n[0], f.n[1], 0), uv, [col0, col0, col1, col1])


def plain(S, f, u0, u1, v0, v1, w0, w1, col, top=True, bottom=False):
    """Plain plaster box (uniform colour from the clean texel)."""
    from citygen import box
    box(S, f, "wallbay", u0, u1, v0, v1, w0, w1, col, top=top, bottom=bottom)


def facade_wall(S, f, bu0, mw, v0, v1, tint, dirt, flip, w=0.0):
    """Wall strip with a damp dark band at the foot when it starts at the ground."""
    top, bot = shade(tint, dirt), shade(tint, dirt * .85)
    if v0 < 1.0:
        cut = min(v1, 1.3)
        bwall(S, f, bu0, bu0 + mw, v0, cut, w, bu0, mw, flip, shade(tint, dirt * .55), shade(tint, dirt * .8))
        if v1 > cut:
            bwall(S, f, bu0, bu0 + mw, cut, v1, w, bu0, mw, flip, shade(tint, dirt * .8), shade(tint, dirt))
    else:
        bwall(S, f, bu0, bu0 + mw, v0, v1, w, bu0, mw, flip, bot, top)


# ------------------------------------------------------------------ one tube-house bay
AC_N, SIGN_N, VSIGN_N, SHUT_N, GATE_N, SHOP_N, CAGE_N, WIN_N, PLANT_N, LAUN_N, AWN_N = 4, 16, 6, 5, 3, 4, 4, 4, 3, 3, 4
SHUT_COL = [(235, 235, 232), (225, 225, 220), (215, 235, 225), (245, 235, 215)]
STOOL = [(200, 50, 45), (50, 100, 190), (235, 195, 40), (60, 150, 80)]


def bay(S, D, f, u0, u1, H, lv, tint, rng, ctx=None, spec=None):
    mw = u1 - u0; cu = (u0 + u1) / 2
    dirt = rng.uniform(.84, 1.0)
    flip = rng.random() < .5
    pil = shade(tint, 1.04 * dirt)
    # ---------------- ground floor: piers, lintel, recess shell
    ow0, ow1 = u0 + .28, u1 - .28          # shop opening
    for a, b in ((u0, ow0), (ow1, u1)):         # piers
        _strip(S, f, u0, mw, a, b, 0, GH, tint, dirt, flip)
    _strip(S, f, u0, mw, ow0, ow1, OPEN_H, GH, tint, dirt, flip)   # lintel
    depth = .45
    # recess shell: back wall, returns, soffit, floor
    S.quad("wallbay", f.P(ow0, 0, -depth), f.P(ow1, 0, -depth), f.P(ow1, OPEN_H, -depth), f.P(ow0, OPEN_H, -depth), (f.n[0], f.n[1], 0), [(.065, .5)] * 4, shade(tint, .5))
    for u, hint in ((ow0, (f.t[0], f.t[1], 0)), (ow1, (-f.t[0], -f.t[1], 0))):
        S.quad("wallbay", f.P(u, 0, 0), f.P(u, 0, -depth), f.P(u, OPEN_H, -depth), f.P(u, OPEN_H, 0), hint, [(.065, .5)] * 4, shade(tint, .7))
    S.quad("wallbay", f.P(ow0, OPEN_H, 0), f.P(ow1, OPEN_H, 0), f.P(ow1, OPEN_H, -depth), f.P(ow0, OPEN_H, -depth), (0, 0, -1), [(.065, .5)] * 4, shade(tint, .45))
    S.quad("wallbay", f.P(ow0, .04, 0), f.P(ow1, .04, 0), f.P(ow1, .04, -depth), f.P(ow0, .04, -depth), (0, 0, 1), [(.065, .5)] * 4, (70, 66, 62, 255))
    # shop contents. POI-classed bay (ctx["poi"] 1..6, pipeline/poi_facade.py): the typical contents are still drawn, into a sink, so the
    # rng stream (and every upper floor) stays exactly as before; the class front is drawn from its own rng.
    pc = (ctx or {}).get("poi", 0)
    Dg = _SINK if pc else D
    style = rng.choice(["shutter", "shutter", "gate", "open", "open", "open", "half"])
    shop = rng.randrange(SHOP_N)
    sh_col = shade((235, 235, 232), rng.uniform(.8, 1))
    if spec:                                                 # [shopfront] facade spec (all rng draws above / below are kept): shop kind, data colours
        if spec["shop"] == "closed-shutter":
            style = "shutter"
        elif spec["shop"] in ("open-goods", "cafe") and style in ("shutter", "gate"):
            style = "open"
        if spec.get("shutter_colour"):
            sh_col = tuple(min(255, int(c * 1.2)) for c in spec["shutter_colour"]) + (255,)
    sign_col = (tuple(min(255, int(c * 1.15)) for c in spec["sign_colour"]) + (255,)) if spec and spec.get("sign_colour") else WHITE
    awn_col = (tuple(min(255, int(c * 1.15)) for c in spec["awning_colour"]) + (255,)) if spec and spec.get("awning_colour") else WHITE
    spr(Dg, "shop_%d" % shop, f, ow0, ow1, 0.05, OPEN_H, -depth + .02)
    if style in ("shutter",):
        spr(Dg, "shutter_%d" % rng.randrange(SHUT_N), f, ow0, ow1, 0.0, OPEN_H - .1, -.06, sh_col)
        abox(Dg, f, ow0, ow1, OPEN_H - .12, OPEN_H + .1, -.12, .08, (150, 150, 145))
    elif style == "gate":
        spr(Dg, "gate_%d" % rng.randrange(GATE_N), f, ow0, ow1, 0.02, OPEN_H - .05, -.05)
    elif style == "half":
        half = (ow0 + ow1) / 2 + rng.uniform(-.3, .3)
        spr(Dg, "gate_%d" % rng.randrange(GATE_N), f, ow0, half, 0.02, OPEN_H - .05, -.05)
    # fascia sign, vertical sign, awning
    sgn = "sign_%d" % rng.randrange(SIGN_N)
    if not spec or spec["signage"] != "none":
        abox(Dg, f, u0 + .05, u1 - .05, 2.9, 3.62, 0.0, .16, sign_col, front=sgn, top=True)
    dv = rng.random() < .4
    if spec:
        dv = spec["signage"] == "vertical"
    if dv:
        vu = rng.choice([u0 + .25, u1 - .25]); w1 = .62
        spr_side(Dg, "vsign_%d" % rng.randrange(VSIGN_N), f, vu, 3.95, 5.5, .0, w1, (f.t[0], f.t[1], 0), sign_col)
    da = rng.random() < .4
    if spec:
        da = spec["awning"] != "none"
    if da:
        a = rng.randrange(AWN_N); wb = 1.3
        S2 = Dg
        U0, V0, U1, V1 = R("awning_%d" % a)[:4]
        S2.quad("atlas", f.P(u0 + .1, 2.95, .12), f.P(u1 - .1, 2.95, .12), f.P(u1 - .1, 2.55, wb), f.P(u0 + .1, 2.55, wb), (f.n[0], f.n[1], .6),
                [(U0, V1), (U1, V1), (U1, V0 + (V1 - V0) * .2), (U0, V0 + (V1 - V0) * .2)], awn_col)
    if pc:
        p = f.P(cu, 0, 0)
        class_bay(S, D, f, u0, u1, ow0, ow1, depth, H, tint, pc, random.Random((int(p[0] * 100) * 73856093) ^ (int(p[1] * 100) * 19349663)))
    # ---------------- upper floors
    nup = max(0, lv - 1)
    base = rng.choice(["window", "window", "balcony", "balcony", "cage", "shutter"])
    for k in range(nup):
        v0 = GH + k * UH
        if v0 + 2.5 > H:
            break
        facade_wall_strip = (v0, min(H, v0 + UH))
        bwall(S, f, u0, u1, facade_wall_strip[0], facade_wall_strip[1], 0, u0, mw, flip, shade(tint, dirt * .96), shade(tint, dirt))
        plain(S, f, u0, u1, v0 - .1, v0 + .1, 0, .12, shade(tint, 1.06 * dirt), top=True, bottom=False)      # floor slab edge
        kind = base if rng.random() < .7 else rng.choice(["window", "balcony", "cage", "shutter"])
        if spec and (spec["balcony"] or spec["shutter"] in ("louvered", "panel")):
            kind = {"concrete": "balcony", "iron": "balcony", "caged": "cage", "none": "window"}.get(spec["balcony"], "shutter")      # explicit data wins
        _upper(S, D, f, u0, u1, v0, kind, tint, rng)
        for _ in range(rng.choice([0, 0, 1, 1, 2])):          # split AC units (several per facade)
            _ac(D, f, u0, u1, v0, rng)
    # top band if the tile loop stopped early + pillars + cornice
    vtop = GH + nup * UH
    if vtop < H - .05:
        bwall(S, f, u0, u1, min(vtop, H), H, 0, u0, mw, flip, shade(tint, dirt), shade(tint, dirt))
    for uu in (u0, u1 - .16):
        plain(S, f, uu, uu + .16, 0, H, 0, .07, pil, top=False)
    plain(S, f, u0, u1, GH - .14, GH + .06, 0, .28, shade(tint, 1.08), top=True)
    plain(S, f, u0, u1, H - .18, H + .06, 0, .22, shade(tint, 1.1), top=True)
    if rng.random() < .25 and lv >= 2:                      # laundry / pennant line across the facade
        spr(D, "laundry_%d" % rng.randrange(LAUN_N), f, u0 + .3, u1 - .3, GH + .9, GH + 2.2, .5)
    if rng.random() < .22 and lv >= 2:                      # drip-hung vine / bougainvillea from the ledge
        vu = rng.uniform(u0 + .3, u1 - 1.0)
        spr(D, "vine_0", f, vu, vu + .6, GH - 1.5, GH, .32)


class _Sink:
    """Soup that drops everything (keeps the rng draws of skipped typical contents)."""
    def quad(self, *a, **k):
        pass

    def tri(self, *a, **k):
        pass


_SINK = _Sink()
ALU = (178, 180, 178)
GLASS = (84, 100, 112)
PLASTIC = [(150, 82, 74), (84, 104, 140), (122, 134, 120), (164, 148, 104), (150, 150, 148)]   # faded, mixed per stack (no brand pair)
NEUTRAL = [(196, 194, 188), (150, 154, 156), (96, 100, 104), (176, 168, 152)]


def _frames(D, f, a, b, v0, v1, pitch, w):
    n = max(1, int(round((b - a) / pitch)))
    for k in range(n + 1):
        u = a + (b - a) * k / n
        abox(D, f, u - .03, u + .03, v0, v1, w - .05, w, ALU, top=False)


def class_bay(S, D, f, u0, u1, ow0, ow1, depth, H, tint, pc, rc):
    """Ground floor of a POI-classed bay (D25: generic front, no text, no trade goods, no brand colours).
    1 glass shopfront, 2 roller shutter, 3 open eatery, 4 office / bank-like glazing, 5 hotel entrance, 6 civic (plain)."""
    cu = (u0 + u1) / 2
    if pc in (1, 3, 5):                                       # lit generic interior behind
        spr(D, "shop_%d" % rc.randrange(SHOP_N), f, ow0, ow1, 0.05, OPEN_H, -depth + .02, shade(WHITE, 1.0))
    if pc == 1:
        _frames(D, f, ow0, ow1, .35, OPEN_H, rc.uniform(1.0, 1.4), -.02)
        abox(D, f, ow0, ow1, 2.15, 2.22, -.08, -.02, ALU)                                    # transom bar
        abox(D, f, ow0, ow1, 2.22, OPEN_H, -.09, -.07, GLASS, top=False)                     # transom glass
        abox(D, f, ow0, ow1, 0.0, .35, -.1, 0.0, (74, 74, 76))                               # plinth
        abox(D, f, u0 + .05, u1 - .05, 2.95, 3.5, 0.0, .1, rc.choice(NEUTRAL))               # one plain board
    elif pc == 2:
        v = rc.random()
        if v < .5:                                            # closed
            spr(D, "shutter_%d" % rc.randrange(SHUT_N), f, ow0, ow1, 0.0, OPEN_H - .1, -.06, shade((235, 235, 232), rc.uniform(.8, 1)))
        else:                                                 # half up / one side open: dark interior shows below or beside
            spr(D, "shop_%d" % rc.randrange(SHOP_N), f, ow0, ow1, 0.05, OPEN_H, -depth + .02, shade(WHITE, .7))
            a, b, lo = (ow0, ow1, rc.uniform(1.3, 1.9)) if v < .8 else ((ow0, cu, 0.0) if rc.random() < .5 else (cu, ow1, 0.0))
            spr(D, "shutter_%d" % rc.randrange(SHUT_N), f, a, b, lo, OPEN_H - .1, -.06, shade((235, 235, 232), rc.uniform(.8, 1)))
        abox(D, f, ow0, ow1, OPEN_H - .12, OPEN_H + .12, -.12, .1, (140, 140, 136))         # shutter hood
        abox(D, f, u0 + .05, u1 - .05, 2.9, 3.62, 0.0, .16, WHITE, front="sign_%d" % rc.randrange(SIGN_N))
    elif pc == 3:
        a = rc.randrange(AWN_N); wb = rc.uniform(1.2, 1.6)
        U0, V0, U1, V1 = R("awning_%d" % a)[:4]
        D.quad("atlas", f.P(u0 + .1, 2.95, .12), f.P(u1 - .1, 2.95, .12), f.P(u1 - .1, 2.5, wb), f.P(u0 + .1, 2.5, wb), (f.n[0], f.n[1], .6),
               [(U0, V1), (U1, V1), (U1, V0 + (V1 - V0) * .2), (U0, V0 + (V1 - V0) * .2)], WHITE)
        for su in (ow0 + .22, ow1 - .22)[:1 + (rc.random() < .6)]:                        # stacked stools by the piers
            c = rc.choice(PLASTIC)
            for i in range(rc.choice((3, 4, 5))):
                abox(D, f, su - .16, su + .16, .02 + .025 * i, .44 + .025 * i, .08, .38, c)
        tu = rc.uniform(ow0 + .6, max(ow0 + .61, ow1 - 1.3))
        abox(D, f, tu, tu + .6, .42, .46, .1, .55, (150, 150, 146))                          # low table
        for uu in (tu + .03, tu + .53):
            abox(D, f, uu, uu + .04, 0.0, .42, .5, .54, (96, 96, 96), top=False)
        mu = rc.choice((ow0 + .1, ow1 - .65))
        abox(D, f, mu - .04, mu + .59, .1, 1.04, .9, .93, (88, 70, 52))                      # menu board: wooden rim
        abox(D, f, mu, mu + .55, .16, .98, .93, .95, (46, 52, 50))                           # dark slate, nothing written
        abox(D, f, u0 + .05, u1 - .05, 2.95, 3.62, 0.0, .16, WHITE, front="sign_%d" % rc.randrange(SIGN_N))
    elif pc == 4:
        abox(D, f, ow0, ow1, .12, OPEN_H, -.1, -.08, GLASS, top=False)                       # full glazing
        _frames(D, f, ow0, ow1, .12, OPEN_H, 1.1, -.02)
        abox(D, f, ow0, ow1, .06, .12, -.1, -.02, ALU)
        abox(D, f, u0 + .05, u1 - .05, 3.0, 3.38, 0.0, .08, rc.choice(NEUTRAL[:3]))          # plain neutral band
    elif pc == 5:
        dw = min(.85, (ow1 - ow0) / 2 - .05)
        abox(D, f, ow0, cu - dw, 0.0, OPEN_H, -.08, 0.0, shade(tint, .9))                    # wall panels left / right of the door
        abox(D, f, cu + dw, ow1, 0.0, OPEN_H, -.08, 0.0, shade(tint, .9))
        abox(D, f, cu - dw, cu + dw, 2.4, OPEN_H, -.08, 0.0, shade(tint, .9))
        abox(D, f, cu - dw, cu + dw, 0.0, 2.4, -.12, -.1, GLASS, top=False)                  # glass door
        _frames(D, f, cu - dw, cu + dw, 0.0, 2.4, dw, -.08)
        cw = min(1.4, (u1 - u0) / 2); cd = rc.uniform(1.1, 1.5)
        abox(D, f, cu - cw, cu + cw, 2.9, 3.04, 0.0, cd, (82, 82, 84), bottom=True)         # flat entrance canopy
        for uu in (cu - cw + .1, cu + cw - .1):
            tube(D, f.P(uu, 3.9, 0.0), f.P(uu, 3.04, cd - .05), .02, (70, 70, 72))           # tie rods
        vt = min(H - .4, 3.9 + rc.uniform(3.0, 4.4))
        if vt - 3.9 > 1.5:                                    # tall blank blade sign
            vu = rc.choice((u0 + .2, u1 - .2)); c = rc.choice(NEUTRAL)
            abox(D, f, vu - .045, vu + .045, 4.1, vt, .25, .9, c, bottom=True)
            abox(D, f, vu - .02, vu + .02, vt - .2, vt + .3, 0.0, .3, (70, 70, 72), top=False)
    elif pc == 6:                                             # civic: plain plaster infill + double wooden door, no sign
        abox(D, f, ow0, ow1, 0.0, OPEN_H, -.06, 0.0, shade(tint, .95))
        dw = min(.8, (ow1 - ow0) / 2 - .1)
        abox(D, f, cu - dw, cu + dw, 0.0, 2.3, -.04, .01, (88, 64, 46))
        abox(D, f, cu - .01, cu + .01, 0.0, 2.3, .01, .02, (60, 44, 32), top=False)


def _strip(S, f, bu0, mw, a, b, v0, v1, tint, dirt, flip):
    if b - a < .01:
        return
    if v0 < 1.0:
        cut = min(v1, 1.3)
        bwall(S, f, a, b, v0, cut, 0, bu0, mw, flip, shade(tint, dirt * .55), shade(tint, dirt * .8))
        if v1 > cut:
            bwall(S, f, a, b, cut, v1, 0, bu0, mw, flip, shade(tint, dirt * .8), shade(tint, dirt))
    else:
        bwall(S, f, a, b, v0, v1, 0, bu0, mw, flip, shade(tint, dirt * .95), shade(tint, dirt))


def _ac(D, f, u0, u1, v0, rng):
    mw = u1 - u0
    zc = rng.choice([v0 + .35, v0 + 2.6])
    au = rng.uniform(u0 + .2, max(u0 + .21, u1 - 1.05))
    if mw < 1.5:
        return
    a = rng.randrange(AC_N)
    abox(D, f, au, au + .85, zc, zc + .55, .0, .32, WHITE, front="ac_%d" % a)
    abox(D, f, au + .08, au + .12, zc - .12, zc, .0, .3, (60, 60, 62), top=False)       # bracket
    abox(D, f, au + .73, au + .77, zc - .12, zc, .0, .3, (60, 60, 62), top=False)
    if rng.random() < .5:                                                              # drain / refrigerant pipe down the wall
        abox(D, f, au + .9, au + .94, zc - 1.6, zc + .2, .02, .06, (225, 225, 220), top=False)


def _upper(S, D, f, u0, u1, v0, kind, tint, rng):
    mw = u1 - u0; cu = (u0 + u1) / 2
    ww = min(1.3, mw - 1.2); ww = max(ww, .8)
    if kind == "balcony":
        b0, b1 = u0 + .2, u1 - .2; bd = .95 if mw > 3 else .75
        plain(S, f, b0, b1, v0 - .02, v0 + .13, 0, bd, (190, 188, 182), top=True, bottom=True)
        rc = rng.randrange(3)
        spr(D, "rail_%d" % rc, f, b0, b1, v0 + .13, v0 + 1.05, bd - .02)
        for u in (b0 + .02, b1 - .02):
            spr_side(D, "rail_%d" % rc, f, u, v0 + .13, v0 + 1.05, 0, bd - .02, (f.t[0] * (-1 if u == b0 + .02 else 1), f.t[1] * (-1 if u == b0 + .02 else 1), 0))
        dw = min(1.1, mw - 1.2)
        spr(D, "win_%d" % rng.choice([0, 1, 2]), f, cu - dw / 2, cu + dw / 2, v0 + .13, v0 + 2.4, .03)
        for _ in range(rng.choice([0, 1, 2, 3])):
            pu = rng.uniform(b0 + .2, b1 - .6); pw = rng.uniform(.45, .6)
            spr(D, "plant_%d" % rng.randrange(PLANT_N), f, pu, pu + pw, v0 + .13, v0 + .13 + pw, bd * .6)
            spr_side(D, "plant_%d" % rng.randrange(PLANT_N), f, pu + pw / 2, v0 + .13, v0 + .13 + pw, bd * .6 - pw / 2, bd * .6 + pw / 2, (f.t[0], f.t[1], 0))
        if rng.random() < .35:
            lu = rng.uniform(b0, b1 - 1.2)
            spr(D, "laundry_%d" % rng.randrange(LAUN_N), f, lu, lu + 1.2, v0 + .2, v0 + 1.05, bd + .01)
    elif kind == "cage":
        wv0, wv1 = v0 + .85, v0 + 2.35
        spr(D, "win_%d" % rng.choice([0, 1]), f, cu - ww / 2, cu + ww / 2, wv0, wv1, .03)
        cw = ww + .2; cd = .6; cs = "cage_%d" % rng.randrange(CAGE_N)
        spr(D, cs, f, cu - cw / 2, cu + cw / 2, wv0 - .1, wv1 + .1, cd)
        for u, sg in ((cu - cw / 2, -1), (cu + cw / 2, 1)):
            spr_side(D, cs, f, u, wv0 - .1, wv1 + .1, 0, cd, (f.t[0] * sg, f.t[1] * sg, 0))
        abox(D, f, cu - cw / 2 - .05, cu + cw / 2 + .05, wv1 + .1, wv1 + .16, 0, cd + .05, (120, 125, 130), top=True)
        if rng.random() < .5:
            pu = cu - .2
            spr(D, "plant_%d" % rng.randrange(PLANT_N), f, pu, pu + .4, wv0 - .1, wv0 + .3, cd - .2)
    else:
        wv0, wv1 = v0 + .85, v0 + 2.35
        spr(D, "win_%d" % (rng.choice([0, 1]) if kind == "window" else rng.choice([2, 3])), f, cu - ww / 2, cu + ww / 2, wv0, wv1, .03)
        if kind == "window" and rng.random() < .3:                  # window grille (flat iron)
            spr(D, "cage_%d" % rng.randrange(CAGE_N), f, cu - ww / 2, cu + ww / 2, wv0, wv1, .1)


# ------------------------------------------------------------------ roof kit
def roof_kit(S, D, ring, c, H, rng, area, tint, frame_info):
    """Water tanks, solar heater, tin lean-to, set-back extra floor on a detail building's roof."""
    from osmdata import pip, ring_dist
    if area > 40 and pip(c, ring) and ring_dist(c, ring) > 2.0:
        for _ in range(rng.choice([0, 1, 1, 2])):
            tx, ty = c[0] + rng.uniform(-1.5, 1.5), c[1] + rng.uniform(-1.5, 1.5)
            if not pip((tx, ty), ring) or ring_dist((tx, ty), ring) < 1.2:
                continue
            r, h = rng.uniform(.45, .62), rng.uniform(1.0, 1.4)
            for lx, ly in ((-.35, -.35), (.35, -.35), (.35, .35), (-.35, .35)):
                _post(D, tx + lx, ty + ly, H + .6, H + .6 + .5)
            cyl(D, tx, ty, r, H + .6 + .5, H + .6 + .5 + h, 10, rng.choice([WHITE, shade((235, 235, 235), 1), (210, 225, 255, 255)]))
        if rng.random() < .35:
            sx, sy = c[0] + rng.uniform(-2.5, 2.5), c[1] + rng.uniform(-2.5, 2.5)
            if pip((sx, sy), ring) and ring_dist((sx, sy), ring) > 1.4:
                U0, V0, U1, V1 = R("solar_0")[:4]
                D.quad("atlas", (sx - .6, sy - .5, H + .65), (sx + .6, sy - .5, H + .65), (sx + .6, sy + .5, H + 1.3), (sx - .6, sy + .5, H + 1.3), (0, -.5, 1), [(U0, V0), (U1, V0), (U1, V1), (U0, V1)], WHITE)
    if frame_info and rng.random() < .35:
        f, L, lv = frame_info
        if lv >= 3 and L > 4.5:
            depth = rng.uniform(3.2, 5.0); hh = 2.7; wset = 1.2
            u0, u1 = .5, L - .5
            from citygen import box as _box
            corners = [f.P(u0, 0, -wset), f.P(u1, 0, -wset), f.P(u1, 0, -wset - depth), f.P(u0, 0, -wset - depth)]
            if all(pip((p[0], p[1]), ring) and ring_dist((p[0], p[1]), ring) > .35 for p in corners):
                z0 = H + .6
                tc = shade(tint, rng.uniform(.9, 1.05))
                _box_walls(S, f, u0, u1, z0, z0 + hh, -wset, -wset - depth, tc)
                S.quad("roof_tin", f.P(u0 - .15, z0 + hh, -wset + .2), f.P(u1 + .15, z0 + hh, -wset + .2), f.P(u1 + .15, z0 + hh + .25, -wset - depth), f.P(u0 - .15, z0 + hh + .25, -wset - depth),
                       (0, 0, 1), [(0, 0), (L / 3, 0), (L / 3, depth / 3), (0, depth / 3)], (205, 195, 185, 255))
                for k in range(max(1, int((u1 - u0) // 2.2))):
                    wu = u0 + .4 + k * 2.2
                    if wu + 1.0 < u1:
                        spr(D, "win_%d" % rng.randrange(4), f, wu, wu + 1.0, z0 + .7, z0 + 2.1, -wset + .03)
        elif rng.random() < .5:
            u0, u1 = .4, L - .4
            z0 = H + .6
            U0, V0, U1, V1 = R("tin_%d" % rng.randrange(2))[:4]
            D.quad("atlas", f.P(u0, z0 + 2.0, -.2), f.P(u1, z0 + 2.0, -.2), f.P(u1, z0 + 2.5, -2.4), f.P(u0, z0 + 2.5, -2.4), (0, 0, 1),
                   [(U0, V0), (U1, V0), (U1, V1), (U0, V1)], WHITE)
            for u in (u0, u1):
                _post(D, f.P(u, 0, -.25)[0], f.P(u, 0, -.25)[1], z0, z0 + 2.0)


def _post(D, x, y, z0, z1, hw=.04):
    c = (150, 150, 148, 255); p = _PROBE()
    for (a, b, hint) in (((x - hw, y - hw), (x + hw, y - hw), (0, -1)), ((x + hw, y - hw), (x + hw, y + hw), (1, 0)),
                         ((x + hw, y + hw), (x - hw, y + hw), (0, 1)), ((x - hw, y + hw), (x - hw, y - hw), (-1, 0))):
        D.quad("atlas", (a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1), (hint[0], hint[1], 0), [p] * 4, c)


def _PROBE():
    return probe()


def _box_walls(S, f, u0, u1, z0, z1, w0, w1, col):
    """Four plaster walls of a roof box (outward-facing), uniform colour."""
    P = f.P; tu = (f.t[0], f.t[1], 0); nn = (f.n[0], f.n[1], 0)
    uv = [(.065, .5)] * 4
    S.quad("wallbay", P(u0, z0, w0), P(u1, z0, w0), P(u1, z1, w0), P(u0, z1, w0), nn, uv, col)
    S.quad("wallbay", P(u0, z0, w1), P(u1, z0, w1), P(u1, z1, w1), P(u0, z1, w1), (-nn[0], -nn[1], 0), uv, shade(col, .9))
    S.quad("wallbay", P(u0, z0, w0), P(u0, z1, w0), P(u0, z1, w1), P(u0, z0, w1), (-tu[0], -tu[1], 0), uv, shade(col, .85))
    S.quad("wallbay", P(u1, z0, w0), P(u1, z1, w0), P(u1, z1, w1), P(u1, z0, w1), tu, uv, shade(col, .85))


def motorbike(D, x, y, ang, rng, z0=0.0):
    """Parked motorbike (~2 m long): wheels as 8-gon discs, body and seat as boxes. Low-poly, ~70 tris."""
    from citygen import Frame
    c, s = math.cos(ang), math.sin(ang)
    f = Frame((x - c * .9, y - s * .9), (x + c * .9, y + s * .9))    # u along the bike, w = its right side
    f.P = (lambda P0: (lambda u, v, w: (lambda p: (p[0], p[1], p[2] + z0))(P0(u, v, w))))(f.P) if z0 else f.P
    col = rng.choice([(200, 40, 40), (30, 30, 35), (60, 60, 70), (230, 230, 225), (40, 80, 160), (180, 150, 40)])
    abox(D, f, .35, 1.35, .32, .62, -.16, .16, col)
    abox(D, f, .55, 1.15, .62, .74, -.14, .14, (35, 35, 38))
    abox(D, f, .1, .5, .55, .95, -.12, .12, col)
    for wu in (.3, 1.5):
        n = 8; r = .27
        for i in range(n):
            t0, t1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
            for sd in (-.04, .04):
                p0 = f.P(wu + r * math.cos(t0), .27 + r * math.sin(t0), sd); p1 = f.P(wu + r * math.cos(t1), .27 + r * math.sin(t1), sd)
                q0 = f.P(wu, .27, sd)
                D.tri("atlas", [q0, p0, p1], [probe()] * 3, (25, 25, 28, 255))
            p0 = f.P(wu + r * math.cos(t0), .27 + r * math.sin(t0), -.04); p1 = f.P(wu + r * math.cos(t1), .27 + r * math.sin(t1), -.04)
            D.quad("atlas", p0, p1, f.P(wu + r * math.cos(t1), .27 + r * math.sin(t1), .04), f.P(wu + r * math.cos(t0), .27 + r * math.sin(t0), .04), None, [probe()] * 4, (25, 25, 28, 255))
