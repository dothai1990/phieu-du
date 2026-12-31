"""Near-camera real geometry for far-city lots (web/assets/near_detail.glb, one mesh Near_<ix>_<iz>_NoCol per 100 m cell).

Per lot, mirrors the facade shader (web/src/buildingmat.js) so real parts sit where the painted ones are: same bay width (`layout`), same
floor heights (GH table), same lot-level switches (fvar = fract(seed*0.137): >0.7 balcony slab, 0.45..0.7 iron cages). Window-level random
choices are not mirrored (GPU hash precision): cages are placed on every window of a caged lot, as the shader paints them.
Adds: balconies (tube), cages (tube/old/tập thể), shop awnings, cantilevered upper floors (tube), French iron balconies, tập thể ledges,
rooftop stair boxes / room doors. Materials: paint, iron, glass, cloth (cloth/iron are double sided). Deterministic from the lot seed.
"""
import math, random
import numpy as np
import osmdata as O
import bldg as BG
import wlayout as WL
import winunit as WU
import signage as SG
import roofedge as RE
import frenchdepth as FD     # [frenchdepth] French window crowns (near layer)
import neardepth as DP       # [depth] shop bays, doors, window sunshades (NDEPTH=1)
from prim import Fr, wquad, squad, hquad, wbox, obox, strip, shade, col4, cyl
import os
import propgeo as PG
import propmodels as PM
import facadestyle as FS

ND_OLD_AC = os.environ.get("ND_OLD_PROPS") == "1"     # 1 = old box-like AC units / awnings / blade signs (A/B compare)


def mute(c, s=0.62, v=0.86):
    """Weathered, less saturated colour (sun-faded paint, dust): blend toward its luminance, then darken."""
    g = 0.30 * c[0] + 0.59 * c[1] + 0.11 * c[2]
    return tuple(max(0, min(255, int((g + (x - g) * s) * v))) for x in c[:3])

GH = {0: 3.9, 1: 3.2, 2: 4.5, 3: 4.4, 4: 3.4}       # ground-floor height per style, as in the shader
IRON = [mute(c, 0.55, 0.95) for c in ((48, 44, 42), (40, 40, 44), (110, 66, 44), (62, 92, 70), (150, 150, 146), (92, 52, 40))]   # rust / faded paint, not fresh
# 2026-12-28: Hanoi shop awnings are saturated stripes with white / cream (red-white, blue-white, yellow-white, green-white) or one solid colour; sun-fade only a little.
CREAM = (232, 228, 214)
AWN = [(mute(a, 0.66, 0.9), mute(b, 0.45, 0.93)) for a, b in (((200, 52, 48), CREAM), ((44, 96, 176), CREAM), ((236, 190, 50), CREAM), ((52, 140, 84), CREAM),
       ((226, 120, 40), CREAM), ((200, 52, 48), (200, 52, 48)), ((44, 96, 176), (44, 96, 176)), ((150, 40, 60), CREAM), ((30, 80, 130), (236, 190, 50)))]
METAL = [(150, 154, 156), (176, 84, 66), (70, 112, 150), (84, 130, 100), (196, 190, 176), (206, 90, 50)]      # tole sheet: galvanised, rust-red, blue, green, cream, orange
DOOR = [mute(c, 0.6, 0.9) for c in ((84, 60, 44), (60, 90, 120), (112, 112, 108), (58, 100, 78))]
CLOTH = [mute(c, 0.5, 0.95) for c in ((220, 70, 70), (70, 110, 200), (240, 235, 220), (230, 190, 60), (90, 160, 100), (60, 70, 90),
                                       (190, 160, 140), (160, 170, 180), (200, 190, 170), (120, 110, 100))]
MAX_FLOORS = 8


fvar_of = BG.fvar_of


def layout(st, L, fh):
    """-> (bays, bay width, window w, window h, sill): base values of the shader rhythm (per-floor +-1 bay and size jitter live in wlayout)."""
    bw = WL.bay_width(st, L)
    nb = max(1, int(math.floor(L / bw + 0.5)))
    bw = L / nb
    if st == 0:
        ww, wh, sill = min(max(bw * 0.68, 1.1), 2.6), fh * 0.58, fh * 0.22
    elif st == 1:
        ww, wh, sill = 1.25, 1.5, 0.9
    elif st == 2:
        ww, wh, sill = min(bw * 0.42, 1.25), fh * 0.62, fh * 0.32
    elif st == 4:
        ww, wh, sill = 1.5, 1.35, 0.9
    else:
        ww, wh, sill = 1.2, 1.3, 0.9
    return nb, bw, ww, wh, sill


def floors_of(st, fh, H):
    gh = GH[st]; out = []; fi = 0
    while gh + fi * fh + 0.8 * fh <= H + 0.05 and fi < MAX_FLOORS:
        out.append(gh + fi * fh); fi += 1
    return out


def runs_of(edge):
    """Merged exposed runs [(u0, u1, v0)] of an edge (contiguous 7 m pieces with equal neighbour height are joined)."""
    L = edge["L"]; out = []
    for f0, f1, v0 in edge["segs"]:
        if out and abs(out[-1][2] - v0) < 0.01 and abs(out[-1][1] - f0 * L) < 0.05:
            out[-1] = (out[-1][0], f1 * L, v0)
        else:
            out.append((f0 * L, f1 * L, v0))
    return out


def run_ok(runs, u0, u1, vb):
    for a, b, v0 in runs:
        if a - 0.05 <= u0 and u1 <= b + 0.05 and v0 <= vb + 0.05:
            return True
    return False


# ------------------------------------------------------------------ parts
def metal_awning(N, f, u0, u1, vtop, rng, col, maxdep=None):
    """Corrugated sheet awning: one sloped sheet (+ front lip) on two rafters, flat colour from the data / tole palette."""
    dep = rng.uniform(0.8, 1.2); drop = rng.uniform(0.28, 0.42)
    if maxdep:
        dep = min(dep, maxdep)
    c = col if col else METAL[rng.randrange(len(METAL))]
    a, b = f.P(u0, 0, vtop), f.P(u1, 0, vtop)
    N.quad("paint", a, b, f.P(u1, dep, vtop - drop), f.P(u0, dep, vtop - drop), (f.n[0] * drop, f.n[1] * drop, dep), None, [col4(shade(c, 1.08)), col4(shade(c, 1.08)), col4(shade(c, 0.74)), col4(shade(c, 0.82))])   # dirt / rust runs down
    N.quad("paint", f.P(u0, dep, vtop - drop), f.P(u1, dep, vtop - drop), f.P(u1, dep, vtop - drop - 0.07), f.P(u0, dep, vtop - drop - 0.07), f.dir(0, 1), None, col4(shade(c, 0.72)))
    for u, sg in ((u0, -1), (u1, 1)):
        N.tri_hint("paint", [f.P(u, 0, vtop), f.P(u, dep, vtop - drop), f.P(u, 0, vtop - drop - 0.05)], [(0, 0)] * 3, [col4(shade(c, 0.6))] * 3, f.dir(sg, 0))
    for u in (u0 + 0.05, u1 - 0.05):
        strip(N, "iron", f.P(u, 0.0, vtop - 0.5), f.P(u, dep * 0.7, vtop - drop * 0.7 - 0.03), 0.025, (64, 62, 60), f.dir(1, 0))


def awning(N, f, u0, u1, vtop, rng, kind="fabric", col=None, maxdep=None):
    """Shop awning: striped fabric that sags between wall and front bar (3 segments), scalloped valance, metal frame (wall rail, front bar,
    rafters, struts). Same rng draws as the old flat version (dep, drop, colour, stripe shades). ND_OLD_PROPS=1 = old flat sheet."""
    dep = rng.uniform(0.9, 1.4); drop = rng.uniform(0.3, 0.45); val = 0.2
    c1, c2 = AWN[rng.randrange(len(AWN))]
    if kind == "metal":                                       # [shopfront] data awning = metal sheet
        return metal_awning(N, f, u0, u1, vtop, rng, col, maxdep)
    if col:                                                   # data colour: stripes of it and cream
        c1, c2 = col, CREAM
    if maxdep:
        dep = min(dep, maxdep)                                # never over the carriageway: <= pavement width
    n = max(2, int(round((u1 - u0) / 0.7)))      # D28 size trade: wider stripes
    sw = (u1 - u0) / n
    if ND_OLD_AC:
        for k in range(n):
            c = shade(c1 if k % 2 == 0 else c2, rng.uniform(0.86, 1.02))
            ua, ub = u0 + k * sw, u0 + (k + 1) * sw
            N.quad("cloth", f.P(ua, 0, vtop), f.P(ub, 0, vtop), f.P(ub, dep, vtop - drop), f.P(ua, dep, vtop - drop), (f.n[0] * drop, f.n[1] * drop, dep), None, col4(c))
            wquad(N, f, "cloth", ua, vtop - drop - val, ub, vtop - drop, dep, shade(c, 0.78))
        for u in (u0, u1):
            N.tri("cloth", [f.P(u, 0, vtop), f.P(u, dep, vtop - drop), f.P(u, 0, vtop - drop)], [(0, 0)] * 3, col4(shade(c1, 0.8)))
        for u in (u0 + 0.05, u1 - 0.05):      # two thin arms
            strip(N, "iron", f.P(u, 0, vtop - 0.1), f.P(u, dep, vtop - drop - val), 0.03, (60, 58, 56), f.dir(1, 0))
        return
    sag = min(0.09, dep * 0.07)
    prof = [(dep * s, vtop - drop * s - sag * math.sin(math.pi * s)) for s in (0.0, 1 / 3, 2 / 3, 1.0)]
    vb = vtop - drop
    for k in range(n):
        c = shade(c1 if k % 2 == 0 else c2, rng.uniform(0.86, 1.02))
        ua, ub = u0 + k * sw, u0 + (k + 1) * sw
        for i in range(3):
            (wa, va), (wb, vb_) = prof[i], prof[i + 1]
            N.quad("cloth", f.P(ua, wa, va), f.P(ub, wa, va), f.P(ub, wb, vb_), f.P(ua, wb, vb_), (f.n[0] * (va - vb_), f.n[1] * (va - vb_), wb - wa), None, col4(shade(c, 1.08 - 0.09 * i)))   # sun-bleached at the wall, grime toward the front bar
        um = (ua + ub) / 2                                        # scalloped valance: two panels whose hem dips at the stripe middle
        cv = col4(shade(c, 0.78))
        N.quad("cloth", f.P(ua, dep, vb), f.P(um, dep, vb), f.P(um, dep, vb - val - 0.04), f.P(ua, dep, vb - val + 0.02), f.dir(0, 1), None, cv)
        N.quad("cloth", f.P(um, dep, vb), f.P(ub, dep, vb), f.P(ub, dep, vb - val + 0.02), f.P(um, dep, vb - val - 0.04), f.dir(0, 1), None, cv)
    for u, s in ((u0, -1), (u1, 1)):                              # side cheeks follow the sag
        P = [f.P(u, w, v) for w, v in prof]
        for i in range(1, 3):
            N.tri_hint("cloth", [f.P(u, 0, vb), P[i], P[i + 1]], [(0, 0)] * 3, [col4(shade(c1, 0.8))] * 3, f.dir(s, 0))
        N.tri_hint("cloth", [f.P(u, 0, vb), P[0], P[1]], [(0, 0)] * 3, [col4(shade(c1, 0.8))] * 3, f.dir(s, 0))
    X = PG.Xf.wall(f, 0.0, 0.0, 0.0)
    fc = (64, 62, 60)
    PG.bbox(N, X, "paint", u0, u1, 0.0, 0.05, vtop - 0.02, vtop + 0.04, fc, skip=("-y",))                       # wall rail
    PG.rod(N, X, "iron", (u0, dep, vb - 0.015), (u1, dep, vb - 0.015), 0.016, 4, fc)                          # front bar
    for u in ((u0 + 0.04, u1 - 0.04) if u1 - u0 < 3.2 else (u0 + 0.04, (u0 + u1) / 2, u1 - 0.04)):
        PG.tube(N, X, "iron", [(u, 0.02, vtop - 0.025), (u, dep / 2, prof[1][1] - 0.04 - sag * 0.3), (u, dep, vb - 0.03)], 0.011, 4, fc)
        PG.rod(N, X, "iron", (u, 0.0, vtop - 0.55), (u, dep * 0.62, vtop - drop * 0.62 - sag - 0.03), 0.01, 4, fc)


def slab_balcony(N, f, ua, ub, base, d, wallcol, ironc):
    """Tube-house balcony: concrete slab + iron rail (front balusters, top/bottom rail, short side returns)."""
    N_col = shade(wallcol, 0.82)
    wbox(N, f, "paint", ua, ub, 0.0, d, base - 0.06, base + 0.1, N_col, cside=shade(wallcol, 0.7))
    hv = base + 0.1; top = hv + 0.88
    wquad(N, f, "iron", ua, top - 0.05, ub, top, d - 0.02, ironc); hquad(N, f, "iron", ua, ub, d - 0.07, d - 0.02, top, ironc, True)       # top rail: front + top
    n = max(2, int((ub - ua) / 0.5))           # D28 size trade: balusters 0.34 m apart, no lower rail quad
    for k in range(n + 1):
        u = ua + 0.03 + (ub - ua - 0.06) * k / n
        wquad(N, f, "iron", u - 0.014, hv + 0.1, u + 0.014, top - 0.05, d - 0.045, ironc)
    for u, sg in ((ua + 0.02, -1), (ub - 0.02, 1)):
        squad(N, f, "iron", 0.0, d - 0.04, top - 0.05, top, u, ironc, sg)


def cage(N, f, uc, vc, w, h, dep, ironc, roof_col):
    """Chuồng cọp: iron box on a window, grid front, side bars, slab floor and a small sloped roof."""
    u0, u1, v0, v1 = uc - w / 2, uc + w / 2, vc - h / 2, vc + h / 2
    t = 0.032
    wquad(N, f, "iron", u0, v0, u1, v0 + t, dep, ironc); wquad(N, f, "iron", u0, v1 - t, u1, v1, dep, ironc)
    wquad(N, f, "iron", u0, v0, u0 + t, v1, dep, ironc); wquad(N, f, "iron", u1 - t, v0, u1, v1, dep, ironc)
    nv = max(2, int(w / 0.42))
    for k in range(1, nv):
        u = u0 + w * k / nv
        wquad(N, f, "iron", u - t / 2, v0, u + t / 2, v1, dep, ironc)
    for k in range(1, 2):
        v = v0 + h * k / 2
        wquad(N, f, "iron", u0, v - t / 2, u1, v + t / 2, dep, ironc)
    for u, sg in ((u0, -1), (u1, 1)):                           # side bars (slimmed: near_detail size budget)
        squad(N, f, "iron", dep - t, dep, v0, v1, u, ironc, sg)
    N.quad("iron", f.P(u0, 0, v1 + 0.02), f.P(u1, 0, v1 + 0.02), f.P(u1, dep, v1 - 0.06), f.P(u0, dep, v1 - 0.06), (0, 0, 1), None, col4(roof_col))


def cantilever(N, f, L, vbot, vtop, dep, wallcol, st, fh, floors, rng):
    """Upper floors pushed out over the street: box + real windows on its face."""
    wbox(N, f, "paint", 0.0, L, 0.0, dep, vbot, vtop, shade(wallcol, 0.97), bottom=True, top=True, cside=shade(wallcol, 0.84))
    nb, bw, ww, wh, sill = layout(st, L, fh)
    for base in floors:
        for bi in range(nb):
            uc = (bi + 0.5) * bw
            u0, u1, v0, v1 = uc - ww / 2, uc + ww / 2, base + sill, base + sill + wh
            wquad(N, f, "paint", u0 - 0.07, v0 - 0.07, u1 + 0.07, v1 + 0.07, dep + 0.012, (236, 236, 230))
            lit = rng.random() < 0.14
            gc = (240, 205, 140) if lit else (shade((54, 70, 84), 0.85 + 0.6 * rng.random()))
            wquad(N, f, "glass", u0, v0, u1, v1, dep + 0.026, gc)
            hquad(N, f, "paint", u0 - 0.1, u1 + 0.1, dep, dep + 0.1, v0 - 0.07, (220, 220, 214))


def fr_balcony(N, f, uc, base, wwid, d, ironc):
    """French wrought-iron balconette in front of a tall window."""
    u0, u1 = uc - wwid / 2, uc + wwid / 2
    hv = base
    wbox(N, f, "iron", u0, u1, 0.0, d, hv - 0.07, hv, shade(ironc, 1.1), cside=ironc)
    top = hv + 0.92
    wquad(N, f, "iron", u0, top - 0.04, u1, top, d, ironc); hquad(N, f, "iron", u0, u1, d - 0.05, d, top, ironc, True)
    n = max(3, int((u1 - u0) / 0.3))
    for k in range(n + 1):
        u = u0 + 0.02 + (u1 - u0 - 0.04) * k / n
        wquad(N, f, "iron", u - 0.011, hv, u + 0.011, top - 0.04, d - 0.025, ironc)
    for u, sg in ((u0 + 0.01, -1), (u1 - 0.01, 1)):
        squad(N, f, "iron", 0.0, d - 0.02, top - 0.04, top, u, ironc, sg)
    strip(N, "iron", f.P((u0 + u1) / 2, 0.0, hv - 0.45), f.P((u0 + u1) / 2, d * 0.9, hv - 0.07), 0.03, ironc, f.dir(1, 0))


def tt_ledge(N, f, ua, ub, base, wallcol, ironc):
    wbox(N, f, "paint", ua, ub, 0.0, 0.85, base - 0.1, base + 0.05, shade(wallcol, 0.72), cside=shade(wallcol, 0.6))
    wbox(N, f, "paint", ua, ub, 0.77, 0.85, base + 0.05, base + 0.92, shade(wallcol, 0.88), bottom=False, back=True, cside=shade(wallcol, 0.8))


def bal_bars(N, f, ua, ub, z0, z1, w, ironc):
    """Balusters only: the city mesh has the slab + rail frame (pipeline/massing2.py city_balconies, lot['_cbal'])."""
    n = max(2, int((ub - ua) / 0.5))
    for k in range(n + 1):
        u = ua + 0.03 + (ub - ua - 0.06) * k / n
        wquad(N, f, "iron", u - 0.014, z0, u + 0.014, z1, w, ironc)


def ac_unit(N, f, uc, v0):
    """Split-system outdoor unit on L-brackets (propmodels.ac_wall): bevelled casing, fan grille rings, pipe pair into the wall, drain hose.
    Above FULL_MAX_Z: lean version (casing + fan disc + arms), as the window units do. ND_OLD_PROPS=1 = old box."""
    if ND_OLD_AC:
        wbox(N, f, "paint", uc - 0.4, uc + 0.4, 0.0, 0.32, v0, v0 + 0.55, (206, 205, 198), bottom=True, cside=(186, 185, 178))
        wquad(N, f, "iron", uc - 0.32, v0 + 0.08, uc - 0.02, v0 + 0.48, 0.325, (52, 54, 56))
        return
    PM.ac_wall(N, f, uc, v0, lod=1 if v0 < FULL_MAX_Z else 0)


def garment(N, f, c0, kind, col, rng):
    """One hanging garment: a few cloth columns whose top follows the line and whose hem is uneven; folds push neighbours in/out a little."""
    wd = {"shirt": 0.42, "towel": 0.5, "sheet": 0.85, "trouser": 0.34}[kind]
    hh = {"shirt": rng.uniform(0.55, 0.7), "towel": rng.uniform(0.5, 0.8), "sheet": rng.uniform(0.9, 1.3), "trouser": rng.uniform(0.7, 0.95)}[kind]
    nc = 3
    tx, ty = f.t; nx, ny = f.n
    xs = [(-wd / 2 + wd * k / nc) for k in range(nc + 1)]
    fold = [0.0] + [rng.uniform(-0.035, 0.035) for _ in range(nc - 1)] + [0.0]
    sag = [hh * (1.0 + rng.uniform(-0.1, 0.12)) for _ in range(nc + 1)]
    if kind == "trouser":
        sag = [hh, hh * 0.85, hh * 0.92, hh][:nc + 1]
    for k in range(nc):
        def Pt(i, down):
            return (c0[0] + tx * xs[i] + nx * fold[i], c0[1] + ty * xs[i] + ny * fold[i], c0[2] - down)
        cl = shade(col, 0.88 + 0.2 * ((k + (1 if fold[k] > fold[k + 1] else 0)) % 2))
        N.quad("cloth", Pt(k, 0.0), Pt(k + 1, 0.0), Pt(k + 1, sag[k + 1]), Pt(k, sag[k]), (f.n[0], f.n[1], 0), None, col4(cl))


def laundry_pole(N, f, uc, v, rng):
    """Bamboo pole out of a window, slightly bowed, with a few muted garments hanging from it."""
    p0, p1 = f.P(uc, 0.05, v), f.P(uc + 0.25, 1.7, v + 0.3)
    pm = ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2, (p0[2] + p1[2]) / 2 - 0.05)
    strip(N, "iron", p0, pm, 0.045, (130, 110, 78), (0, 0, 1)); strip(N, "iron", pm, p1, 0.045, (130, 110, 78), (0, 0, 1))
    for k in range(rng.randint(2, 3)):
        s = 0.28 + 0.2 * k
        a, b = (p0, pm) if s < 0.5 else (pm, p1)
        t = s * 2 if s < 0.5 else (s - 0.5) * 2
        c = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t - 0.03)
        garment(N, f, c, rng.choice(("shirt", "shirt", "towel", "sheet", "trouser")), CLOTH[rng.randrange(len(CLOTH))], rng)


def blade_sign(N, f, u, v0, rng):
    """Shop sign hanging perpendicular to the wall: plain weathered board, no text (D25). Real slab with bevelled edges on an iron arm
    (arm + strut + two hangers). ND_OLD_PROPS=1 = old flat board."""
    c = mute([(150, 146, 136), (128, 134, 132), (168, 160, 142), (176, 170, 158), (118, 112, 104)][rng.randrange(5)], 0.5, 0.9)
    if ND_OLD_AC:
        squad(N, f, "paint", 0.04, 0.9, v0, v0 + 0.5, u - 0.03, c, -1.0)
        squad(N, f, "paint", 0.04, 0.9, v0, v0 + 0.5, u + 0.03, shade(c, 0.9), 1.0)
        hquad(N, f, "paint", u - 0.03, u + 0.03, 0.04, 0.9, v0 + 0.5, (60, 60, 60), True)
        strip(N, "iron", f.P(u, 0.0, v0 + 0.7), f.P(u, 0.9, v0 + 0.5), 0.03, (50, 50, 50), f.dir(1, 0))
        return
    X = PG.Xf.wall(f, 0.0, 0.0, 0.0)
    PG.bbox(N, X, "paint", u - 0.03, u + 0.03, 0.12, 0.9, v0, v0 + 0.5, shade(c, 0.8), bev=0.012, cside=c)
    PG.bbox(N, X, "paint", u - 0.012, u + 0.012, 0.0, 0.98, v0 + 0.58, v0 + 0.61, (52, 52, 52))
    PM.beam(N, X, "paint", (u, 0.005, v0 + 0.25), (u, 0.42, v0 + 0.585), 0.02, 0.005, (52, 52, 52))
    for w in (0.2, 0.84):
        PG.rod(N, X, "iron", (u, w, v0 + 0.5), (u, w, v0 + 0.58), 0.005, 3, (52, 52, 52))


def corner_extras(N, lot, rng):
    """Outer building corners: drainpipe on one corner (35% of lots), French quoin strips on every corner."""
    ring, typ, H = lot["ring"], lot["typ"], lot["H"]
    n = len(ring); cut = lot["cut"]
    ed = {e["i"]: e for e in lot["edges"]}
    piped = rng.random() > 0.35
    for j in range(n):
        e0, e1 = ed.get((j - 1) % n), ed.get(j)
        if not e0 or not e1 or not e0["segs"] or not e1["segs"] or cut[(j - 1) % n] or cut[j]:
            continue
        cr = e0["t"][0] * e1["t"][1] - e0["t"][1] * e1["t"][0]
        if not 0.5 < cr < 0.99:
            continue
        if typ == BG.T_FR:
            for e, u0, u1 in ((e0, e0["L"] - 0.42, e0["L"]), (e1, 0.0, 0.42)):
                if e["L"] > 1.2:
                    f = Fr(e["a"], e["b"])
                    wquad(N, f, "paint", u0, 0.0, u1, H - 0.5, 0.035, shade(lot["col"], 1.1))      # D28 size trade: 3.5 cm quoin relief = front quad only
        elif not piped and typ in (BG.T_TUBE, BG.T_OLD, BG.T_TT):
            piped = True
            bx, by = e0["nrm"][0] + e1["nrm"][0], e0["nrm"][1] + e1["nrm"][1]; bl = math.hypot(bx, by) or 1.0
            cx, cy = ring[j][0] + bx / bl * 0.075, ring[j][1] + by / bl * 0.075
            cyl(N, "paint", cx, cy, 0.0, 0.04, H - 0.3, 4, (96, 98, 96), cap=False)
            cyl(N, "paint", cx, cy, H - 0.3, 0.07, 0.12, 6, (110, 112, 110), cap=True)


def pier_strips(N, f, L, nb, bw, ww, gh, H, wallcol, rng, runs):
    """Hairline relief: low (1.5 cm) plaster strips on the piers between windows and at the lot edges, slightly different shade."""
    xs = [0.0] + [k * bw - min(0.25, (bw - ww) * 0.35) for k in range(1, nb)] + [L - 0.25]
    for k, u0 in enumerate(xs):
        if rng.random() < 0.55:
            continue
        w = 0.25 if k in (0, len(xs) - 1) else min(0.5, (bw - ww) * 0.7)
        v0 = gh + rng.uniform(0.1, 1.5); v1 = min(H - 0.3, v0 + rng.uniform(2.0, 7.0))
        if v1 - v0 > 1.0 and run_ok(runs, u0, u0 + w, v0):
            wquad(N, f, "paint", u0, v0, u0 + w, v1, 0.015, shade(wallcol, rng.uniform(0.92, 1.08)))      # D28 size trade: 1.5 cm relief = front quad only


# ------------------------------------------------------------------ roof extras
def room_details(N, lot, rng):
    r = lot["room"]; cs = r["cs"]; H = lot["H"]; h = r["h"]
    cx = sum(c[0] for c in cs) / 4; cy = sum(c[1] for c in cs) / 4
    lc = lot["c"]
    best, bd = 0, -9
    for i in range(4):
        f = Fr(cs[i], cs[(i + 1) % 4])
        mid = (cs[i][0] + cs[(i + 1) % 4][0]) / 2; midy = (cs[i][1] + cs[(i + 1) % 4][1]) / 2
        d = (f.n[0] * (lc[0] - cx) + f.n[1] * (lc[1] - cy)) + (f.n[0] * (cx - mid) + f.n[1] * (cy - midy)) * 0
        # face whose outward normal points toward the lot centre is the open side of the roof
        dd = f.n[0] * (lc[0] - mid) + f.n[1] * (lc[1] - midy)
        if dd > bd:
            best, bd = i, dd
    f = Fr(cs[best], cs[(best + 1) % 4])
    door_stub(N, f, f.L / 2, H, rng)
    f2 = Fr(cs[(best + 1) % 4], cs[(best + 2) % 4])
    if f2.L > 1.5:
        wquad(N, f2, "paint", f2.L / 2 - 0.45, H + 1.1, f2.L / 2 + 0.45, H + 1.9, 0.011, (230, 230, 224))
        wquad(N, f2, "glass", f2.L / 2 - 0.38, H + 1.17, f2.L / 2 + 0.38, H + 1.83, 0.022, (60, 76, 90))


def door_stub(N, f, uc, H, rng):
    dc = DOOR[rng.randrange(len(DOOR))]
    wquad(N, f, "paint", uc - 0.5, H, uc + 0.5, H + 2.08, 0.011, (226, 224, 216))
    wquad(N, f, "paint", uc - 0.42, H, uc + 0.42, H + 2.0, 0.022, dc)
    wbox(N, f, "paint", uc - 0.7, uc + 0.7, 0.0, 0.55, H + 2.1, H + 2.18, (190, 190, 186), bottom=True)


def stair_box(N, lot, rng):
    cx, cy, ux, uy, L, W = lot["obb"]
    if W < 3.0 or L < 5.0 or lot["area"] < 45:
        return
    rw, rl = rng.uniform(1.8, 2.4), rng.uniform(2.2, 3.0)
    vx, vy = -uy, ux
    for _ in range(8):
        t = rng.uniform(-L / 2 + rl / 2 + 0.6, L / 2 - rl / 2 - 0.6) if L > rl + 1.4 else 0.0
        s = rng.uniform(-W / 2 + rw / 2 + 0.6, W / 2 - rw / 2 - 0.6) if W > rw + 1.4 else 0.0
        px, py = cx + ux * t + vx * s, cy + uy * t + vy * s
        cs = [(px + ux * a + vx * b, py + uy * a + vy * b) for a, b in ((-rl / 2, -rw / 2), (rl / 2, -rw / 2), (rl / 2, rw / 2), (-rl / 2, rw / 2))]
        if not all(O.pip(c, lot["ring"]) and O.ring_dist(c, lot["ring"]) > 0.5 for c in cs):
            continue
        if any(math.hypot(px - ox, py - oy) < orr + math.hypot(rl, rw) / 2 for ox, oy, orr in lot.get("occ", [])):
            continue
        H = lot["H"]; h = rng.uniform(2.3, 2.6); col = shade(lot["col"], rng.uniform(0.85, 1.0))
        obox(N, "paint", px, py, H, ux, uy, rl, rw, h, col, cside=shade(col, 0.88))
        obox(N, "paint", px, py, H + h, ux, uy, rl + 0.24, rw + 0.24, 0.1, (176, 174, 168))
        lot.setdefault("occ", []).append((px, py, math.hypot(rl, rw) / 2 + 0.3))
        lot["room"] = {"cs": cs, "h": h, "u": (ux, uy)}
        room_details(N, lot, rng)
        return


# ------------------------------------------------------------------ window units
CASING = [(232, 232, 226), (104, 76, 54), (160, 164, 166)]        # as the shader's frame colours: white / brown / grey (by fvar)
SHUT = [(70, 110, 78), (120, 86, 60), (150, 155, 150), (90, 120, 150)]
FRONT_LEAN_FI = 2        # front windows from this floor up (above FULL_MAX_Z) use the lean lod 2
FULL_MAX_Z = 6.8         # window tops above this height (m) get mid-detail units (single-slab shutters, no bars): size budget of near_detail.glb


def mod_offset(lot, e, wn):
    """Depth (m, +out) of the wall plane at this window: cantilevered upper floors / enclosed balcony box push it out, a set-back floor pulls it in."""
    rec = lot.get("_rec")
    if rec and rec["i"] == e["i"] and wn["v0"] < rec["hr"] - 0.05 and rec["u0"] <= wn["u"] <= rec["u1"]:
        return -rec["r"]
    mod = lot.get("_mod")
    if not mod or mod["i"] != e["i"]:
        return 0.0
    v0, v1, u0, u1 = wn["v0"], wn["v0"] + wn["h"], wn["u"] - wn["w"] / 2, wn["u"] + wn["w"] / 2
    if mod["k"] == "cant":
        return mod["dep"] if v0 >= BG.GHT[lot["typ"]] - 0.05 else 0.0
    if mod["k"] == "step":
        return -mod["sb"] if v0 >= mod["vs"] - 0.05 else 0.0
    if mod["k"] == "encl":
        return mod["dep"] if (u0 >= mod["u0"] - 0.02 and u1 <= mod["u1"] + 0.02 and v0 >= mod["vb"] and v1 <= mod["vt"]) else 0.0
    return 0.0


PAL_FR = (("green", 55), ("teal", 20), ("dark", 10), ("brown", 10), ("red", 5))
PAL_RGB = {"green": (62, 100, 70), "teal": (50, 110, 110), "brown": (112, 80, 54), "red": (150, 50, 46), "dark": (40, 44, 48)}   # nominal colour of each winunit shutter palette
PAL_TU = (("green", 25), ("teal", 15), ("brown", 30), ("red", 10), ("dark", 20))


def wpick(table, r):
    t = sum(w for _, w in table); x = r * t
    for k, w in table:
        x -= w
        if x < 0:
            return k
    return table[0][0]


SKIP = {}                # reason -> count (debug / stats, see D:/.. cov_stats)


def _skip(why):
    SKIP[why] = SKIP.get(why, 0) + 1


SIDE_MAX_FI = 3          # side/back walls: units only up to this floor index (fi <= 3; ground = -1); above it the wall stays painted
OPEN_D = (1.2, 3.0)      # a side wall gets units only where nothing taller than the window stands within these distances (alley / yard / open lot >= ~3 m)


def open_out(lot, grid, e, u, vb):
    """True if the space out from wall point u (along edge e) is open to ~3 m at height vb: no lot there, or one lower than vb (a roof below the window)."""
    for d in OPEN_D:
        p = (e["a"][0] + e["t"][0] * u + e["nrm"][0] * d, e["a"][1] + e["t"][1] * u + e["nrm"][1] * d)
        nb = grid.at(p, lot)
        if nb is not None and nb["H"] > vb - 0.3:
            return False
    return True


def window_units(N, lot, e, wins, runs, rng, fvar, frames, caged=False, side=False, grid=None):
    """TRUE 3D window units (winunit.unit) for the painted openings `wins` (wlayout.windows) of front edge e: real sizes, recessed surround, louvred
    shutter leaves in 3 states, iron grilles, glass set back. Placement (u, floor) = the painted window; size = real window size, not the painted one."""
    typ, H, seed, L = lot["typ"], lot["H"], lot["seed"], min(e["L"], 63.0)
    fh = max(lot["floorH"], 2.5)
    wc = lot["col"]
    wallcol = tuple(int(0.85 * c + 0.15 * 235) for c in wc)
    fr = typ == BG.T_FR
    sty = "french" if fr else "modern" if typ == BG.T_MOD else "tube"      # D25 round 3: modern side walls use the window_modern atlas cells
    lotr = random.Random(int(seed * 1000) + 77)
    lot_pal = wpick(PAL_FR if fr else PAL_TU, lotr.random())
    sp = lot.get("_fs") or FS.shop_spec(lot, None, 1.0)
    forced = bool(sp["shutter_colour"])
    if forced:                                           # [shopfront] data shutter colour -> nearest swatch palette of winunit
        lot_pal = min(PAL_RGB, key=lambda k: sum((a - b) ** 2 for a, b in zip(PAL_RGB[k], sp["shutter_colour"])))
    n = 0
    for wn in wins:
        if wn["hole"] or wn["side"] != side or wn["t"] != "win":
            _skip("hole" if wn["hole"] else "side" if wn["side"] else "notwin")
            continue                                     # doors and shops stay painted
        u, v0 = wn["u"], wn["v0"]
        fi = wn["fi"]
        base = 0.0 if fi < 0 else GH[typ] + fi * fh
        bay = L / max(wn.get("nb", 1), 1)
        if side:                                         # sparse side / back wall: small plain windows, simplified (lod 1) units
            if fi > SIDE_MAX_FI:
                _skip("sidefloor"); continue
            if fr:
                w = rng.uniform(0.9, 1.1); h = rng.uniform(1.5, 1.9)
            else:
                w = rng.uniform(0.8, 1.0); h = rng.uniform(1.1, 1.4)
            vc = v0 + wn["h"] / 2
            v0 = vc - h / 2
            if v0 < 0.9:
                v0 = 0.9
            if u - w / 2 < 0.25 or u + w / 2 > L - 0.25 or v0 + h > H - 0.2:
                _skip("sidemargin"); continue
            if not run_ok(runs, u - w / 2 - 0.2, u + w / 2 + 0.2, v0 - 0.1):
                _skip("run"); continue
            if not open_out(lot, grid, e, u, v0):
                _skip("closed"); continue
            f = frames.setdefault(0.0, Fr(e["a"], e["b"]))
            pal = lot_pal if rng.random() < 0.8 else wpick(PAL_FR if fr else PAL_TU, rng.random())
            shut_on = rng.random() < 0.45 or sty == "modern"
            nt = WU.unit(N, f, u, v0, w, h, sty, rng.uniform(0.12, 0.18), rng, wallcol, pal, "closed", 2, bay=bay, lit=wn["lit"], curtain=wn["curtain"], grill=None, shut_on=shut_on)
            wn["_built"] = True; n += 1
            SKIP["_side_units"] = SKIP.get("_side_units", 0) + 1; SKIP["_side_tris"] = SKIP.get("_side_tris", 0) + nt
            continue
        if fr:                                           # French windows: 1.1-1.3 x 2.2-2.6, nearly floor length
            w = rng.uniform(1.1, 1.3); h = rng.uniform(2.2, 2.6)
            if fi < 0:
                v0 = 0.45
            else:
                v0 = base + max(0.12, min(0.4, (fh - h) * 0.35))
            h = min(h, base + (fh if fi >= 0 else 3.4) - 0.25 - v0)
        else:                                            # tube / old / tap the: 1.0-1.4 x 1.4-2.0
            w = rng.uniform(1.0, 1.4); h = rng.uniform(1.4, 2.0)
            if typ == BG.T_TT:
                w = min(w, 1.3); h = rng.uniform(1.3, 1.6)
            elif typ == BG.T_OLD:
                h = min(h, 1.8)
            top_lim = base + (fh if fi >= 0 else 3.4) - 0.3
            if v0 + h > top_lim:
                v0 = max(base + 0.5, top_lim - h)
                h = min(h, top_lim - v0)
        w = min(w, max(0.9, bay - 0.65))
        if h < 1.1:
            _skip("h<1.1"); continue
        mg = 0.2
        if u - w / 2 < mg or u + w / 2 > L - mg or v0 + h > H - 0.12:
            _skip("margin" if v0 + h <= H - 0.12 else "top"); continue
        lod = 0 if v0 + h < FULL_MAX_Z else 1 if fi < FRONT_LEAN_FI else 2
        if not run_ok(runs, u - w / 2 - 0.2, u + w / 2 + 0.2, v0 - 0.1):
            _skip("run"); continue
        off = mod_offset(lot, e, wn)
        key = round(off, 3)
        if key not in frames:
            frames[key] = Fr((e["a"][0] + e["nrm"][0] * off, e["a"][1] + e["nrm"][1] * off), (e["b"][0] + e["nrm"][0] * off, e["b"][1] + e["nrm"][1] * off))
        f = frames[key]
        dep = rng.uniform(0.14, 0.22)
        pal = lot_pal if (rng.random() < 0.85 or forced) else wpick(PAL_FR if fr else PAL_TU, rng.random())
        rs = rng.random()
        if fr:
            shut_on = rng.random() < 0.9
            state = "closed" if (wn["shut"] or rs < 0.3) else "ajar" if rs < 0.6 else "open"
            grill = None
        else:
            shut_on = wn["shut"] or rng.random() < (0.25 if typ == BG.T_TT else 0.4)
            if shut_on:
                state = "closed" if (wn["shut"] or rs < 0.6) else "ajar" if rs < 0.8 else "open"
            else:
                state = "ajar" if rs < 0.15 else "closed"
            grill = None
            if sp["shutter"] == "none":
                shut_on = False
            elif sp["shutter"] in ("louvered", "panel"):
                shut_on = True
            if not caged and not shut_on and lod == 0 and rng.random() < 0.6:
                grill = (rng.randrange(3), rng.random() < 0.4)
        WU.unit(N, f, u, v0, w, h, sty, dep, rng, wallcol, pal, state, lod, bay=bay, lit=wn["lit"], curtain=wn["curtain"], grill=grill, shut_on=shut_on)
        wn["_built"] = True
        wn["_unit"] = (u, v0, w, h, dep, lod)            # real unit size for FD.near_crowns / neardepth hoods (no rng draw)
        n += 1
    return n


def side_units(N, lot, grid):
    """Simplified window units on the sparse side / back walls (kind != front, plus modern fronts never: those are curtain walls) that face open space."""
    typ, H, seed = lot["typ"], lot["H"], lot["seed"]
    if typ not in WL.GH:
        return
    fh = max(lot["floorH"], 2.5)
    rs = random.Random(int(seed * 1000) + 555)               # own stream: the front units do not move when side coverage changes
    for e in lot["edges"]:
        if e["kind"] == BG.K_FRONT or not e["segs"] or e["L"] < 1.5:
            continue
        e["_w"] = WL.windows(typ, seed, fh, min(e["L"], 63.0), H, 1)
        window_units(N, lot, e, e["_w"], runs_of(e), rs, 0.0, {}, side=True, grid=grid)


# ------------------------------------------------------------------ lot
def lot_detail(N, lot, grid, rg):
    typ, H, seed = lot["typ"], lot["H"], lot["seed"]
    if lot.get("whole") or "edges" not in lot:
        return
    if typ == BG.T_MOD:                                      # modern: curtain-wall fronts stay painted; only the sparse side/back walls get units
        side_units(N, lot, grid)
        return
    rng = random.Random(int(seed * 1000) + 991)
    rw = random.Random(int(seed * 1000) + 313)               # windows have their own stream: changing parts above does not move them
    fh = max(lot["floorH"], 2.5)
    fv = fvar_of(seed)
    fl = floors_of(typ, fh, H)
    gh = GH[typ]
    wallcol = lot["col"]
    ironc = IRON[rng.randrange(len(IRON))]
    roof_col = shade(ironc, 1.2)
    do_awn = (typ == BG.T_TUBE and rng.random() < 0.6) or (typ == BG.T_TT and rng.random() < 0.3)
    structural = lot.get("_mod") is not None
    ac_p = {BG.T_TUBE: 0.24, BG.T_TT: 0.3, BG.T_FR: 0.12, BG.T_OLD: 0.15}.get(typ, 0.0)
    pole_left = (1 + (rng.random() < 0.4)) if (typ in (BG.T_TUBE, BG.T_TT) and rng.random() < 0.45) else 0
    blade = typ in (BG.T_TUBE, BG.T_TT) and rng.random() < 0.35
    fr_mode = rng.choices([0, 1, 2, 3], [20, 40, 25, 15])[0]
    bal_d = rng.uniform(0.6, 1.0); cage_d = rng.uniform(0.38, 0.55); cant_d = rng.uniform(0.5, 1.0)
    do_awn_done = False
    pc = lot.get("poi", 0) if typ in (BG.T_TUBE, BG.T_TT) else 0     # POI class (poi_facade.py): eatery always gets an awning; office/hotel/civic none
    if pc == 3:
        do_awn = True
    elif pc in (4, 5, 6):
        do_awn = False
    _d0, _q0, nm0 = rg.nearest(lot["c"], 18.0)
    spec = FS.shop_spec(lot, nm0, 1.0 if lot["c"][1] > 250 else 0.55)      # [shopfront] cached in lot["_fs"]: awning / signage / shop / balcony / shutter
    if pc not in (3, 4, 5, 6) and typ in (BG.T_TUBE, BG.T_TT):
        do_awn = spec["awning"] != "none"
    bt = spec["balcony"]                                                   # None = legacy fvar rule (shader-matching), else concrete / iron / caged / none
    slab_on = (fv > 0.7) if bt is None else bt in ("concrete", "iron")
    cage_on = (0.45 < fv < 0.7) if bt is None else bt == "caged"
    # every exposed wall gets real window units (fronts and sparse side walls)
    for e in lot["edges"]:
        if e["segs"] and e["L"] >= 1.5 and typ in WL.GH and e["kind"] == BG.K_FRONT:
            e["_w"] = WL.windows(typ, seed, fh, min(e["L"], 63.0), H, 0 if e["kind"] == BG.K_FRONT else 1)
            frames = {}
            window_units(N, lot, e, e["_w"], runs_of(e), rw, fv, frames, typ in (BG.T_TUBE, BG.T_OLD, BG.T_TT) and (cage_on or (typ == BG.T_TT and bt is None)))
            if typ == BG.T_FR:
                FD.near_crowns(N, lot, e)                # [frenchdepth] keystones / hoods / pediments over main-floor units
    side_units(N, lot, grid)
    fronts = [e for e in lot["edges"] if e["kind"] == BG.K_FRONT and 2.2 <= e["L"] <= 63 and e["segs"]]
    fronts.sort(key=lambda e: -e["L"])
    for e in fronts:
        f = Fr(e["a"], e["b"]); L = e["L"]; runs = runs_of(e)
        rs = random.Random(int(seed * 1000) + 7001 + 17 * e["i"])      # D28 street-life stream: separate from rng / rw
        nb, bw, ww, wh, sill = layout(typ, min(L, 63.0), fh)
        wins = [wn for wn in e.get("_w", []) if wn["t"] == "win" and wn["fi"] >= 0 and not wn["hole"] and mod_offset(lot, e, wn) == 0.0]
        if typ in (BG.T_TUBE, BG.T_TT) and do_awn and L >= 2.6:
            for ua, ub, v0 in runs:
                u0, u1 = max(ua, 0.3), min(ub, L - 0.3)
                if v0 < 1.5 and u1 - u0 > 1.6:
                    wk, _n = SG.walk_of(e, rg)
                    awning(N, f, u0, u1, gh - 0.88, rng, spec["awning"] if spec["awning"] != "none" else "fabric", spec["awning_colour"], max(0.5, wk - 0.3) if wk > 0 else 1.1)
            do_awn = typ == BG.T_TT
            do_awn_done = True
        if typ == BG.T_TUBE:
            if slab_on:
                cb = lot.get("_cbal")
                for base in fl:
                    for ua, ub, v0 in runs:
                        u0, u1 = max(ua, 0.15), min(ub, L - 0.15)
                        if u1 - u0 > 1.0 and v0 <= base - 0.1:
                            if cb:
                                if cb["bars"]:
                                    bal_bars(N, f, u0, u1, base + cb["z0"], base + cb["top"] - 0.05, cb["d"] - 0.045, cb["iron"])
                            elif bt == "iron":
                                hquad(N, f, "iron", u0, u1, 0.0, bal_d, base, ironc)
                                bal_bars(N, f, u0, u1, base + 0.02, base + 1.0, bal_d - 0.03, ironc)
                            else:
                                slab_balcony(N, f, u0, u1, base, bal_d, wallcol, ironc)
                            if rs.random() < 0.14:
                                SG.balcony_plants(N, f, u0, u1, base, cb["d"] if cb else bal_d, rs)
        if typ in (BG.T_TUBE, BG.T_OLD, BG.T_TT) and (cage_on or (typ == BG.T_TT and bt is None)):
            for wn in wins:
                if typ == BG.T_OLD and wn["fi"] > 0:
                    continue
                if typ == BG.T_TT and (wn["bi"] * 3 + int(wn["fi"] * 7)) % 3 == 0:
                    continue
                cw, chh = wn["w"] + 0.36, wn["h"] + 0.3
                if run_ok(runs, wn["u"] - cw / 2, wn["u"] + cw / 2, wn["v0"] - 0.2):
                    cage(N, f, wn["u"], wn["v0"] + wn["h"] / 2, cw, chh, cage_d, ironc, roof_col)
        if typ == BG.T_TT:
            for base in fl:
                for ua, ub, v0 in runs:
                    if v0 <= base - 0.2 and ub - ua > 1.5:
                        tt_ledge(N, f, ua, ub, base, wallcol, ironc)
        if typ == BG.T_FR and fr_mode:
            maxfi = 0 if fr_mode in (1, 3) else 1
            for wn in wins:
                if wn["fi"] > maxfi:
                    continue
                if fr_mode == 3:
                    continue
                if run_ok(runs, wn["u"] - wn["w"] / 2 - 0.3, wn["u"] + wn["w"] / 2 + 0.3, wn["v0"] - 0.1):
                    frd = 0.55 + 0.25 * rng.random()
                    fr_balcony(N, f, wn["u"], wn["v0"] - 0.1, wn["w"] + 0.5, frd, ironc)
                    if rs.random() < 0.2:
                        SG.balcony_plants(N, f, wn["u"] - wn["w"] / 2, wn["u"] + wn["w"] / 2, wn["v0"] - 0.2, frd, rs)
            if fr_mode == 3:
                for base in fl[:1]:
                    for ua, ub, v0 in runs:
                        u0, u1 = max(ua, 0.4), min(ub, L - 0.4)
                        if u1 - u0 > 2.0 and v0 <= base - 0.1:
                            fr_balcony(N, f, (u0 + u1) / 2, base + sill - 0.1, u1 - u0, 0.7, ironc)
        if typ in (BG.T_TUBE, BG.T_OLD, BG.T_TT) and not structural and L >= 3.0:
            pier_strips(N, f, L, nb, bw, ww, gh, H, wallcol, rng, runs)
        if ac_p > 0 and not structural:
            for wn in wins:
                if rng.random() < ac_p:
                    u = wn["u"] + wn["w"] / 2 + 0.45
                    if 0.5 < u < L - 0.5 and run_ok(runs, u - 0.45, u + 0.45, wn["v0"]):
                        ac_unit(N, f, u, wn["v0"] - 0.1)
            while pole_left > 0 and wins:
                pole_left -= 1
                wn = wins[rng.randrange(len(wins))]
                if run_ok(runs, wn["u"] - 0.3, wn["u"] + 0.5, wn["v0"] + wn["h"]):
                    laundry_pole(N, f, wn["u"], wn["v0"] + wn["h"] * 0.8, rng)
        if blade and typ in (BG.T_TUBE, BG.T_TT) and not do_awn_done and L >= 3.0:
            u = rng.choice((0.35, L - 0.35))
            blade = False                                # D28: signage.py draws the stacked boards + blade signs; the old single blade is gone (draw kept for the rng)
        mo = lot.get("_mod")
        clamp = (BG.GHT[typ] - 0.1) if mo and mo["i"] == e["i"] and mo["k"] in ("cant", "encl") else None
        SG.edge_life(N, lot, e, f, runs, 1.0 if lot["c"][1] > 250 else 0.55, clamp, rg, rs, do_awn_done)
    if DP.ON:
        DP.lot_depth(N, lot, grid, slab_on, typ in (BG.T_TUBE, BG.T_OLD, BG.T_TT) and (cage_on or (typ == BG.T_TT and bt is None)))
    corner_extras(N, lot, rng)
    if lot["rtype"] in (BG.RT_FLAT, BG.RT_GARDEN) and typ != BG.T_OLD and not structural:
        if lot.get("room"):
            room_details(N, lot, rng)
        elif rng.random() < 0.3:
            stair_box(N, lot, rng)
    RE.lot_roof_edges(N, lot)                               # BH5: gutters / tin eaves / chips / streaks / rebar stubs (own rng stream)
