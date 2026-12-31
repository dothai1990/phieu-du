"""Real small-object models with thickness, bevels and parts (round 'nhìn gần không giả', 2026-12-23).

Rooftop props (rooftop.LIB -> props.glb nodes Prop_<t>, instanced by web/src/props.js): stainless tank on a stand, blue plastic tank on a pad,
evacuated-tube solar heater, Yagi TV antenna with guy wires, offset satellite dish with feed arm, tarp over a pile, rooftop pots/foam boxes,
laundry posts with sagging lines, AC outdoor unit on rails, small rooftop shed with corrugated roof.
Facade parts (near detail, merged per cell): wall AC unit on L-brackets with pipes + drain hose, sign frame + brackets, shutter hood with
guide rails, awning frame, pots. Local frame: origin at the base centre, +x long axis, z up (props); facade parts use propgeo.Xf.wall.
No randomness inside: shapes are fixed per type (props are instanced) or come from the caller's values (facade parts keep their rng streams).
"""
import math, random
from citygen import Soup
from prim import shade
from propgeo import Xf, bbox, lathe, disc, ring, tube, rod, fillet, quad, tri

I = Xf()
STEEL = (206, 209, 213); STEEL_D = (156, 160, 164); GALV = (166, 170, 168); ANGLE = (92, 94, 96); RUSTY = (118, 92, 72)
PVC = (224, 226, 222); PVC_G = (146, 152, 156); BLUE = (38, 98, 176); BLACK = (36, 36, 38); RED = (176, 44, 38); BRASS = (176, 150, 92)
CONC = (150, 148, 142); AC_W = (232, 232, 226); FAN = (40, 42, 44); INSUL = (214, 214, 208)


def beam(S, X, mat, p0, p1, w, h, col, bev=0.0, up=(0, 0, 1)):
    """Box beam of section w x h from p0 to p1 (local coords of X)."""
    d = tuple(p1[i] - p0[i] for i in range(3)); L = math.sqrt(sum(c * c for c in d)) or 1.0
    d = tuple(c / L for c in d)
    if abs(sum(d[i] * up[i] for i in range(3))) > 0.95:
        up = (1, 0, 0)
    sd = (d[1] * up[2] - d[2] * up[1], d[2] * up[0] - d[0] * up[2], d[0] * up[1] - d[1] * up[0]); sl = math.sqrt(sum(c * c for c in sd))
    sd = tuple(c / sl for c in sd)
    u2 = (sd[1] * d[2] - sd[2] * d[1], sd[2] * d[0] - sd[0] * d[2], sd[0] * d[1] - sd[1] * d[0])
    bbox(S, X.sub(*p0, ex=sd, ey=u2, ez=d), mat, -w / 2, w / 2, -h / 2, h / 2, 0.0, L, col, bev=bev)


def blob(S, X, mat, cx, cy, z0, r, h, n, rings, col, seed=0.0, amp=0.18):
    """Lumpy foliage dome: a lathe-like cap whose radius wobbles with a fixed pseudo-noise (no rng)."""
    def R(k, i):
        return 1.0 + amp * math.sin(k * 2.39 + i * 1.71 + seed * 3.1) * math.cos(k * 1.13 - i * 0.7 + seed)
    for i in range(rings):
        a0, a1 = math.pi / 2 * i / rings, math.pi / 2 * (i + 1) / rings
        for k in range(n):
            b0, b1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
            def P(a, b, kk, ii):
                rr = r * math.cos(a) * R(kk % n, ii); return (cx + rr * math.cos(b), cy + rr * math.sin(b), z0 + h * math.sin(a) * R(kk % n + 7, ii))
            c0 = shade(col, 0.82 + 0.1 * i); c1 = shade(col, 0.82 + 0.1 * (i + 1))
            nm = (math.cos((b0 + b1) / 2), math.sin((b0 + b1) / 2), 0.4 + i)
            if i == rings - 1:
                top = (cx, cy, z0 + h * R(3, rings))
                S.tri_hint(mat, [X.P(*P(a0, b0, k, i)), X.P(*P(a0, b1, k + 1, i)), X.P(*top)], [(0, 0)] * 3, [c0 + (255,), c0 + (255,), c1 + (255,)], X.D(*nm))
            else:
                quad(S, X, mat, P(a0, b0, k, i), P(a0, b1, k + 1, i), P(a1, b1, k + 1, i + 1), P(a1, b0, k, i + 1), nm, [c0 + (255,), c0 + (255,), c1 + (255,), c1 + (255,)])


def leaf_fan(S, X, cx, cy, z0, n, ln, col, seed=0.0):
    """Arching strap leaves (2 segments each, double-sided cloth): palms, lilies, vegetables."""
    for k in range(n):
        a = 2 * math.pi * k / n + seed
        l = ln * (0.75 + 0.25 * math.sin(k * 2.1 + seed))
        p0 = (cx, cy, z0); p1 = (cx + 0.45 * l * math.cos(a), cy + 0.45 * l * math.sin(a), z0 + 0.6 * l)
        p2 = (cx + 0.95 * l * math.cos(a), cy + 0.95 * l * math.sin(a), z0 + 0.45 * l)
        sd = (-math.sin(a), math.cos(a), 0.0); w0, w1 = 0.045, 0.02
        c = shade(col, 0.85 + 0.25 * ((k * 7) % 3) / 2)
        quad(S, X, "cloth", tuple(p0[i] - sd[i] * 0.01 for i in range(3)), tuple(p0[i] + sd[i] * 0.01 for i in range(3)),
             tuple(p1[i] + sd[i] * w0 for i in range(3)), tuple(p1[i] - sd[i] * w0 for i in range(3)), (0, 0, 1), c)
        quad(S, X, "cloth", tuple(p1[i] - sd[i] * w0 for i in range(3)), tuple(p1[i] + sd[i] * w0 for i in range(3)),
             tuple(p2[i] + sd[i] * w1 for i in range(3)), tuple(p2[i] - sd[i] * w1 for i in range(3)), (0, 0, 1), shade(c, 1.08))


# ================================================================== rooftop props
def tank_steel():
    """Vertical stainless tank (~1000 l, Sơn Hà / Tân Á style): ribbed body, domed top + lid, square-tube stand with X braces, outlet with valve, inlet."""
    S = Soup(); h, a = 0.42, 0.33
    for dx in (-a, a):
        for dy in (-a, a):
            bbox(S, I, "paint", dx - 0.02, dx + 0.02, dy - 0.02, dy + 0.02, 0.0, h, ANGLE, skip=("-z",))
            bbox(S, I, "paint", dx - 0.05, dx + 0.05, dy - 0.05, dy + 0.05, 0.0, 0.008, shade(ANGLE, 0.85), skip=("-z",))
    for s in (-1, 1):
        bbox(S, I, "paint", -a - 0.02, a + 0.02, s * a - 0.02, s * a + 0.02, h - 0.04, h, ANGLE)
        bbox(S, I, "paint", s * a - 0.02, s * a + 0.02, -a + 0.02, a - 0.02, h - 0.04, h, ANGLE)
        rod(S, I, "iron", (-a, s * a, 0.04), (a, s * a, h - 0.05), 0.007, 4, ANGLE)
        rod(S, I, "iron", (s * a, a, 0.04), (s * a, -a, h - 0.05), 0.007, 4, ANGLE)
    R, zb, zt = 0.48, h, 1.70
    prof = [(0.0, zb + 0.01), (0.32, zb + 0.03), (0.45, zb + 0.07), (R, zb + 0.14)]
    for zr in (0.80, 1.10, 1.40):
        prof += [(R, zr - 0.03), (R + 0.013, zr), (R, zr + 0.03)]
    prof += [(R, zt), (R - 0.035, zt + 0.065), (0.39, zt + 0.115), (0.26, zt + 0.15), (0.15, zt + 0.163)]
    cols = [shade(STEEL, (0.8 if i < 3 else 0.92 + 0.08 * (z - zb) / (zt - zb)) * (1.06 if r > R else 1.0)) for i, (r, z) in enumerate(prof)]
    lathe(S, I, "iron", prof, 16, cols)
    lathe(S, I, "iron", [(0.15, zt + 0.163), (0.158, zt + 0.17), (0.158, zt + 0.205), (0.14, zt + 0.215), (0.0, zt + 0.222)], 14, STEEL_D)
    zo = zb + 0.2                                                        # outlet: side spigot -> union -> valve -> elbow down -> along the roof
    out = fillet([(R - 0.02, 0.0, zo), (R + 0.17, 0.0, zo), (R + 0.17, 0.0, 0.035), (R + 0.75, 0.0, 0.035)], 0.06, 3)
    tube(S, I, "iron", out, 0.017, 6, GALV)
    bbox(S, I, "paint", R + 0.05, R + 0.11, -0.028, 0.028, zo - 0.03, zo + 0.03, BRASS, bev=0.006)
    bbox(S, I, "paint", R + 0.075, R + 0.085, -0.01, 0.01, zo + 0.03, zo + 0.06, BRASS)
    bbox(S, I, "paint", R + 0.07, R + 0.09, -0.13, 0.0, zo + 0.055, zo + 0.07, RED, bev=0.004)
    inl = fillet([(-R - 0.6, 0.18, 0.03), (-R - 0.12, 0.18, 0.03), (-R - 0.12, 0.18, zt + 0.1), (-0.34, 0.18, zt + 0.1), (-0.34, 0.18, zt + 0.07)], 0.07, 3)
    tube(S, I, "paint", inl, 0.014, 6, PVC)
    return S


def tank_blue():
    """Blue rotomoulded plastic tank (~1000 l) with horizontal grooves, black screw lid, on a rendered brick pad; white PVC pipes."""
    S = Soup()
    bbox(S, I, "paint", -0.6, 0.6, -0.6, 0.6, 0.0, 0.22, CONC, bev=0.02, skip=("-z",))
    R, zb = 0.52, 0.22
    prof = [(0.0, zb + 0.005), (0.44, zb + 0.01), (R, zb + 0.08)]
    z = zb + 0.18
    for _ in range(6):
        prof += [(R, z), (R - 0.02, z + 0.035), (R, z + 0.07)]
        z += 0.19
    prof += [(R, z), (R - 0.05, z + 0.1), (0.38, z + 0.17), (0.22, z + 0.2)]
    cols = [shade(BLUE, 0.78 if r < R - 0.01 and i > 2 else 0.95) for i, (r, _) in enumerate(prof)]
    lathe(S, I, "paint", prof, 14, cols)
    zt = z + 0.2
    lathe(S, I, "paint", [(0.22, zt), (0.23, zt + 0.01), (0.23, zt + 0.06), (0.21, zt + 0.075), (0.0, zt + 0.08)], 12, BLACK)
    for k in range(6):                                                    # lid grip ribs
        an = 2 * math.pi * k / 6
        bbox(S, I.rotz(0.0, 0.0, zt + 0.01, an), "paint", 0.225, 0.245, -0.012, 0.012, 0.0, 0.05, BLACK)
    zo = zb + 0.12
    tube(S, I, "paint", fillet([(R - 0.02, 0.0, zo), (R + 0.2, 0.0, zo), (R + 0.2, 0.0, 0.03), (R + 0.8, 0.0, 0.03)], 0.06, 3), 0.018, 6, PVC)
    bbox(S, I, "paint", R + 0.06, R + 0.13, -0.03, 0.03, zo - 0.03, zo + 0.03, RED, bev=0.006)
    tube(S, I, "paint", fillet([(-0.9, -0.2, 0.03), (-R - 0.1, -0.2, 0.03), (-R - 0.1, -0.2, zt - 0.05), (-0.3, -0.2, zt - 0.05), (-0.3, -0.2, zt - 0.09)], 0.07, 3), 0.014, 6, PVC_G)
    return S


def solar():
    """Evacuated-tube solar water heater: stainless tank on top, 15 glass tubes sloping down to a bottom rail, aluminium frame (2 triangles + braces)."""
    S = Soup()
    lo, hi = (0.82, 0.26), (-0.72, 1.02)                             # (y, z) of the tube ends: bottom rail / tank
    ty, tz, TR = -0.88, 1.17, 0.22
    T = I.sub(0.0, ty, tz, ex=(0, 1, 0), ey=(0, 0, 1), ez=(1, 0, 0))
    prof = [(0.0, -0.87), (0.13, -0.865), (0.2, -0.85), (TR, -0.82), (TR, 0.82), (0.2, 0.85), (0.13, 0.865), (0.0, 0.87)]
    lathe(S, T, "iron", prof, 16, [PVC_G, PVC_G, PVC_G, STEEL, STEEL, PVC_G, PVC_G, PVC_G])
    for k in range(15):
        x = -0.7 + 1.4 * k / 14
        rod(S, I, "iron", (x, lo[0], lo[1]), (x, hi[0], hi[1]), 0.029, 6, (30, 36, 54))
        rod(S, I, "paint", (x, lo[0] + 0.05, lo[1] - 0.03), (x, lo[0] - 0.03, lo[1] + 0.02), 0.034, 6, (70, 72, 76), caps=True)
    beam(S, I, "paint", (-0.82, lo[0] + 0.03, lo[1] - 0.02), (0.82, lo[0] + 0.03, lo[1] - 0.02), 0.05, 0.05, (190, 192, 194), bev=0.006)
    for x in (-0.78, 0.78):
        beam(S, I, "paint", (x, lo[0] + 0.06, 0.0), (x, ty, 0.0), 0.035, 0.035, (180, 182, 184))                    # base rail
        beam(S, I, "paint", (x, lo[0] + 0.05, 0.02), (x, ty + 0.03, tz - 0.2), 0.035, 0.035, (190, 192, 194))         # sloping rail
        beam(S, I, "paint", (x, ty, 0.0), (x, ty, tz - 0.18), 0.035, 0.035, (180, 182, 184))                         # rear leg
        beam(S, I, "paint", (x, ty, tz * 0.45), (x, 0.0, 0.62), 0.025, 0.025, (176, 178, 180))                       # brace
        bbox(S, I, "paint", x - 0.05, x + 0.05, lo[0] - 0.02, lo[0] + 0.14, 0.0, 0.01, (120, 120, 118), skip=("-z",))
        bbox(S, I, "paint", x - 0.05, x + 0.05, ty - 0.08, ty + 0.08, 0.0, 0.01, (120, 120, 118), skip=("-z",))
    for x in (-0.78, 0.78):
        beam(S, I, "paint", (x, ty - 0.12, tz - 0.21), (x, ty + 0.12, tz - 0.21), 0.04, 0.03, (190, 192, 194))         # tank saddle
    beam(S, I, "paint", (-0.8, ty, 0.5), (0.8, ty, 0.5), 0.03, 0.03, (176, 178, 180))
    tube(S, I, "paint", fillet([(0.87, ty, tz - 0.08), (1.0, ty, tz - 0.08), (1.0, ty, 0.03), (1.0, ty + 0.9, 0.03)], 0.06, 3), 0.014, 6, PVC)
    return S


def antenna():
    """Rooftop TV antenna: galvanised mast on a base plate, 3 guy wires, UHF Yagi (boom, 9 directors, folded dipole + balun, 3-rod reflector)
    and a smaller crossed VHF element lower down; coax cable along the mast."""
    S = Soup()
    bbox(S, I, "paint", -0.16, 0.16, -0.16, 0.16, 0.0, 0.012, (120, 120, 116), bev=0.004, skip=("-z",))
    lathe(S, I, "paint", [(0.05, 0.012), (0.05, 0.1), (0.03, 0.12)], 8, (130, 130, 126))
    rod(S, I, "iron", (0, 0, 0.1), (0, 0, 3.62), 0.021, 8, GALV, caps=True)
    for an in (0.4, 2.5, 4.6):
        rod(S, I, "iron", (0, 0, 2.45), (1.35 * math.cos(an), 1.35 * math.sin(an), 0.02), 0.003, 3, (70, 70, 72))
        bbox(S, I, "paint", 1.35 * math.cos(an) - 0.05, 1.35 * math.cos(an) + 0.05, 1.35 * math.sin(an) - 0.05, 1.35 * math.sin(an) + 0.05, 0.0, 0.05, CONC, skip=("-z",))
    lathe(S, I, "paint", [(0.03, 2.42), (0.03, 2.48)], 8, (90, 90, 90))
    zt = 3.5
    bbox(S, I, "paint", -0.04, 0.04, -0.035, 0.035, zt - 0.06, zt + 0.06, (90, 92, 94))                                 # mast clamp
    beam(S, I, "iron", (-0.78, 0, zt), (0.9, 0, zt), 0.018, 0.018, (176, 178, 176))
    for k in range(9):
        x = 0.06 + 0.1 * k; L = 0.46 - 0.016 * k
        rod(S, I, "iron", (x, -L / 2, zt), (x, L / 2, zt), 0.004, 4, (188, 190, 188))
    for dz in (-0.14, 0.0, 0.14):
        rod(S, I, "iron", (-0.74, -0.3, zt + dz), (-0.74, 0.3, zt + dz), 0.004, 4, (176, 178, 176))
    rod(S, I, "iron", (-0.74, 0.0, zt - 0.16), (-0.74, 0.0, zt + 0.16), 0.006, 4, (176, 178, 176))
    for dz in (0.0, 0.035):
        rod(S, I, "iron", (-0.42, -0.27, zt + dz), (-0.42, 0.27, zt + dz), 0.005, 4, (188, 190, 188))
    bbox(S, I, "paint", -0.46, -0.38, -0.04, 0.04, zt - 0.07, zt - 0.01, BLACK, bev=0.006)
    z2 = 2.95
    for an in (0.0, math.pi / 2):
        c, s = math.cos(an), math.sin(an)
        rod(S, I, "iron", (-0.42 * c, -0.42 * s, z2), (0.42 * c, 0.42 * s, z2), 0.006, 4, (176, 178, 176))
    tube(S, I, "paint", [(-0.4, 0.0, zt - 0.04), (-0.05, 0.03, zt - 0.3), (0.025, 0.03, zt - 0.6), (0.025, 0.03, 0.15), (0.3, 0.2, 0.01)], 0.004, 3, BLACK)
    return S


def dish():
    """Offset-style satellite dish (~0.8 m) on a pole with base plate: dish with rolled rim, back bracket, feed arm, LNB + horn, cable."""
    S = Soup()
    bbox(S, I, "paint", -0.18, 0.18, -0.18, 0.18, 0.0, 0.012, (120, 120, 116), bev=0.004, skip=("-z",))
    for an in (0.0, 2.1, 4.2):
        beam(S, I, "paint", (0.16 * math.cos(an), 0.16 * math.sin(an), 0.012), (0.03 * math.cos(an), 0.03 * math.sin(an), 0.35), 0.02, 0.006, (120, 120, 116))
    rod(S, I, "iron", (0, 0, 0.0), (0, 0, 1.08), 0.026, 8, (150, 152, 150), caps=True)
    el = math.radians(42); ax = (math.cos(el), 0.0, math.sin(el))
    c0 = (0.09, 0.0, 1.06)
    D = I.sub(*c0, ex=(0, 1, 0), ey=(-ax[2], 0, ax[0]), ez=ax)
    F = 0.3
    prof = [(r, r * r / (4 * F)) for r in (0.0, 0.1, 0.2, 0.3, 0.4)] + [(0.418, 0.137), (0.424, 0.122)]
    lathe(S, D, "iron", prof, 20, [(214, 216, 212)] * 5 + [(196, 198, 194)] * 2)
    bbox(S, D, "paint", -0.07, 0.07, -0.07, 0.07, -0.08, 0.0, (110, 112, 112), bev=0.008)
    beam(S, I, "paint", (0.0, 0.0, 1.02), (c0[0] - ax[0] * 0.06, 0.0, c0[2] - ax[2] * 0.06), 0.06, 0.05, (110, 112, 112))
    arm0 = D.P(0.0, -0.39, 0.125); foc = D.P(0.0, -0.02, F - 0.02)
    O = (D.o[0], D.o[1], D.o[2])
    beam(S, I, "paint", tuple(arm0[i] - O[i] + c0[i] for i in range(3)), tuple(foc[i] - O[i] + c0[i] for i in range(3)), 0.022, 0.018, (196, 198, 194))
    lathe(S, D.sub(0.0, -0.02, F - 0.04), "paint", [(0.045, 0.0), (0.045, 0.03), (0.028, 0.05), (0.028, 0.13), (0.0, 0.135)], 10, (64, 66, 70))
    tube(S, I, "paint", [tuple(foc[i] - O[i] + c0[i] for i in range(3)), (0.05, -0.02, 0.98), (0.03, 0.03, 0.4), (0.03, 0.03, 0.05), (0.35, 0.2, 0.01)], 0.004, 3, BLACK)
    return S


def tarp(green=False):
    """Tarp thrown over a pile (sagging heightfield cloth that drapes to the roof), two ropes over the top, bricks and an old tyre as weights."""
    S = Soup(); c = (62, 128, 86) if green else (46, 100, 178)
    L, Wd, H = 2.3, 1.6, 0.55
    nx, ny = 9, 7

    def h(i, j):
        u, v = 2 * i / nx - 1, 2 * j / ny - 1
        base = max(0.0, 1 - abs(u) ** 3) * max(0.0, 1 - abs(v) ** 2.2)
        return H * base * (1 + 0.12 * math.sin(i * 1.9 + j * 0.7) * math.sin(j * 2.3))
    P = [[(-L / 2 + L * i / nx, -Wd / 2 + Wd * j / ny, h(i, j) + 0.01) for j in range(ny + 1)] for i in range(nx + 1)]
    for i in range(nx):
        for j in range(ny):
            k = 0.86 + 0.14 * math.sin(i * 1.3 + j * 2.1)
            quad(S, I, "cloth", P[i][j], P[i + 1][j], P[i + 1][j + 1], P[i][j + 1], (0, 0, 1), shade(c, k))
    for x in (-0.45, 0.5):
        i = int(round((x + L / 2) / L * nx))
        pts = [(P[i][j][0], P[i][j][1], P[i][j][2] + 0.012) for j in range(ny + 1)]
        tube(S, I, "paint", pts, 0.008, 3, (210, 190, 120))
    for x, y in ((-L / 2 + 0.05, -Wd / 2 + 0.05), (L / 2 - 0.08, Wd / 2 - 0.05), (-L / 2 + 0.1, Wd / 2 - 0.08)):
        bbox(S, I, "paint", x - 0.11, x + 0.11, y - 0.055, y + 0.055, 0.0, 0.065, (150, 86, 66), bev=0.01, skip=("-z",))
    T = I.sub(L / 2 - 0.15, -Wd / 2 + 0.2, 0.0)
    prof = [(0.18 + 0.1 * math.cos(a) * 0.9, 0.09 + 0.09 * math.sin(a)) for a in [-math.pi / 2 + math.pi * k / 4 for k in range(5)]]
    lathe(S, T, "paint", prof, 12, (34, 34, 34))
    return S


def plants():
    """Rooftop garden corner: white foam box with greens, glazed pot with a shrub, terracotta pot with strap leaves, two small black pots."""
    S = Soup()
    B = I.rotz(-0.25, -0.25, 0.0, 0.2)
    bbox(S, B, "paint", -0.3, 0.3, -0.2, 0.2, 0.0, 0.3, (234, 234, 228), bev=0.012, skip=("-z", "+z"))
    for (a, b), nm in ((((-0.28, -0.18), (0.28, -0.18)), (0, 1, 0)), (((0.28, 0.18), (-0.28, 0.18)), (0, -1, 0)),
                       (((-0.28, 0.18), (-0.28, -0.18)), (1, 0, 0)), (((0.28, -0.18), (0.28, 0.18)), (-1, 0, 0))):
        quad(S, B, "paint", (a[0], a[1], 0.24), (b[0], b[1], 0.24), (b[0], b[1], 0.3), (a[0], a[1], 0.3), nm, (210, 210, 204))
    quad(S, B, "paint", (-0.29, -0.19, 0.3), (0.29, -0.19, 0.3), (0.29, -0.17, 0.3), (-0.29, -0.17, 0.3), (0, 0, 1), (240, 240, 236))
    quad(S, B, "paint", (-0.29, 0.17, 0.3), (0.29, 0.17, 0.3), (0.29, 0.19, 0.3), (-0.29, 0.19, 0.3), (0, 0, 1), (240, 240, 236))
    quad(S, B, "paint", (-0.28, -0.18, 0.24), (0.28, -0.18, 0.24), (0.28, 0.18, 0.24), (-0.28, 0.18, 0.24), (0, 0, 1), (70, 52, 40))
    for k in range(3):
        leaf_fan(S, B, -0.18 + 0.18 * k, 0.0, 0.24, 6, 0.22, (70, 140, 60), seed=k * 1.7)
    G = I.sub(0.08, -0.32, 0.0)                                          # glazed pot + shrub
    lathe(S, G, "paint", [(0.13, 0.0), (0.19, 0.06), (0.22, 0.2), (0.205, 0.33), (0.225, 0.35), (0.225, 0.375), (0.195, 0.375), (0.19, 0.34)],
          12, [(40, 70, 120), (52, 92, 150), (60, 104, 164), (60, 104, 164), (230, 230, 224), (230, 230, 224), (200, 200, 196), (60, 50, 40)])
    disc(S, G, "paint", 0, 0, 0.34, 0.19, 12, (64, 48, 36))
    from signage import leaves                                            # late import: signage imports this module
    rs = random.Random(31)
    leaves(S, 0.08, -0.32, 0.56, 0.3, 0.26, 60, 0.13, rs, (66, 100, 48), soil=0.33)
    T = I.sub(0.42, 0.08, 0.0)                                           # terracotta pot + strap leaves
    lathe(S, T, "paint", [(0.12, 0.0), (0.17, 0.3), (0.19, 0.31), (0.19, 0.35), (0.165, 0.35), (0.16, 0.3)], 12,
          [(150, 78, 52), (178, 96, 64), (186, 102, 70), (186, 102, 70), (160, 86, 58), (60, 46, 36)])
    disc(S, T, "paint", 0, 0, 0.3, 0.16, 12, (66, 50, 38))
    leaf_fan(S, T, 0, 0, 0.3, 9, 0.62, (64, 128, 58), seed=0.4)
    for x, y in ((-0.05, 0.3), (0.2, 0.42)):                             # small black plastic pots with herbs
        P2 = I.sub(x, y, 0.0)
        lathe(S, P2, "paint", [(0.08, 0.0), (0.11, 0.18), (0.12, 0.19), (0.105, 0.19)], 10, BLACK)
        disc(S, P2, "paint", 0, 0, 0.17, 0.105, 10, (60, 46, 36))
        leaves(S, x, y, 0.25, 0.13, 0.11, 18, 0.085, rs, (92, 128, 58), soil=0.16)
    return S


def laundry():
    """Laundry frame: two galvanised posts with base flanges and T heads, two sagging wires, garments with folds on plastic hangers."""
    S = Soup()
    for x in (-1.5, 1.5):
        lathe(S, I.sub(x, 0, 0), "paint", [(0.07, 0.0), (0.07, 0.012), (0.03, 0.03)], 8, (130, 130, 126))
        rod(S, I, "iron", (x, 0, 0.0), (x, 0, 1.95), 0.022, 8, GALV, caps=True)
        rod(S, I, "iron", (x, -0.2, 1.92), (x, 0.2, 1.92), 0.015, 6, GALV, caps=True)
    cols = [(220, 70, 70), (70, 110, 200), (240, 235, 220), (230, 190, 60), (90, 160, 100), (200, 120, 180), (60, 70, 90), (245, 245, 240)]
    for yw in (-0.16, 0.16):
        wire = [(-1.5 + 3.0 * k / 8, yw, 1.92 - 0.09 * math.sin(math.pi * k / 8)) for k in range(9)]
        tube(S, I, "paint", wire, 0.003, 3, (60, 60, 60))
    for k in range(8):
        x = -1.25 + k * 0.36; yw = -0.16 if k % 2 == 0 else 0.16
        zw = 1.92 - 0.09 * math.sin(math.pi * (x + 1.5) / 3.0)
        wd = 0.3 + 0.05 * ((k * 5) % 3); hh = 0.45 + 0.12 * ((k * 7) % 4)
        tri(S, I, "paint", (x, yw, zw), (x - wd / 2, yw, zw - 0.1), (x + wd / 2, yw, zw - 0.1), (0, 1, 0), (200, 200, 196) if k % 3 else (90, 160, 200))
        nc = 3
        for j in range(nc):
            def Pt(i, down):
                fold = 0.03 * math.sin(i * 2.3 + k) if 0 < i < nc else 0.0
                return (x - wd / 2 + wd * i / nc, yw + fold, zw - 0.1 - down)
            s0 = hh * (1 + 0.08 * math.sin(j * 1.7 + k)); s1 = hh * (1 + 0.08 * math.sin((j + 1) * 1.7 + k))
            quad(S, I, "cloth", Pt(j, 0), Pt(j + 1, 0), Pt(j + 1, s1), Pt(j, s0), (0, 1, 0), shade(cols[k], 0.9 + 0.12 * (j % 2)))
    return S


def ac_body(S, X, W=0.8, D=0.3, H=0.55, lod=2, back_skip=False):
    """Split-system outdoor unit, front = +y, back at y=0, base at z=0, centred on x. lod 2 rooftop / 1 facade / 0 far facade."""
    bbox(S, X, "paint", -W / 2, W / 2, 0.0, D, 0.0, H, AC_W, bev=0.012 if lod else 0.0, skip=("-y",) if back_skip else (), cside=shade(AC_W, 0.95))
    cx, cz, R = -0.08 * W / 0.8, H * 0.52, min(H * 0.4, W * 0.28)
    F = X.sub(cx, D, cz, ex=(1, 0, 0), ey=(0, 0, -1), ez=(0, 1, 0))     # fan frame: z out of the front face
    n = 16 if lod >= 2 else 12
    disc(S, F, "paint", 0, 0, 0.002, R, n, FAN)
    if lod == 0:
        return
    for k in range(3):                                                    # fan blades behind the grille
        a = 2 * math.pi * k / 3
        tri(S, F, "iron", (0, 0, 0.006), (R * 0.9 * math.cos(a), R * 0.9 * math.sin(a), 0.006), (R * 0.85 * math.cos(a + 0.9), R * 0.85 * math.sin(a + 0.9), 0.006), (0, 0, 1), (70, 72, 74))
    rings = (R * 0.36, R * 0.68, R * 0.98) if lod >= 2 else (R * 0.5, R * 0.95)
    for r in rings:
        ring(S, F, "iron", r, 0.014, 0.008 if r < R * 0.9 else 0.018, n, (60, 62, 64) if r < R * 0.9 else shade(AC_W, 0.9))
    for a in ((0.0, math.pi / 2) if lod >= 2 else (math.pi / 4,)):
        c, s = math.cos(a), math.sin(a)
        quad(S, F, "iron", (-R * c - 0.004 * s, -R * s + 0.004 * c, 0.014), (R * c - 0.004 * s, R * s + 0.004 * c, 0.014),
             (R * c + 0.004 * s, R * s - 0.004 * c, 0.014), (-R * c + 0.004 * s, -R * s - 0.004 * c, 0.014), (0, 0, 1), (60, 62, 64))
    quad(S, X, "paint", (-W / 2 - 0.002, 0.03, 0.05), (-W / 2 - 0.002, D - 0.03, 0.05), (-W / 2 - 0.002, D - 0.03, H - 0.05), (-W / 2 - 0.002, 0.03, H - 0.05), (-1, 0, 0), (92, 96, 98))
    if lod >= 2:
        for k in range(5):
            z = 0.08 + (H - 0.16) * k / 4
            quad(S, X, "paint", (-W / 2 - 0.004, 0.03, z), (-W / 2 - 0.004, D - 0.03, z), (-W / 2 - 0.004, D - 0.03, z + 0.012), (-W / 2 - 0.004, 0.03, z + 0.012), (-1, 0, 0), (150, 152, 150))
    bbox(S, X, "paint", W / 2 - 0.17, W / 2 - 0.01, D, D + 0.006, 0.06, H * 0.55, shade(AC_W, 0.93))      # service cover
    for z in ((0.1, 0.17) if lod >= 2 else (0.13,)):
        rod(S, X, "paint", (W / 2, D * 0.35, z), (W / 2 + 0.05, D * 0.35, z), 0.012, 6, BRASS, caps=True)


def ac_roof():
    S = Soup()
    for x in (-0.3, 0.3):
        beam(S, I, "paint", (x, -0.05, 0.03), (x, 0.38, 0.03), 0.05, 0.06, (96, 98, 100))
        for y in (-0.02, 0.35):
            bbox(S, I, "paint", x - 0.05, x + 0.05, y - 0.04, y + 0.04, 0.0, 0.01, BLACK, skip=("-z",))
    ac_body(S, I.sub(0.0, -0.15 + 0.15, 0.06), lod=2)
    tube(S, I, "paint", fillet([(0.45, 0.105, 0.21), (0.55, 0.105, 0.21), (0.55, 0.105, 0.04), (0.55, -0.9, 0.04)], 0.06, 3), 0.024, 6, INSUL)
    return S


def shed():
    """Small rooftop room / store: rendered block walls with a dirty plinth, corrugated sheet roof with overhang, steel door, barred window."""
    S = Soup(); wc = (178, 172, 156)
    bbox(S, I, "paint", -1.0, 1.0, -0.75, 0.75, 0.0, 1.9, wc, bev=0.02, skip=("-z",), cside=shade(wc, 0.92))
    bbox(S, I, "paint", -1.006, 1.006, -0.756, 0.756, 0.0, 0.16, shade(wc, 0.7), skip=("-z", "+z"))
    n = 14; x0, x1 = -1.15, 1.15
    for k in range(n):
        xa, xb = x0 + (x1 - x0) * k / n, x0 + (x1 - x0) * (k + 1) / n
        xm = (xa + xb) / 2
        for p, q, za, zb in ((xa, xm, 0.0, 0.025), (xm, xb, 0.025, 0.0)):
            col = shade((150, 74, 52), 0.9 + 0.12 * ((k // 4) % 2))
            quad(S, I, "iron", (p, -0.92, 1.86 + za), (q, -0.92, 1.86 + zb), (q, 0.92, 2.16 + zb), (p, 0.92, 2.16 + za), (0, -0.3, 1), col)
    beam(S, I, "paint", (-1.12, 0.9, 2.12), (1.12, 0.9, 2.12), 0.05, 0.07, (110, 90, 70))
    bbox(S, I, "paint", 0.36, 1.04 - 0.02, -0.79, -0.75, 0.0, 1.88, (70, 74, 78), bev=0.006, skip=("-z", "+y"))       # door frame
    bbox(S, I, "paint", 0.41, 0.97, -0.785, -0.755, 0.02, 1.82, (60, 92, 104), bev=0.004, skip=("+y",))
    for z in (0.5, 1.3):
        quad(S, I, "paint", (0.46, -0.787, z), (0.92, -0.787, z), (0.92, -0.787, z + 0.4), (0.46, -0.787, z + 0.4), (0, -1, 0), (52, 82, 94))
    rod(S, I, "paint", (0.48, -0.79, 0.95), (0.48, -0.84, 0.95), 0.01, 4, (180, 180, 176), caps=True)
    bbox(S, I, "paint", -0.72, -0.08, -0.79, -0.75, 0.98, 1.58, (200, 198, 190), bev=0.005, skip=("+y",))
    quad(S, I, "paint", (-0.68, -0.792, 1.02), (-0.12, -0.792, 1.02), (-0.12, -0.792, 1.54), (-0.68, -0.792, 1.54), (0, -1, 0), (60, 74, 86))
    for k in range(5):
        x = -0.66 + 0.13 * k
        rod(S, I, "iron", (x, -0.8, 1.02), (x, -0.8, 1.54), 0.007, 4, (56, 54, 52))
    bbox(S, I, "paint", 0.3, 1.1, -1.05, -0.75, 0.0, 0.14, CONC, bev=0.01, skip=("-z",))
    return S


# ================================================================== facade parts (near detail)
def ac_wall(N, f, uc, v0, lod=1, drain=True):
    """Wall-hung outdoor unit on two L-brackets (arm + strut + wall plate), insulated pipe pair into the wall, drain hose. Unit bottom at v0."""
    gap = 0.06
    X = Xf.wall(f, uc, 0.0, v0)
    ac_body(N, X.sub(0.0, gap, 0.0), lod=lod)
    for x in (-0.28, 0.28):
        bbox(N, X, "paint", x - 0.02, x + 0.02, 0.0, gap + 0.36, -0.035, 0.0, (78, 80, 80))
        if lod:
            bbox(N, X, "paint", x - 0.022, x + 0.022, 0.0, 0.008, -0.4, 0.0, (78, 80, 80), skip=("-y",))
            beam(N, X, "paint", (x, 0.004, -0.37), (x, gap + 0.27, -0.03), 0.03, 0.006, (78, 80, 80))
    if lod:
        tube(N, X, "paint", fillet([(0.4, gap + 0.105, 0.13), (0.5, gap + 0.105, 0.13), (0.5, 0.0, 0.13)], 0.05, 2), 0.022, 4, INSUL)
    if drain and lod:
        tube(N, X, "paint", [(0.3, gap + 0.15, 0.0), (0.33, gap + 0.17, -0.18), (0.36, gap + 0.12, -0.45), (0.37, gap + 0.06, -0.7)], 0.007, 3, (60, 62, 64))


def sign_frame(N, f, u0, u1, v0, v1, wf, col, deep=True):
    """Aluminium/iron edge frame round a sign board face (4 bars standing proud of the face) + a short side return; `wf(u)` = face distance."""
    t, p = 0.03, 0.018
    for (ua, ub, va, vb) in ((u0 - t, u1 + t, v1, v1 + t), (u0 - t, u1 + t, v0 - t, v0), (u0 - t, u0, v0, v1), (u1, u1 + t, v0, v1)):
        wm = wf((ua + ub) / 2)
        X = Xf.wall(f, 0.0, 0.0, 0.0)
        bbox(N, X, "paint", ua, ub, wm - (0.05 if deep else 0.02), wm + p, va, vb, col, skip=("-y",))


def sign_brackets(N, f, us, v, w, col):
    """L-brackets holding a board off the wall: horizontal arm + diagonal strut + wall plate (real section, not a ribbon)."""
    X = Xf.wall(f, 0.0, 0.0, 0.0)
    for u in us:
        bbox(N, X, "paint", u - 0.017, u + 0.017, 0.0, w, v - 0.035, v, col)
        beam(N, X, "paint", (u, 0.004, v - 0.32), (u, w * 0.8, v - 0.03), 0.025, 0.006, col)
        bbox(N, X, "paint", u - 0.03, u + 0.03, 0.0, 0.008, v - 0.36, v + 0.01, col, skip=("-y",))


def shutter_hood(N, f, ua, ub, top):
    """Roller-shutter hood: box with a rounded front (quarter-round section), end caps, guide rails down both jambs, bottom bar."""
    X = Xf.wall(f, 0.0, 0.0, 0.0)
    col, d, h = (128, 128, 124), 0.24, 0.3
    bbox(N, X, "paint", ua, ub, 0.0, d * 0.45, top, top + h, col, skip=("-y",))
    prof = [(d * 0.45 + d * 0.55 * math.sin(math.pi / 2 * k / 4), top + h * 0.5 - h * 0.5 * math.cos(math.pi / 2 * k / 4)) for k in range(5)]
    for k in range(4):
        (w0, z0), (w1, z1) = prof[k], prof[k + 1]
        quad(N, X, "paint", (ua, w0, z0), (ub, w0, z0), (ub, w1, z1), (ua, w1, z1), (0, z1 - z0, -(w1 - w0)), shade(col, 0.86 + 0.05 * k))
    quad(N, X, "paint", (ua, d * 0.45, top + h * 0.5), (ub, d * 0.45, top + h * 0.5), (ub, d, top + h * 0.5), (ua, d, top + h * 0.5), (0, 0, 1), shade(col, 1.05))
    quad(N, X, "paint", (ua, d, top + h * 0.5), (ub, d, top + h * 0.5), (ub, d, top + h), (ua, d, top + h), (0, 1, 0), col)
    for u, s in ((ua, -1), (ub, 1)):
        bbox(N, X, "paint", u - 0.012 if s < 0 else u, u if s < 0 else u + 0.012, 0.0, d, top, top + h, shade(col, 0.8), skip=("-y",))
        bbox(N, X, "paint", u + (0.0 if s < 0 else -0.06), u + (0.06 if s < 0 else 0.0), 0.0, 0.05, 0.0, top, (110, 110, 108), skip=("-y",))
    bbox(N, X, "paint", ua + 0.06, ub - 0.06, 0.0, 0.045, top - 0.02, top + 0.02, (96, 96, 94), skip=("-y",))
