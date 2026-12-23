"""Rooftop clutter: a small library of real-scale props (each <= 300 tris, origin at the base centre, local +X = long axis) and the placement
of instances on flat roofs (web/assets/props.glb + roofprops.json, instanced by the web). Pure Python, deterministic from the lot seed.

Local prop frame (Blender): x east-ish, y north-ish, z up; in the GLB it becomes x, y up, -z. Instance rotation `ry` (about +Y, scene) is
atan2(uy, ux) of the wanted local-x direction in Blender coordinates.
"""
import math, random
import osmdata as O
import bldg as BG
from citygen import Soup
from prim import obox, cyl, dome, hcyl, strip, shade, col4

# type -> (collision radius m, weights by typology (tube, old, french, modern, tập thể))
RAD = {"tank": 0.75, "tank2": 0.75, "solar": 1.0, "antenna": 0.4, "dish": 0.5, "tarp": 1.3, "tarp2": 1.3, "plant": 0.7, "laundry": 1.6, "ac": 0.6, "box": 1.4}
W = {BG.T_TUBE: {"tank": 12, "tank2": 7, "solar": 8, "antenna": 14, "dish": 8, "tarp": 6, "tarp2": 4, "plant": 14, "laundry": 12, "ac": 8, "box": 6},
     BG.T_OLD: {"antenna": 20, "plant": 20, "tank": 12, "laundry": 12, "tarp": 6, "ac": 6},
     BG.T_FR: {"antenna": 20, "dish": 20, "ac": 25, "plant": 10, "tank": 10, "box": 10},
     BG.T_MOD: {"ac": 40, "tank": 14, "tank2": 6, "dish": 15, "antenna": 8, "box": 15},
     BG.T_TT: {"laundry": 24, "tank": 12, "tank2": 6, "antenna": 18, "dish": 14, "plant": 10, "ac": 8, "solar": 8}}
STEEL, BLUE_T, GREY = (206, 209, 213), (52, 104, 176), (150, 152, 150)


# ------------------------------------------------------------------ library
def p_tank(blue=False):
    S = Soup(); c = BLUE_T if blue else STEEL
    for dx in (-0.36, 0.36):
        for dy in (-0.36, 0.36):
            obox(S, "paint", dx, dy, 0.0, 1, 0, 0.05, 0.05, 0.5, (90, 92, 94))
    obox(S, "paint", 0, 0, 0.45, 1, 0, 0.85, 0.85, 0.04, (90, 92, 94))
    cyl(S, "paint", 0, 0, 0.49, 0.5, 1.0, 14, c, cap=False)
    dome(S, "paint", 0, 0, 1.49, 0.5, 0.2, 14, shade(c, 1.05), 2)
    cyl(S, "paint", 0, 0, 1.69, 0.12, 0.05, 8, (40, 40, 44))
    cyl(S, "paint", 0, 0, 0.49, 0.52, 0.05, 14, shade(c, 0.8), cap=False)
    cyl(S, "paint", 0, 0, 1.44, 0.52, 0.05, 14, shade(c, 0.8), cap=False)
    return S


def p_solar():
    S = Soup()
    ux, uy = 1, 0
    x0, ww = -0.65, 1.3
    lo, hi = (0.8, 0.28), (-0.8, 1.0)                         # (y, z) low edge / high edge of the tube plane
    for k in range(13):
        x = x0 + ww * k / 12
        strip(S, "iron", (x, lo[0], lo[1]), (x, hi[0], hi[1]), 0.06, (28, 40, 78), (1, 0, 0))
    strip(S, "iron", (0, lo[0], lo[1] - 0.01), (0, hi[0], hi[1] - 0.01), 1.4, (200, 204, 206), (1, 0, 0))
    hcyl(S, "paint", 0, hi[0] - 0.12, hi[1] + 0.24, ux, uy, 0.2, 1.4, 12, (214, 216, 220))
    for x in (-0.6, 0.6):
        obox(S, "paint", x, hi[0] - 0.05, 0.0, 1, 0, 0.05, 0.05, hi[1] + 0.02, (96, 98, 100))
        obox(S, "paint", x, lo[0], 0.0, 1, 0, 0.05, 0.05, lo[1], (96, 98, 100))
        obox(S, "paint", x, 0.0, 0.0, 1, 0, 0.04, 1.7, 0.05, (96, 98, 100))
    return S


def p_antenna():
    S = Soup()
    obox(S, "paint", 0, 0, 0.0, 1, 0, 0.35, 0.35, 0.08, (120, 120, 116))
    obox(S, "paint", 0, 0, 0.08, 1, 0, 0.045, 0.045, 3.5, (150, 152, 150))
    zt = 3.35
    obox(S, "paint", 0, 0, zt, 1, 0, 0.9, 0.025, 0.025, (170, 172, 170))
    for k, L in enumerate((0.8, 0.74, 0.68, 0.62, 0.56, 0.5)):
        x = -0.4 + 0.16 * k
        strip(S, "iron", (x, -L / 2, zt + 0.012), (x, L / 2, zt + 0.012), 0.018, (170, 172, 170), (0, 0, 1))
    strip(S, "iron", (0, 0, 2.2), (0.9, 0.0, 0.0), 0.012, (80, 80, 80), (0, 1, 0))
    strip(S, "iron", (0, 0, 2.2), (-0.8, 0.5, 0.0), 0.012, (80, 80, 80), (0, 1, 0))
    return S


def p_dish():
    S = Soup()
    obox(S, "paint", 0, 0, 0.0, 1, 0, 0.3, 0.3, 0.06, (120, 120, 116))
    cyl(S, "paint", 0, 0, 0.06, 0.03, 1.2, 6, (150, 152, 150), cap=False)
    n, r = 14, 0.42
    ax = (0.62, 0.0, 0.78)                                      # dish axis: up and slightly toward +x
    ex = (0.0, 1.0, 0.0); ey = (-ax[2], 0.0, ax[0])
    c0 = (0.0, 0.0, 1.32)
    rim = [(c0[0] + r * (math.cos(2 * math.pi * k / n) * ex[0] + math.sin(2 * math.pi * k / n) * ey[0]),
            c0[1] + r * (math.cos(2 * math.pi * k / n) * ex[1] + math.sin(2 * math.pi * k / n) * ey[1]),
            c0[2] + r * (math.cos(2 * math.pi * k / n) * ex[2] + math.sin(2 * math.pi * k / n) * ey[2])) for k in range(n)]
    ctr = (c0[0] - ax[0] * 0.1, c0[1], c0[2] - ax[2] * 0.1)
    for k in range(n):
        S.tri_hint("paint", [ctr, rim[k], rim[(k + 1) % n]], [(0, 0)] * 3, (228, 228, 222, 255), ax)
        S.tri_hint("paint", [ctr, rim[(k + 1) % n], rim[k]], [(0, 0)] * 3, (196, 196, 190, 255), (-ax[0], -ax[1], -ax[2]))
    strip(S, "iron", ctr, (c0[0] + ax[0] * 0.38, c0[1], c0[2] + ax[2] * 0.38), 0.02, (60, 60, 60), (0, 1, 0))
    obox(S, "paint", c0[0] + ax[0] * 0.38, 0, c0[2] + ax[2] * 0.38 - 0.03, 1, 0, 0.06, 0.06, 0.06, (50, 50, 52))
    return S


def p_tarp(green=False):
    S = Soup(); c = (62, 128, 86) if green else (46, 100, 178)
    L, Wd, h = 2.2, 1.5, 0.55
    a, b, cc, d = (-L / 2, -Wd / 2, 0.0), (L / 2, -Wd / 2, 0.0), (L / 2, Wd / 2, 0.0), (-L / 2, Wd / 2, 0.0)
    r0, r1 = (-L / 2 + 0.1, 0.0, h), (L / 2 - 0.1, 0.0, h)
    S.quad("cloth", a, b, r1, r0, (0, -1, 0.6), None, col4(c))
    S.quad("cloth", cc, d, r0, r1, (0, 1, 0.6), None, col4(shade(c, 0.92)))
    S.tri("cloth", [a, r0, d], [(0, 0)] * 3, col4(shade(c, 0.8)))
    S.tri("cloth", [b, cc, r1], [(0, 0)] * 3, col4(shade(c, 0.8)))
    for x, y in ((-L / 2, -Wd / 2), (L / 2, -Wd / 2), (L / 2, Wd / 2), (-L / 2, Wd / 2)):
        obox(S, "paint", x * 1.02, y * 1.04, 0.0, 1, 0, 0.22, 0.12, 0.1, (150, 90, 70))
    strip(S, "iron", r0, r1, 0.03, (200, 190, 120), (0, 1, 0))
    return S


def p_plant():
    S = Soup()
    spots = [(-0.35, -0.2, 0.17, 0.32), (0.05, -0.3, 0.2, 0.38), (0.4, 0.05, 0.15, 0.28), (-0.15, 0.25, 0.18, 0.34)]
    for i, (x, y, r, h) in enumerate(spots):
        cyl(S, "paint", x, y, 0.0, r, h, 8, (176, 96, 64), r_top=r * 1.12, cap=False)
        dome(S, "paint", x, y, h * 0.9, r * 1.7, r * 1.9, 8, (52 + 14 * i, 118 - 6 * i, 56), 2)
    cyl(S, "paint", 0.45, 0.4, 0.0, 0.14, 0.26, 8, (176, 96, 64), cap=False)
    for k in range(6):
        a = 2 * math.pi * k / 6
        strip(S, "iron", (0.45, 0.4, 0.28), (0.45 + 0.35 * math.cos(a), 0.4 + 0.35 * math.sin(a), 0.78), 0.1, (60, 130, 62), (0, 0, 1))
    return S


def p_laundry():
    S = Soup()
    for x in (-1.5, 1.5):
        obox(S, "paint", x, 0, 0.0, 1, 0, 0.05, 0.05, 1.95, (130, 130, 126))
    strip(S, "iron", (-1.5, 0, 1.9), (1.5, 0, 1.9), 0.012, (50, 50, 50), (0, 1, 0))
    strip(S, "iron", (-1.5, 0, 1.9), (1.5, 0, 1.9), 0.012, (50, 50, 50), (0, 0, 1))
    cols = [(220, 70, 70), (70, 110, 200), (240, 235, 220), (230, 190, 60), (90, 160, 100), (200, 120, 180), (60, 70, 90), (245, 245, 240)]
    for k in range(8):
        x = -1.25 + k * 0.36; w = 0.3 + 0.1 * ((k * 5) % 3) * 0.5; hh = 0.45 + 0.12 * ((k * 7) % 4)
        S.quad("cloth", (x - w / 2, 0.0, 1.9), (x + w / 2, 0.0, 1.9), (x + w / 2 * 0.9, 0.02, 1.9 - hh), (x - w / 2 * 0.9, 0.02, 1.9 - hh), (0, 1, 0), None, col4(cols[k]))
    return S


def p_ac():
    S = Soup()
    for x in (-0.28, 0.28):
        obox(S, "paint", x, 0, 0.0, 1, 0, 0.06, 0.34, 0.18, (110, 112, 112))
    obox(S, "paint", 0, 0, 0.18, 1, 0, 0.84, 0.34, 0.6, (234, 234, 228), cside=(214, 214, 208))
    n = 12; cx, cz, r = -0.1, 0.5, 0.2
    for k in range(n):
        a, b = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        S.quad("paint", (cx, 0.176, cz), (cx + r * math.cos(a), 0.176, cz + r * math.sin(a)), (cx + r * math.cos(b), 0.176, cz + r * math.sin(b)), (cx, 0.176, cz), (0, 1, 0), None, (60, 62, 64, 255))
    obox(S, "paint", 0.3, 0.0, 0.2, 1, 0, 0.14, 0.36, 0.5, (200, 200, 196))
    return S


def p_box():
    S = Soup()
    obox(S, "paint", 0, 0, 0.0, 1, 0, 2.0, 1.5, 1.9, (178, 172, 156), cside=(160, 154, 140))
    r = (150, 74, 52, 255)
    S.quad("paint", (-1.15, -0.9, 1.85), (1.15, -0.9, 1.85), (1.15, 0.9, 2.15), (-1.15, 0.9, 2.15), (0, 0, 1), None, r)
    S.quad("paint", (-1.15, 0.9, 2.15), (-1.15, -0.9, 1.85), (-1.15, -0.9, 1.8), (-1.15, 0.9, 2.1), (-1, 0, 0), None, shade(r, 0.7) + (255,))
    S.quad("paint", (0.4, -0.752, 0.0), (1.0, -0.752, 0.0), (1.0, -0.752, 1.9), (0.4, -0.752, 1.9), (0, -1, 0), None, (84, 70, 56, 255))
    S.quad("paint", (-0.7, -0.752, 1.0), (-0.1, -0.752, 1.0), (-0.1, -0.752, 1.55), (-0.7, -0.752, 1.55), (0, -1, 0), None, (70, 86, 100, 255))
    return S


# LIB_LO = the old box-like library (<= 300 tris): exported as PropLod_<t> next to the real models for a later distance LOD in props.js
# (props.js only reads Prop_<t>, so these nodes are ignored today). PROPS_OLD=1 puts the old models back as Prop_<t>.
LIB_LO = {"tank": lambda: p_tank(False), "tank2": lambda: p_tank(True), "solar": p_solar, "antenna": p_antenna, "dish": p_dish, "tarp": lambda: p_tarp(False),
          "tarp2": lambda: p_tarp(True), "plant": p_plant, "laundry": p_laundry, "ac": p_ac, "box": p_box}
import os as _os
import propmodels as PM
LIB = dict(LIB_LO) if _os.environ.get("PROPS_OLD") == "1" else {
    "tank": PM.tank_steel, "tank2": PM.tank_blue, "solar": PM.solar, "antenna": PM.antenna, "dish": PM.dish, "tarp": lambda: PM.tarp(False),
    "tarp2": lambda: PM.tarp(True), "plant": PM.plants, "laundry": PM.laundry, "ac": PM.ac_roof, "box": PM.shed}


# ------------------------------------------------------------------ placement
def count_for(lot, rng):
    typ, a = lot["typ"], lot["area"]
    if a < 25:
        return 0
    if typ == BG.T_TUBE:
        return min(7, 3 + int(a / 45) + rng.randint(0, 2))
    if typ == BG.T_TT:
        return min(10, 3 + int(a / 60) + rng.randint(0, 3))
    if typ == BG.T_MOD:
        return min(6, 2 + int(a / 100) + rng.randint(0, 2))
    if typ == BG.T_FR:
        return rng.randint(1, 3)
    return rng.randint(1, 2)


def place(lot):
    """-> list of {t, x, y(blender), z(height), ry, s} for a lot with a flat roof; avoids existing roof parts (lot['occ']) and each other."""
    if lot.get("whole") or lot["rtype"] not in (BG.RT_FLAT, BG.RT_GARDEN):
        return []
    rng = random.Random(int(lot["seed"] * 1000) + 313)
    n = count_for(lot, rng)
    if n <= 0:
        return []
    wts = W[lot["typ"]]
    items = list(wts.items())
    if lot["rtype"] == BG.RT_GARDEN:
        items = [(k, v * (4 if k == "plant" else 0.3)) for k, v in items]
    cx, cy, ux, uy, L, Wd = lot.get("_sbobb") or lot["obb"]        # BH5: a tower with a set-back crown carries props on the crown roof only
    ring_ = lot.get("_sbring") or lot["ring"]
    vx, vy = -uy, ux
    occ = list(lot.get("occ", []))
    out = []
    base_ry = math.atan2(uy, ux)
    for _ in range(n):
        t = BG.wch(rng, items)
        r = RAD[t]
        for _try in range(14):
            a = rng.uniform(-L / 2, L / 2); b = rng.uniform(-Wd / 2, Wd / 2)
            p = (cx + ux * a + vx * b, cy + uy * a + vy * b)
            if not O.pip(p, ring_) or O.ring_dist(p, ring_) < min(r, 1.0) + 0.25:
                continue
            if any(math.hypot(p[0] - ox, p[1] - oy) < orr + r * 0.8 for ox, oy, orr in occ):
                continue
            occ.append((p[0], p[1], r))
            ry = base_ry + (rng.uniform(0, 2 * math.pi) if t in ("tank", "tank2", "antenna", "plant", "dish") else rng.choice((0.0, math.pi)) + rng.uniform(-0.12, 0.12))
            out.append({"t": t, "x": round(p[0], 2), "y": round(p[1], 2), "z": round(lot["H"], 2), "ry": round(ry, 3), "s": round(rng.uniform(0.9, 1.15), 2)})
            break
    return out
