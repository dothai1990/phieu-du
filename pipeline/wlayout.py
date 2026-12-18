"""Port of the window rhythm drawn by web/src/buildingmat.js (facade0) so real near-camera windows sit where the painted ones are.

Same hash (`bh2`, float32 like a GPU), same bay counts, floor heights, window sizes, sills and per-window flags (hole / closed shutter / lit),
for the same inputs the shader receives (seed, style, floorH, wall length L, kind). Pure Python + numpy, no Blender.
Limits: GPU sin() is not bit-exact with numpy for large arguments, so a small share of per-window flags can differ on a given GPU;
the structure (floors, bays, sizes) comes from smooth formulas and matches. Seeds are snapped to 1/256 in bldg.py so Draco keeps them exact.
Self-check: python pipeline/wl_check.py  (hash port vs an independent JS port, plus stats on real lots).
"""
import math
import numpy as np

f32 = np.float32
GH = {0: 3.9, 1: 3.2, 2: 4.5, 3: 4.4, 4: 3.4}           # ground-floor height per style (shader table; style 5 = 3.0, never windowed)
K_FRONT, K_SIDE = 0, 1


def bh2(x, y):
    """GLSL fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453) in float32 (scalar or array)."""
    d = f32(f32(x) * f32(127.1)) + f32(f32(y) * f32(311.7))
    s = f32(np.sin(np.asarray(d, np.float64)))                 # correctly rounded sin of the float32 argument (what a good GPU gives)
    r = f32(s) * f32(43758.5453)
    return float(r - np.floor(r)) if np.ndim(r) == 0 else (r - np.floor(r))


def m(a, b):
    return f32(f32(a) * f32(b))


def ad(a, b):
    return f32(f32(a) + f32(b))


def hid(idx, idy, kx, ky, add):
    """bh2(id * vec2(kx, ky) + add) with float32 steps (add is a scalar added to both components)."""
    return bh2(ad(m(idx, kx), add), ad(m(idy, ky), add))


def fract(x):
    return float(x - math.floor(x))


def bay_width(st, L):
    if st == 0:
        return L if L < 4.2 else L * 0.5 if L < 6.4 else L / 2.7
    if st == 1:
        return 2.5
    if st == 2:
        return max(L / max(2.0, math.floor(L / 3.5 + 0.5)), 2.6)
    if st == 3:
        return 1.6
    return 2.4


def shop_rect(seed, gh, L):
    """Tube / tập thể ground-floor shop band as painted: (u0, u1, vtop, open) - an open shop has goods inside, otherwise a roll-down shutter."""
    sh_t = gh - 0.95 - 0.95 * (1.0 if bh2(seed, 2.7) >= 0.45 else 0.0) * bh2(seed, 3.3)
    margin = 0.18 + 0.5 * bh2(seed, 4.1) * (1.0 if bh2(seed, 4.7) >= 0.5 else 0.0)
    return margin, L - margin, sh_t, bh2(seed, 9.1) >= 0.5


def windows(st, seed, fh, L, H, kind, with_ground=True):
    """All painted openings of one wall edge (length L <= 63, height H) as a list of dicts:
    t = 'win' | 'door' | 'shop', fi (floor index, -1 ground), u (centre along wall), v0 (bottom), w, h, and flags
    hole (bricked / vent / AC hole: nothing to build), shut (closed shutter), lit, dark, curtain, open (French shutters open), bi, nb."""
    out = []
    seed = float(f32(seed)); fh = float(f32(fh))
    if st not in GH or L < 1.2:
        return out
    gh = GH[st]
    # ---------------- sparse side / back walls
    if kind >= 1 or st > 4:
        bw = 3.6 + 1.4 * fract(float(f32(seed) * f32(0.31)))
        nbi = int(L / bw) + 1
        rows = [(-1, 1, 1.9)]                                  # ground: (fi, ground flag, window centre height)
        fi = 0
        while gh + fi * fh < H - 1.0 and fi < 10:
            rows.append((fi, 0, gh + fi * fh + fh * 0.52)); fi += 1
        for fi, g, vc in rows:
            fi_sh = math.floor((1.9 - gh) / fh) if g else fi
            for bi in range(nbi):
                u = (bi + 0.5) * bw
                if u > L + 0.01:
                    continue
                r = bh2(ad(bi, m(seed, 3.0)), fi_sh * 2.0 + g)
                if r >= 0.4:
                    if vc + 0.55 < H - 0.3:
                        out.append(dict(t="win", fi=fi, u=u, v0=vc - 0.55, w=0.9, h=1.1, hole=False, shut=False, lit=False, dark=False, curtain=False,
                                        open=False, bi=bi, nb=nbi, side=True, r=r))
                elif g and r < 0.3:
                    out.append(dict(t="door", fi=-1, u=u, v0=0.05, w=0.9, h=2.1, hole=False, shut=False, lit=False, dark=False, curtain=False,
                                    open=False, bi=bi, nb=nbi, side=True, r=r))
        return out
    if st == 3:
        return out                                              # curtain wall: painted only
    # ---------------- ground floor
    bwid0 = bay_width(st, L)
    nb0 = max(1, int(math.floor(L / bwid0 + 0.5)))
    if with_ground:
        if st in (0, 4):
            u0, u1, vt, op = shop_rect(seed, gh, L)
            if u1 - u0 > 0.9:
                out.append(dict(t="shop", fi=-1, u=(u0 + u1) / 2, v0=0.0, w=u1 - u0, h=vt, hole=False, shut=not op, lit=False, dark=False,
                                curtain=False, open=op, bi=0, nb=1, side=False, r=0.0))
        elif st == 1:
            bwid = L / nb0
            for bi in range(nb0):
                u = (bi + 0.5) * bwid
                if bi == 0:
                    out.append(dict(t="door", fi=-1, u=u, v0=0.0, w=1.2, h=2.2, hole=False, shut=False, lit=False, dark=False, curtain=False,
                                    open=False, bi=bi, nb=nb0, side=False, r=0.0))
                else:
                    out.append(dict(t="win", fi=-1, u=u, v0=1.1, w=0.9, h=1.0, hole=False, shut=False, lit=False, dark=False, curtain=False,
                                    open=False, bi=bi, nb=nb0, side=False, r=0.0))
        elif st == 2:
            bwid = L / nb0
            ww = min(bwid * 0.42, 1.25); wh = gh * 0.62
            for bi in range(nb0):
                idx, idy = ad(bi, m(seed, 13.0)), f32(6.0)
                r = hid(idx, idy, 1.7, 2.9, seed); r2 = hid(idx, idy, 3.3, 1.3, m(seed, 2.0))
                out.append(dict(t="win", fi=-1, u=(bi + 0.5) * bwid, v0=0.55, w=ww, h=wh, hole=False, shut=False, lit=r2 >= 0.9, dark=False,
                                curtain=False, open=r >= 0.2, bi=bi, nb=nb0, side=False, r=r, door=(bi == nb0 // 2)))
    # ---------------- upper floors
    old = 1.0 if st == 1 else 0.0
    tt = 1.0 if st == 4 else 0.0
    fi = 0
    while gh + fi * fh < H - 0.9 and fi < 12:
        nb = nb0
        if st in (0, 1, 4):
            hfl = bh2(ad(m(fi, 1.9), 3.0), m(seed, 1.1))
            nb = max(1, nb + (1 if hfl > 0.82 else -1 if hfl < 0.14 else 0))
        bwid = L / nb
        base = gh + fi * fh
        if st == 2:
            ww = min(bwid * 0.42, 1.25); wh = fh * 0.62; sill = 0.32 * fh
        else:
            szf = 0.86 + 0.3 * bh2(ad(m(fi, 2.3), 1.0), m(seed, 0.7)); szh = 0.9 + 0.22 * bh2(ad(m(fi, 0.9), 5.0), m(seed, 1.7))
            ww = (1.25 if old else 1.5 if tt else min(max(bwid * 0.68, 1.1), 2.6)) * szf
            wh = (1.5 if old else 1.35 if tt else fh * 0.58) * szh
            ww = min(ww, bwid - 0.35)
        for bi in range(nb):
            idx, idy = ad(bi, m(seed, 13.0)), f32(fi)
            r = hid(idx, idy, 1.7, 2.9, seed); r2 = hid(idx, idy, 3.3, 1.3, m(seed, 2.0))
            if st != 2:
                sill = (0.9 if (old or tt) else fh * 0.22) + (bh2(ad(idx, m(seed, 2.0)), ad(idy, m(seed, 2.0))) - 0.5) * 0.3
                rb = hid(idx, idy, 2.1, 7.7, m(seed, 1.3))
                hole = rb <= 0.16
            else:
                hole = False
            if base + sill + wh > H - 0.15:
                continue
            out.append(dict(t="win", fi=fi, u=(bi + 0.5) * bwid, v0=base + sill, w=ww, h=wh, hole=hole, shut=(st != 2 and r <= 0.22),
                            lit=(r2 >= (0.9 if st == 2 else 0.86)), dark=(0.6 <= r2 <= 0.74 and st != 2), curtain=(0.55 <= r <= 0.7 and st != 2),
                            open=(st == 2 and r >= 0.2), bi=bi, nb=nb, side=False, r=r))
        fi += 1
    return out
