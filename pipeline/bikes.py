"""Parked motorbike library (SPEC D28 update 2026-12-24: static bikes on their stand, no riders) -> bikes.glb nodes Bike_<t> / BikeLod_<t>.

Local frame: x = forward (front wheel at +x), y = the bike's left, z = up, origin on the ground between the wheels. Side-stand types lean 7 deg to their
left (baked; the stand foot then touches z = 0); centre-stand types stand upright. Two materials only (few draws per instanced type):
  "paint" = body panels in near-white vertex colours, tinted per instance by bikes.js (instanceColor = the bike colour),
  "iron"  = everything else (tyres, chrome, black plastic, seat, lamps, the blank plate) in real vertex colours, not tinted.
LOD models (BikeLod_<t>) are ONE "paint" part with real dark/light vertex colours (the instance colour tints the whole far bike; fine at 40+ m).
Plates are blank (SPEC D25: no readable text). Pure Python, no randomness: placement (bikes_place.py) picks type, colour, yaw.
"""
import math
from propgeo import Xf, bbox, lathe, disc, tube, rod
from prim import col4
import citygen

PAINT, REST = "paint", "iron"
WHITE = (236, 236, 236)
TYRE, CHROME, BLACK, GREY, SEAT = (30, 30, 32), (196, 198, 200), (34, 34, 37), (92, 94, 98), (36, 33, 32)
LAMP, TAIL, PLATE, AMBER = (226, 228, 230), (170, 26, 22), (222, 222, 214), (220, 140, 40)
LEAN = math.radians(7.0)

# type -> placement facts: length / width (m, mirrors included), stand, colour palette (sRGB, picked per instance by bikes_place.py)
SPEC = {
    "wave":     {"len": 1.86, "wid": 0.70, "stand": "side",   "pal": [(178, 28, 30), (24, 24, 28), (30, 52, 120), (226, 226, 222), (150, 152, 156)]},
    "dream":    {"len": 1.90, "wid": 0.72, "stand": "side",   "pal": [(112, 38, 34), (96, 30, 30), (40, 40, 44), (60, 70, 96)]},
    "vision":   {"len": 1.86, "wid": 0.70, "stand": "centre", "pal": [(186, 30, 34), (228, 228, 224), (26, 26, 30), (122, 92, 64), (214, 196, 158), (140, 144, 150)]},
    "airblade": {"len": 1.88, "wid": 0.72, "stand": "centre", "pal": [(22, 22, 26), (226, 226, 222), (170, 24, 28), (34, 58, 120), (110, 114, 120)]},
    "vespa":    {"len": 1.80, "wid": 0.74, "stand": "centre", "pal": [(222, 206, 166), (136, 180, 196), (178, 36, 36), (230, 230, 226), (70, 104, 78)]},
    "delivery": {"len": 1.90, "wid": 0.70, "stand": "centre", "pal": [(24, 24, 28), (178, 28, 30), (30, 52, 120), (150, 152, 156)]},
}


def _frame(stand):
    """Root frame; side stand: rolled about the ground line so the top leans to +y (the stand side)."""
    if stand != "side":
        return Xf()
    c, s = math.cos(LEAN), math.sin(LEAN)
    return Xf((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, c, -s), (0.0, s, c))


def loft(S, X, mat, prof, w, col, k=0.86, wc=0.7, bands=3, y0=0.0):
    """Body panel from a side profile prof [(x, z), ...] (star-shaped around its centroid), extruded across y in [y0-w, y0+w].
    bands=3: outer sections shrunk by k toward the centroid at |y| = w (rounded look); bands=1: plain prism. 8N tris (3 bands) / 4N (1 band)."""
    n = len(prof)
    cx = sum(p[0] for p in prof) / n; cz = sum(p[1] for p in prof) / n
    sh = lambda p, f: (cx + (p[0] - cx) * f, cz + (p[1] - cz) * f)
    secs = [(-w, k), (-w * wc, 1.0), (w * wc, 1.0), (w, k)] if bands == 3 else [(-w, 1.0), (w, 1.0)]
    rings = [[(sh(p, f)[0], y0 + y, sh(p, f)[1]) for p in prof] for y, f in secs]
    c4 = col4(col)
    for a, b in zip(rings, rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            q = [a[i], a[j], b[j], b[i]]
            m = (sum(v[0] for v in q) / 4 - cx, sum(v[1] for v in q) / 4 - y0, sum(v[2] for v in q) / 4 - cz)
            S.quad(mat, X.P(*q[0]), X.P(*q[1]), X.P(*q[2]), X.P(*q[3]), X.D(*m), None, c4)
    for r, sgn in ((rings[0], -1), (rings[-1], 1)):
        cc = (cx, r[0][1], cz)
        for i in range(n):
            S.tri_hint(mat, [X.P(*cc), X.P(*r[i]), X.P(*r[(i + 1) % n])], [(0, 0)] * 3, [c4] * 3, X.D(0, sgn, 0))


def wheel(S, X, cx, R, w, rr, kind, rim_col):
    """Tyre + rim + hub around the axle (cx, 0, R). kind: 'spoke' (wire spokes, chrome rim), 'alloy' (5 cast spokes), 'disc' (closed scooter rim)."""
    W = X.sub(cx, 0.0, R, (1, 0, 0), (0, 0, -1), (0, 1, 0))     # lathe axis = the axle (bike y)
    lathe(S, W, REST, [(rr, -w * .42), (R - .028, -w * .5), (R - .004, -w * .3), (R - .004, w * .3), (R - .028, w * .5), (rr, w * .42)], 16, TYRE)
    lathe(S, W, REST, [(rr, w * .42), (rr - .014, w * .26), (rr - .014, -w * .26), (rr, -w * .42)], 16, rim_col)
    lathe(S, W, REST, [(.0, -.075), (.04, -.07), (.05, -.03), (.05, .03), (.04, .07), (.0, .075)], 8, GREY)
    if kind == "spoke":
        for i in range(16):
            a = 2 * math.pi * i / 16; b = a + (0.35 if i % 2 else -0.35)
            sd = .045 if i % 2 else -.045
            rod(S, W, REST, (.045 * math.cos(a), .045 * math.sin(a), sd), ((rr - .014) * math.cos(b), (rr - .014) * math.sin(b), sd * .2), .0032, 3, CHROME)
    elif kind == "alloy":
        for i in range(5):
            a = 2 * math.pi * i / 5
            rod(S, W, REST, (.045 * math.cos(a), .045 * math.sin(a), 0), ((rr - .012) * math.cos(a + .12), (rr - .012) * math.sin(a + .12), 0), .016, 4, rim_col)
    else:
        for z, up in ((-w * .26, False), (w * .26, True)):
            disc(S, W, REST, 0, 0, z, rr - .012, 12, rim_col, up=up)


def fender(S, X, cx, R, a0, a1, col, mat=PAINT, w=.065):
    """Mudguard arc over a wheel; angles in the wheel frame (0 = forward, -pi/2 = up, pi = back)."""
    W = X.sub(cx, 0.0, R, (1, 0, 0), (0, 0, -1), (0, 1, 0))
    lathe(S, W, mat, [(R + .02, -w), (R + .045, -w * .7), (R + .05, 0), (R + .045, w * .7), (R + .02, w)], 10, col, arc=(a0, a1))


def bars(S, X, x, z, half, col=BLACK, mirror=True):
    """Handlebar (tube + grips + levers) and the two mirrors on stalks."""
    tube(S, X, REST, [(x - .03, half, z + .02), (x, half - .12, z), (x, -half + .12, z), (x - .03, -half, z + .02)], .012, 6, col)
    for sg in (1, -1):
        rod(S, X, REST, (x - .03, sg * (half - .1), z + .02), (x - .03, sg * (half + .02), z + .02), .019, 6, BLACK, caps=True)
        rod(S, X, REST, (x + .02, sg * (half - .14), z + .01), (x + .04, sg * (half - .02), z - .01), .006, 3, GREY)
        if mirror:
            rod(S, X, REST, (x, sg * (half - .16), z + .02), (x - .05, sg * (half - .06), z + .27), .0065, 4, BLACK)
            bbox(S, X, REST, x - .07, x - .045, sg * (half - .12) - .06, sg * (half - .12) + .06, z + .24, z + .32, BLACK, bev=.012)


def fork(S, X, ax, R, top, w=.075, col=CHROME):
    """Telescopic fork: two legs from the front axle up-back to the steering head (rake ~25 deg)."""
    for sg in (1, -1):
        rod(S, X, REST, (ax, sg * w, R), (ax - .2, sg * w, top), .021, 6, col)


def plate(S, X, x, z, back=True):
    """Blank rear plate (D25: no text): pale panel in a thin black frame."""
    bbox(S, X, REST, x - .012, x, -.1, .1, z, z + .1, BLACK)
    bbox(S, X, REST, x - .018, x - .011, -.092, .092, z + .008, z + .092, PLATE)


def side_stand(S, X, x, z):
    foot = .3
    rod(S, X, REST, (x, .1, z), (x - .08, foot, -foot * math.tan(LEAN) + .015), .013, 5, BLACK)
    bbox(S, X, REST, x - .12, x - .04, foot - .03, foot + .03, -foot * math.tan(LEAN), -foot * math.tan(LEAN) + .012, BLACK)


def centre_stand(S, X, x, z):
    for sg in (1, -1):
        rod(S, X, REST, (x, sg * .11, z), (x - .1, sg * .14, .015), .014, 5, BLACK)
    rod(S, X, REST, (x - .1, -.16, .015), (x - .1, .16, .015), .014, 5, BLACK)


def _underbone(S, X, rack, chrome_fenders, front_prof):
    """Honda Wave / Dream-style underbone (17-inch wire wheels)."""
    R, rx, fx = .29, -.62, .62
    for c in (rx, fx):
        wheel(S, X, c, R, .085, .215, "spoke", CHROME)
    fender(S, X, fx, R, -2.3, -.35, CHROME if chrome_fenders else WHITE, REST if chrome_fenders else PAINT)
    fender(S, X, rx, R, -2.9, -1.7, BLACK, REST, w=.06)
    fork(S, X, fx, R, .84)
    loft(S, X, PAINT, front_prof, .17, WHITE)                                                   # leg shield + frame cover
    tube(S, X, PAINT, [(.4, 0, .82), (.26, 0, .6), (.05, 0, .5)], .05, 6, WHITE)                # underbone spine
    loft(S, X, PAINT, [(-.98, .62), (-.92, .72), (-.6, .8), (-.1, .8), (-.02, .66), (-.12, .48), (-.45, .44), (-.8, .52)], .14, WHITE)   # rear body + side covers
    loft(S, X, REST, [(-.86, .79), (-.82, .86), (-.35, .9), (-.06, .87), (-.04, .8), (-.86, .76)], .13, SEAT)                         # seat
    bbox(S, X, REST, -.28, .16, -.12, .14, .2, .47, GREY, bev=.03)                             # engine + cylinder
    bbox(S, X, REST, .1, .27, -.08, .1, .28, .44, (84, 86, 90), bev=.025)
    bbox(S, X, REST, -.62, -.04, .105, .14, .25, .36, BLACK, bev=.01)                           # chain guard (left)
    for sg in (1, -1):
        rod(S, X, REST, (-.06, sg * .1, .34), (rx, sg * .1, R), .022, 5, BLACK)                # swing arm
        rod(S, X, REST, (rx + .03, sg * .125, R + .02), (rx + .1, sg * .135, .64), .02, 6, CHROME)   # shocks
        rod(S, X, REST, (.02, sg * .12, .3), (.02, sg * .26, .3), .014, 4, BLACK)              # footrests
    tube(S, X, REST, [(.1, -.11, .26), (-.15, -.17, .27), (-.45, -.18, .33), (-.78, -.17, .39)], .042, 8, (118, 120, 124), cap1=True)   # exhaust
    bbox(S, X, REST, -.98, -.94, -.07, .07, .64, .72, TAIL, bev=.012)                          # tail light
    for sg in (1, -1):
        bbox(S, X, REST, -.97, -.93, sg * .12 - .025, sg * .12 + .025, .6, .64, AMBER, bev=.008)
    plate(S, X, -.99, .5)
    bbox(S, X, PAINT, .38, .6, -.17, .17, .86, 1.0, WHITE, bev=.04)                            # handlebar cowl
    bbox(S, X, REST, .585, .61, -.08, .08, .89, .96, LAMP, bev=.012)                            # headlight
    bars(S, X, .45, .99, .34)
    if rack:
        for sg in (1, -1):
            tube(S, X, REST, [(-.55, sg * .13, .82), (-.62, sg * .12, .88), (-1.02, sg * .12, .88)], .011, 5, CHROME)
        for x in (-.7, -.82, -.94, -1.02):
            rod(S, X, REST, (x, -.12, .88), (x, .12, .88), .009, 4, CHROME)


def m_wave():
    S = citygen.Soup(); X = _frame("side")
    _underbone(S, X, True, False, [(.27, .38), (.42, .4), (.5, .8), (.46, .9), (.36, .9), (.3, .62)])
    side_stand(S, X, -.06, .3)
    return S


def m_dream():
    S = citygen.Soup(); X = _frame("side")
    _underbone(S, X, True, True, [(.2, .48), (.42, .44), (.5, .82), (.44, .94), (.3, .9), (.18, .7)])
    side_stand(S, X, -.06, .3)
    return S


def _scooter(S, X, R, rear_prof, apron_prof, cowl, kind, rim, seat_prof, floor_w=.15):
    rx, fx = -.62, .62
    for c in (rx, fx):
        wheel(S, X, c, R, .1, R - .085, kind, rim)
    fender(S, X, fx, R, -2.2, -.4, WHITE)
    fork(S, X, fx, R, .82, w=.07, col=BLACK)
    loft(S, X, PAINT, rear_prof, .165, WHITE)
    loft(S, X, PAINT, apron_prof, .2, WHITE)
    loft(S, X, REST, [(-.18, .29), (.3, .29), (.32, .36), (-.18, .37)], floor_w, BLACK, bands=1)  # floorboard
    loft(S, X, REST, seat_prof, .14, SEAT)
    loft(S, X, PAINT, cowl, .17, WHITE)
    bbox(S, X, REST, -.62, -.04, -.01, .12, .2, .42, GREY, bev=.03)                             # engine / swing arm unit (left)
    rod(S, X, REST, (rx + .05, -.12, R + .02), (rx + .16, -.13, .6), .022, 6, BLACK)           # shock (right)
    tube(S, X, REST, [(-.2, -.1, .24), (-.45, -.17, .3), (-.82, -.17, .4)], .045, 8, (70, 72, 76), cap1=True)   # muffler
    bbox(S, X, REST, rear_prof[0][0] - .02, rear_prof[0][0] + .03, -.08, .08, rear_prof[0][1] + .02, rear_prof[0][1] + .1, TAIL, bev=.012)
    plate(S, X, rear_prof[0][0] - .01, rear_prof[0][1] - .14)
    tube(S, X, REST, [(-.5, .14, .86), (-.82, .12, .86), (-.86, 0, .86), (-.82, -.12, .86), (-.5, -.14, .86)], .013, 5, BLACK)   # grab rail
    bars(S, X, cowl[0][0] + .06, max(p[1] for p in cowl) - .02, .33, col=BLACK)
    centre_stand(S, X, -.22, .26)


def m_vision():
    S = citygen.Soup(); X = _frame("centre")
    _scooter(S, X, .27, [(-.98, .62), (-.9, .74), (-.6, .8), (-.15, .78), (-.1, .55), (-.2, .38), (-.55, .4), (-.85, .5)],
             [(.28, .32), (.36, .32), (.5, .8), (.52, .95), (.44, .98), (.36, .9), (.3, .6)],
             [(.4, .95), (.56, .93), (.61, 1.0), (.52, 1.07), (.38, 1.04)], "disc", (150, 152, 156),
             [(-.88, .8), (-.85, .87), (-.3, .9), (-.12, .87), (-.12, .79), (-.88, .76)])
    bbox(S, X, REST, .6, .625, -.07, .07, .97, 1.02, LAMP, bev=.01)
    return S


def m_airblade():
    S = citygen.Soup(); X = _frame("centre")
    _scooter(S, X, .28, [(-1.0, .72), (-.95, .82), (-.6, .84), (-.15, .8), (-.08, .55), (-.2, .36), (-.6, .38), (-.88, .56)],
             [(.26, .32), (.36, .32), (.55, .78), (.58, .92), (.48, .97), (.38, .88), (.29, .6)],
             [(.42, .94), (.6, .9), (.66, .98), (.55, 1.06), (.4, 1.04)], "alloy", (40, 40, 44),
             [(-.9, .84), (-.86, .9), (-.5, .9), (-.32, .95), (-.12, .9), (-.12, .82), (-.9, .8)])
    bbox(S, X, REST, .52, .6, -.15, .15, .84, .9, LAMP, bev=.015)                              # twin front lamps on the apron
    return S


def m_vespa():
    S = citygen.Soup(); X = _frame("centre")
    R, rx, fx = .23, -.58, .6
    for c in (rx, fx):
        wheel(S, X, c, R, .11, .15, "alloy", (170, 172, 176))
    fender(S, X, fx, R, -2.0, -.3, WHITE, w=.075)
    rod(S, X, REST, (fx, .085, R), (fx - .17, .085, .78), .026, 6, BLACK)                     # single-sided front arm
    loft(S, X, PAINT, [(-.86, .45), (-.8, .62), (-.6, .72), (-.25, .72), (-.08, .56), (-.12, .34), (-.45, .28), (-.72, .32)], .21, WHITE, k=.72)  # round rear cowls
    loft(S, X, PAINT, [(.3, .25), (.38, .25), (.52, .85), (.5, 1.0), (.43, 1.0), (.33, .6)], .21, WHITE, k=.8)       # curved front shield
    loft(S, X, REST, [(-.12, .27), (.32, .27), (.33, .33), (-.12, .34)], .16, BLACK, bands=1)
    loft(S, X, REST, [(-.8, .73), (-.76, .8), (-.3, .82), (-.14, .78), (-.16, .72), (-.8, .7)], .13, (70, 50, 38))   # brown seat
    loft(S, X, PAINT, [(.42, .98), (.58, .97), (.6, 1.04), (.5, 1.09), (.4, 1.07)], .16, WHITE, k=.75)
    bbox(S, X, REST, .585, .61, -.06, .06, 1.0, 1.06, LAMP, bev=.012)
    bbox(S, X, REST, -.9, -.84, -.07, .07, .58, .66, TAIL, bev=.012)
    plate(S, X, -.9, .44)
    tube(S, X, REST, [(-.12, -.06, .22), (-.4, -.16, .26), (-.72, -.16, .34)], .045, 8, (70, 72, 76), cap1=True)
    bars(S, X, .48, 1.05, .32, col=CHROME)
    for x in (-.55, -.66, -.77):
        rod(S, X, REST, (x, -.12, .86), (x, .12, .86), .009, 4, CHROME)
    centre_stand(S, X, -.2, .24)
    return S


def m_delivery():
    """Wave-style underbone on its centre stand with a big plain top box on a wide rack (neutral grey, no brand colours: D25)."""
    S = citygen.Soup(); X = _frame("centre")
    _underbone(S, X, True, False, [(.27, .38), (.42, .4), (.5, .8), (.46, .9), (.36, .9), (.3, .62)])
    centre_stand(S, X, -.2, .26)
    bbox(S, X, REST, -1.1, -.62, -.24, .24, .9, .94, BLACK)                                      # wide rack plate
    bbox(S, X, REST, -1.12, -.6, -.25, .25, .94, 1.4, (126, 130, 134), bev=.025)               # top box
    bbox(S, X, REST, -1.14, -1.12, -.2, .2, 1.0, 1.34, (104, 108, 112))                         # lid seam / rear panel
    return S


# ---------------- LOD (~150-300 tris): one "paint" part, real colours in the vertices ----------------
def _lod_wheel(S, X, cx, R, w):
    W = X.sub(cx, 0.0, R, (1, 0, 0), (0, 0, -1), (0, 1, 0))
    lathe(S, W, PAINT, [(R, -w / 2), (R, w / 2)], 8, TYRE, cap_top=True, cap_bot=True)


def _lod(t):
    import citygen
    S = citygen.Soup(); st = SPEC[t]["stand"]; X = _frame(st)
    R = {"vision": .27, "airblade": .28, "vespa": .23}.get(t, .29)
    for c in (-.6, .6):
        _lod_wheel(S, X, c, R, .1)
    if t in ("wave", "dream", "delivery"):
        loft(S, X, PAINT, [(-.98, .62), (-.6, .8), (-.05, .78), (.3, .62), (.42, .88), (.5, .82), (.3, .4), (-.6, .44)], .15, WHITE, bands=1)
    elif t == "vespa":
        loft(S, X, PAINT, [(-.86, .45), (-.6, .72), (-.1, .7), (.38, .25), (.52, .95), (.42, 1.0), (.3, .3), (-.6, .3)], .2, WHITE, bands=1)
    else:
        loft(S, X, PAINT, [(-.98, .62), (-.6, .8), (-.12, .76), (.3, .32), (.52, .95), (.42, .98), (.3, .3), (-.6, .38)], .17, WHITE, bands=1)
    bbox(S, X, PAINT, -.82, -.1, -.13, .13, .78, .88, SEAT)
    bbox(S, X, PAINT, .4, .5, -.34, .34, .95, 1.0, BLACK)
    if t == "delivery":
        bbox(S, X, PAINT, -1.12, -.6, -.25, .25, .92, 1.4, (126, 130, 134))
    return S


LIB = {"wave": m_wave, "dream": m_dream, "vision": m_vision, "airblade": m_airblade, "vespa": m_vespa, "delivery": m_delivery}
LIB_LO = {t: (lambda t=t: _lod(t)) for t in LIB}


def tri_count(S):
    return len(S.pos) // 3


if __name__ == "__main__":        # quick count without Blender: python pipeline/bikes.py
    import sys, os
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    for t in LIB:
        print(t, "detail", tri_count(LIB[t]()), "lod", tri_count(LIB_LO[t]()))
