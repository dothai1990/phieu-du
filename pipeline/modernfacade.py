"""Modern facades with real depth (2026-12-24): aluminium mullions + transoms, sills, ground-floor shopfront frames, an entrance canopy and a
rooftop equipment screen for modern lots (typ 3). Called from massing2.modern_depth (after fins / pilaster grid / louvres, which it skips).

The glazing system is picked from the seed with the SAME formula as the shader (web/src/buildingmat.js, modern branch, [glass]):
  sys = fract(seed * 0.53): < 0.45 curtain wall (continuous mullions, glass spandrels), < 0.8 ribbon windows (mullions only in the glass
  band, concrete spandrel), else punched windows (sills only).  frame colour = fract(seed * 0.413) (FRAME_COLS bands).
  pane width = L / round(L / 1.6) (= wlayout.bay_width(3)), floor lines gh + i*fh, gh = 4.4; spandrel = fh * (0.30 curtain | 0.40 other),
  glass head = fh - 0.18 (curtain) | fh - 0.35 (ribbon).
Everything is bfacade kind K_TRIM (plain, coloured by vertex colour): no new material or attribute. Own rng stream seed*1000+3501.
MODF=0 switches it off (= massing round 2 only)."""
import math
import os
import random

import numpy as np

ON = os.environ.get("MODF", "1") != "0"
K_FRONT, K_TRIM = 0, 2
T_MOD = 3
GH = 4.4
FRAME_COLS = ((0.45, (170, 174, 176)), (0.75, (54, 56, 58)), (0.9, (30, 30, 32)), (1.01, (96, 80, 62)))   # silver / dark grey / black / bronze
MAX_TRIS = 1800   # per lot: ribbon mullions stop here (the shader still paints the rest)


def frac32(seed, k):
    """fract(seed * k) in float32, as the GPU computes it (shader and pipeline must pick the same system / colour)."""
    x = np.float32(np.float32(seed) * np.float32(k))
    return float(x - np.floor(x))


def system(seed):
    s = frac32(seed, 0.53)
    return "curtain" if s < 0.45 else "ribbon" if s < 0.8 else "punched"


def frame_col(seed):
    f = frac32(seed, 0.413)
    return next(c for lim, c in FRAME_COLS if f < lim) + (255,)


def bays(L):
    nb = max(1, int(math.floor(min(L, 63.0) / 1.6 + 0.5)))
    if L > 63.0:                       # shader u runs past _EL=63 with the same pitch
        nb = max(1, int(math.floor(L / (63.0 / nb) + 0.5)))
    return nb, L / nb


def _frame(a, t, nrm):
    return lambda u, w, z: (a[0] + t[0] * u + nrm[0] * w, a[1] + t[1] * u + nrm[1] * w, z)


def _box(S, P, t, nrm, u0, u1, w0, w1, z0, z1, col, ex, faces):
    """Axis box in the edge frame (u along, w out, z up), 2 triangles per face: f front l(u0) r(u1) t top b bottom. Returns triangles."""
    n = 0
    if "f" in faces:
        S.quad("bfacade", P(u0, w1, z0), P(u1, w1, z0), P(u1, w1, z1), P(u0, w1, z1), (nrm[0], nrm[1], 0), [(u0, z0), (u1, z0), (u1, z1), (u0, z1)], col, ex=ex); n += 2
    for ch, u, sg in (("l", u0, -1), ("r", u1, 1)):
        if ch in faces:
            S.quad("bfacade", P(u, w0, z0), P(u, w1, z0), P(u, w1, z1), P(u, w0, z1), (t[0] * sg, t[1] * sg, 0), [(w0, z0), (w1, z0), (w1, z1), (w0, z1)], col, ex=ex); n += 2
    for ch, z, hz in (("t", z1, 1), ("b", z0, -1)):
        if ch in faces:
            S.quad("bfacade", P(u0, w0, z), P(u1, w0, z), P(u1, w1, z), P(u0, w1, z), (0, 0, hz), [(u0, w0), (u1, w0), (u1, w1), (u0, w1)], col, ex=ex); n += 2
    return n


def _seg_at(e, L, u0, u1, z):
    """Wall run of the edge covering [u0, u1] and free (not hidden by a neighbour) at height z, else None."""
    return next((s for s in e["segs"] if s[0] * L <= u0 and u1 <= s[1] * L and s[2] <= z), None)


def facade(S, lot, edges, zlo, zhi, skip_k=(), skip_every=0):
    """Mullions / transoms / sills on the front edges + ground shopfront frames + canopy + roof screen. skip_every > 0: bay lines k with
    k % skip_every == 0 already carry a fin or pilaster (massing2 var fins / grid)."""
    if not ON or lot["typ"] != T_MOD or lot.get("whole"):
        return 0
    seed, fh = lot["seed"], lot["floorH"]
    sysn = system(seed)
    rr = random.Random(int(seed * 1000) + 3501)
    fc = frame_col(seed)
    md = rr.uniform(0.08, 0.14)                  # mullion depth (glass reads recessed by this much)
    mw = 0.06
    sp = fh * (0.30 if sysn == "curtain" else 0.40)
    head = fh - (0.18 if sysn == "curtain" else 0.35)
    top = zhi - 0.15
    nfl = max(0, int(math.floor((zhi - GH) / fh + 0.05)))
    rec = lot.get("_rec")
    rec_e = lot["edges"][rec["i"]] if rec and 0 <= rec.get("i", -1) < len(lot.get("edges", ())) else None
    tris = 0
    fronts = [e for e in edges if e["kind"] == K_FRONT and e["L"] >= 4.0 and e["segs"]]
    for e in fronts:
        L = e["L"]; t, nrm = e["t"], e["nrm"]; P = _frame(e["a"], t, nrm)
        ex = (seed, T_MOD + 8 * K_TRIM, fh, min(L, 63.0))
        nb, pw = bays(L)
        lines = [k for k in range(1, nb) if not (skip_every and k % skip_every == 0)]
        # floors: transoms (sill + head) or sills
        for fi in range(nfl):
            zf = GH + fi * fh
            if zf < zlo - 0.01 or zf + fh > zhi + 0.05:
                continue
            for f0, f1, v0 in e["segs"]:
                u0, u1 = f0 * L + 0.02, f1 * L - 0.02
                if u1 - u0 < 0.8:
                    continue
                if v0 <= zf + sp - 0.05:
                    tris += _box(S, P, t, nrm, u0, u1, 0.0, md * (0.8 if sysn != "punched" else 0.7), zf + sp - 0.06, zf + sp, fc if sysn != "punched" else lot["col"], ex, "ftb")
                if sysn != "punched" and v0 <= zf + head - 0.05:
                    tris += _box(S, P, t, nrm, u0, u1, 0.0, md * 0.8, zf + head - 0.05, zf + head, fc, ex, "fb")
        # mullions
        if sysn == "curtain":
            for k in lines:
                u = k * pw
                for f0, f1, v0 in e["segs"]:
                    if f0 * L <= u - mw and u + mw <= f1 * L:
                        z0 = max(GH, zlo, v0)
                        if top - z0 > 1.0:
                            tris += _box(S, P, t, nrm, u - mw / 2, u + mw / 2, 0.0, md, z0, top, fc, ex, "flr")
        elif sysn == "ribbon":
            for fi in range(nfl):
                zf = GH + fi * fh
                if zf < zlo - 0.01 or zf + fh > zhi + 0.05:
                    continue
                for k in lines:
                    if tris > MAX_TRIS:
                        break
                    u = k * pw
                    if _seg_at(e, L, u - mw, u + mw, zf + sp):
                        tris += _box(S, P, t, nrm, u - mw / 2, u + mw / 2, 0.0, md, zf + sp, zf + head - 0.05, fc, ex, "flr")
        # ground floor shopfront: kick plate, head transom, mullions every bay (not on the colonnade edge: massing2 moved that wall back)
        if zlo < 0.5 and e is not rec_e:
            for f0, f1, v0 in e["segs"]:
                if v0 > 0.3 or (f1 - f0) * L < 1.2:
                    continue
                u0, u1 = f0 * L + 0.02, f1 * L - 0.02
                tris += _box(S, P, t, nrm, u0, u1, 0.0, 0.04, 0.0, 0.5, _sh(fc, 0.8), ex, "ft")
                tris += _box(S, P, t, nrm, u0, u1, 0.0, 0.1, GH - 0.62, GH - 0.5, fc, ex, "fb")
                for k in range(1, nb):
                    u = k * pw
                    if u0 + 0.1 < u < u1 - 0.1:
                        tris += _box(S, P, t, nrm, u - 0.05, u + 0.05, 0.0, 0.1, 0.5, GH - 0.62, fc, ex, "flr")
    # entrance canopy on the longest front (not where massing2 made a colonnade)
    cand = [e for e in fronts if e is not rec_e and e["L"] >= 6.0]
    if zlo < 0.5 and cand and rr.random() < 0.7:
        e = max(cand, key=lambda x: x["L"])
        L = e["L"]; t, nrm = e["t"], e["nrm"]; P = _frame(e["a"], t, nrm)
        nb, pw = bays(L)
        k = rr.randrange(nb)
        w = pw * rr.choice((2, 2, 3))
        uc = min(max((k + 0.5) * pw, w / 2 + 0.3), L - w / 2 - 0.3)
        if _seg_at(e, L, uc - w / 2, uc + w / 2, 0.0):
            ex = (seed, T_MOD + 8 * K_TRIM, fh, min(L, 63.0))
            dep, th = rr.uniform(1.2, 2.2), rr.uniform(0.12, 0.22)
            z = GH - 0.42
            tris += _box(S, P, t, nrm, uc - w / 2, uc + w / 2, 0.0, dep, z, z + th, _sh(fc, 1.0), ex, "flrtb")
            for s in (-1, 1):                         # two steel tie rods up to the wall
                u = uc + s * (w / 2 - 0.1)
                tris += _box(S, P, t, nrm, u - 0.02, u + 0.02, dep * 0.45, dep * 0.45 + 0.04, z + th, z + th + 0.9, _sh(fc, 0.7), ex, "flr")
    # rooftop equipment screen (louvred metal box) on bigger blocks
    if not (zlo < 0.5 and lot.get("_sbH")):     # bldg hook marks a set-back crown: the screen goes on the crown roof only
        tris += roof_screen(S, lot, edges, zhi, rr)
    return tris


def _sh(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c[:3]) + (255,)


def roof_screen(S, lot, edges, zhi, rr):
    """Louvred equipment screen set back from the parapet: 4 thin walls 1.6-2.2 m high with a few horizontal slats (by vertex colour)."""
    if lot["floors"] < 5 or rr.random() > 0.65:
        return 0
    pts = [e["a"] for e in edges]
    if len(pts) < 3:
        return 0
    import bldg                                     # lazy: bldg imports massing2 which imports this module
    cx, cy, ux, uy, ln, wd = bldg.obb(pts)
    if ln * wd < 150.0 or wd < 8.0:
        return 0
    sl, sw = rr.uniform(0.3, 0.5) * ln, rr.uniform(0.35, 0.55) * wd
    ox, oy = rr.uniform(-0.15, 0.15) * ln, rr.uniform(-0.12, 0.12) * wd
    h = rr.uniform(1.6, 2.2)
    col = rr.choice(((150, 152, 150), (118, 122, 124), (176, 176, 170))) + (255,)
    vx, vy = -uy, ux
    c0 = (cx + ux * ox + vx * oy, cy + uy * ox + vy * oy)
    z0, tris = zhi, 0
    for (a, t, L) in (((-sl / 2, -sw / 2), (ux, uy), sl), ((sl / 2, -sw / 2), (vx, vy), sw), ((sl / 2, sw / 2), (-ux, -uy), sl), ((-sl / 2, sw / 2), (-vx, -vy), sw)):
        A = (c0[0] + ux * a[0] + vx * a[1], c0[1] + uy * a[0] + vy * a[1])
        nrm = (t[1], -t[0])                            # outward for a counter-clockwise walk
        P = _frame(A, t, nrm)
        ex = (lot["seed"], T_MOD + 8 * K_TRIM, lot["floorH"], min(L, 63.0))
        tris += _box(S, P, t, nrm, 0.0, L, -0.05, 0.0, z0, z0 + h, col, ex, "f")
        for i in range(4):                              # louvre slats
            z = z0 + 0.25 + i * (h - 0.4) / 3.0
            tris += _box(S, P, t, nrm, 0.0, L, 0.0, 0.06, z - 0.05, z, _sh(col, 0.75), ex, "fb")
    return tris
