"""Baked one-bounce sun light for city meshes (vertex attribute `_GI`, D31 "Lumen look" at build time).

`_GI` = irradiance that reaches a vertex after ONE diffuse bounce of the default sun, in units of the sun's irradiance on a surface facing it
(already multiplied by the albedo of the bouncing wall / ground, NOT by the receiver's albedo). The web adds it to the indirect diffuse light:
indirect += _GI * sunColor * sunIntensity * BRDF_Lambert(albedo) * gain (web/src/gi.js). Typical values: 0 (open roof) .. 0.05-0.15 (shaded wall
facing a sunlit wall across a narrow street).

Method (numpy, deterministic, same 1 m height raster as ao.py):
- sun-shadow raster S: a point (x, y, z) is sunlit iff z >= S[x, y] (max over the sun ray of h - s * tan(elev));
- wall-normal raster: outward normal of building footprints (gradient of the blurred mask);
- each vertex casts the ao.py azimuth rays; per ray the first building hit is a wall with radiance rho_w * lambert(sun on that wall) * lit
  fraction (two heights tested against S in the open cell in front of it); the wall fills the band up to the highest horizon elevation; walls
  also see the ground below the horizon (rho_g * sin(sun elev) * lit fraction of the ground along the ray) and the wall foot. Bands are cosine
  weighted toward the receiver normal (walls: only outward half; roofs/ground: sin^2; undersides: ground only).
The bake matches the default sun of web/src/config.js (sunAzimuthDeg / sunElevationDeg, read here); the sun is fixed in the game. If the
config sun changes, rebuild the tiles (web/src/gi.js fades `_GI` out when the live sun differs from GI_BAKED_SUN).
"""
import math
import os
import re
import numpy as np

import ao as AO

RHO_WALL = 0.5     # Hanoi walls: light lime / yellow paint
RHO_GROUND = 0.3   # pavement, asphalt, tiles
_CFG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "web", "src", "config.js")
# BAKE_GI2=1 (t1231_bake): second sun bounce (walls / ground lit by the first bounce) + adaptive wall / roof refinement (pipeline/bakefine.py).
# Same attribute names and units as v1, so tiles of both kinds render with the same web shader. Off = byte-identical v1 output.
V2 = os.environ.get("BAKE_GI2") == "1"
FINE = V2 and os.environ.get("BAKE_FINE") == "1"   # + adaptive refinement of Bldg_ walls / roofs (slow: ~x1.7 Bldg tris, ~+3 min per dense tile)


def tag():
    """Fingerprint part for tile markers / gen id: default sun + bake version (toggling BAKE_GI2 re-exports tiles)."""
    return "%s%s%s" % (baked_sun(), "|gi2" if V2 else "", "|fine" if FINE else "")


def baked_sun():
    """(azimuth deg, elevation deg) of the game's default sun, read from web/src/config.js (fallback 110 / 39.3)."""
    az, el = 110.0, 39.3
    try:
        t = open(_CFG, encoding="utf8").read()
        m = re.search(r"sunAzimuthDeg:\s*([-0-9.]+)", t); az = float(m.group(1)) if m else az
        m = re.search(r"sunElevationDeg:\s*([-0-9.]+)", t); el = float(m.group(1)) if m else el
    except OSError:
        pass
    return az, el


def _shift(a, dx, dy, fill=0.0):
    """out[j, i] = a[j + dy, i + dx] (zero outside)."""
    ny, nx = a.shape
    out = np.full_like(a, fill)
    if abs(dx) >= nx or abs(dy) >= ny:
        return out
    ys, yd = (slice(dy, ny), slice(0, ny - dy)) if dy >= 0 else (slice(0, ny + dy), slice(-dy, ny))
    xs, xd = (slice(dx, nx), slice(0, nx - dx)) if dx >= 0 else (slice(0, nx + dx), slice(-dx, nx))
    out[yd, xd] = a[ys, xs]
    return out


def prep(hm):
    """Per-raster tables (cached in hm): sun-shadow height S, outward wall normals (nx, ny), sun vectors."""
    if "_gi" in hm:
        return hm["_gi"]
    h = hm["h"]
    az, el = baked_sun()
    sx, sy = math.sin(math.radians(az)), math.cos(math.radians(az))      # pipeline x = east, y = north
    te = math.tan(math.radians(el))
    S = np.zeros_like(h)
    smax = min(220.0, float(h.max()) / max(te, 1e-3) + 2.0)
    s = 1.0
    while s <= smax:
        dx, dy = int(round(sx * s / AO.RES)), int(round(sy * s / AO.RES))
        np.maximum(S, _shift(h, dx, dy) - np.float32(s * te), out=S)
        s += 1.0 if s < 40 else 2.0
    m = (h > 1.0).astype(np.float32)
    for _ in range(2):
        p = np.pad(m, 1, mode="edge")
        m = sum(p[1 + a:p.shape[0] - 1 + a, 1 + b:p.shape[1] - 1 + b] for a in (-1, 0, 1) for b in (-1, 0, 1)) / 9.0
    p = np.pad(m, 1, mode="edge")
    gx = (p[1:-1, 2:] - p[1:-1, :-2]) * 0.5
    gy = (p[2:, 1:-1] - p[:-2, 1:-1]) * 0.5
    gl = np.sqrt(gx * gx + gy * gy)
    nwx, nwy = -gx / np.maximum(gl, 1e-6), -gy / np.maximum(gl, 1e-6)
    hm["_gi"] = dict(S=S, nwx=nwx.astype(np.float32), nwy=nwy.astype(np.float32), gl=gl.astype(np.float32),
                     sun=(np.float32(sx), np.float32(sy)), cel=np.float32(math.cos(math.radians(el))), sel=np.float32(math.sin(math.radians(el))))
    return hm["_gi"]


def outward_normals(hm, pos, nrm):
    """Facade-attached geometry (near detail, facade detail; often double sided, no NORMAL in near.glb): bake normal = outward normal of the
    nearest building wall (raster). Used for the AO and GI bake of Near_*/Detail_* meshes."""
    g = prep(hm)
    ny, nx = hm["h"].shape
    ix = np.clip(((pos[:, 0] - hm["x0"]) / AO.RES).astype(np.int32), 0, nx - 1)
    iy = np.clip(((pos[:, 1] - hm["y0"]) / AO.RES).astype(np.int32), 0, ny - 1)
    # a function of position only (the triangle normal is ignored): corners that share a position get the same AO/GI, so the per-corner
    # bake does not split the near mesh's shared vertices (near.glb size); no wall within ~2 m -> facing up
    wx, wy, gl = g["nwx"][iy, ix], g["nwy"][iy, ix], g["gl"][iy, ix]
    ok = gl > 0.02
    out = np.zeros_like(nrm)
    out[:, 0] = np.where(ok, wx, 0.0); out[:, 1] = np.where(ok, wy, 0.0); out[:, 2] = np.where(ok, 0.0, 1.0)
    return out


def gi_points(hm, pos, nrm, chunk=40000, e1=None):
    """e1 (BAKE_GI2): first-bounce irradiance rasters {wlo, whi: on walls (dilated into the building), g: on open ground}; the hit wall /
    ground then also reflects its own first bounce (= second bounce at the receiver)."""
    g = prep(hm)
    h, x0, y0, S = hm["h"], hm["x0"], hm["y0"], g["S"]
    ny, nx = h.shape
    sx, sy = g["sun"]; cel, sel = g["cel"], g["sel"]
    ang = (np.arange(AO.NAZ) + 0.5) * 2 * math.pi / AO.NAZ
    dxs, dys = np.cos(ang).astype(np.float32), np.sin(ang).astype(np.float32)
    steps = AO.STEPS
    out = np.empty(len(pos), np.float32)

    def cell(x, y):
        ix = ((x - x0) / AO.RES).astype(np.int32); iy = ((y - y0) / AO.RES).astype(np.int32)
        ok = (ix >= 0) & (ix < nx) & (iy >= 0) & (iy < ny)
        return np.clip(iy, 0, ny - 1), np.clip(ix, 0, nx - 1), ok

    def F(e):            # integral of cos^2 over elevation 0..e (vertical receiver band weight)
        return e * 0.5 + np.sin(2 * e) * 0.25

    for c0 in range(0, len(pos), chunk):
        P = pos[c0:c0 + chunk].astype(np.float32); Nn = nrm[c0:c0 + chunk]
        n = len(P)
        up = Nn[:, 2] > 0.7
        down = Nn[:, 2] < -0.7
        wall = ~up & ~down
        nh = Nn[:, :2] / np.maximum(np.linalg.norm(Nn[:, :2], axis=1), 1e-6)[:, None]
        off = np.where(wall, 0.7, 0.0).astype(np.float32)
        px = P[:, 0] + nh[:, 0] * off; py = P[:, 1] + nh[:, 1] * off
        z0 = P[:, 2]
        zg = np.maximum(z0, 0.1)
        E = np.zeros(n, np.float32)
        for k in range(AO.NAZ):
            dx, dy = dxs[k], dys[k]
            best = np.zeros(n, np.float32)
            s1 = np.full(n, np.inf, np.float32); h1 = np.zeros(n, np.float32); so = np.full(n, 0.5, np.float32)
            hit = np.zeros(n, bool)
            gnum = np.zeros(n, np.float32); gden = np.zeros(n, np.float32); ge1 = np.zeros(n, np.float32)
            sprev = 0.5
            for s in np.concatenate([[0.5], steps]).astype(np.float32):
                iy, ix, ok = cell(px + dx * s, py + dy * s)
                hh = np.where(ok, h[iy, ix], 0.0)
                if s >= 1.0:
                    np.maximum(best, (hh - z0 - 0.05) / (s + off), out=best)
                new = ~hit & (hh > 1.0) & (s >= 1.0)
                s1 = np.where(new, s, s1); h1 = np.where(new, hh, h1); so = np.where(new, np.float32(sprev), so)
                hit |= new
                free = ~hit & (hh <= 1.0)
                lit = (np.where(ok, S[iy, ix], 0.0) <= 0.05).astype(np.float32)
                w = (free / (1.0 + (s / zg) ** 2)).astype(np.float32)
                gnum += w * lit; gden += w
                if e1 is not None:
                    ge1 += w * np.where(ok, e1["g"][iy, ix], 0.0)
                sprev = s
            litg = np.where(gden > 0, gnum / np.maximum(gden, 1e-6), 0.0)
            # wall hit: radiance (x pi) = rho * lambert * lit fraction, tested in the open cell in front of it
            hy, hx, _ = cell(px + dx * np.where(hit, s1, 0), py + dy * np.where(hit, s1, 0))
            wx, wy, gl = g["nwx"][hy, hx], g["nwy"][hy, hx], g["gl"][hy, hx]
            wx = np.where(gl > 0.02, wx, -dx); wy = np.where(gl > 0.02, wy, -dy)
            lam = np.maximum(0.0, wx * sx + wy * sy) * cel
            oy, ox, ook = cell(px + dx * so, py + dy * so)
            So = np.where(ook, S[oy, ox], 0.0)
            top = np.maximum(h1, z0)
            lit_up = 0.5 * ((z0 + 0.25 * (top - z0) >= So).astype(np.float32) + (z0 + 0.75 * (top - z0) >= So).astype(np.float32))
            zl = np.minimum(z0, h1)
            lit_lo = 0.5 * ((0.25 * zl >= So).astype(np.float32) + (0.75 * zl >= So).astype(np.float32))
            Lup = np.where(hit, RHO_WALL * lam * lit_up, 0.0)
            Llo = np.where(hit, RHO_WALL * lam * lit_lo, 0.0)
            Lg = RHO_GROUND * sel * litg
            if e1 is not None:       # second bounce: the hit wall / the ground along the ray re-emit their first-bounce irradiance
                Lup = Lup + np.where(hit, RHO_WALL * e1["whi"][hy, hx], 0.0)
                Llo = Llo + np.where(hit, RHO_WALL * e1["wlo"][hy, hx], 0.0)
                Lg = Lg + RHO_GROUND * np.where(gden > 0, ge1 / np.maximum(gden, 1e-6), 0.0)
            th = np.arctan(best)
            # walls: outward half only, band weights F(.) * cos(dphi) * (2pi/NAZ) / pi
            cw = np.maximum(0.0, dx * nh[:, 0] + dy * nh[:, 1])
            ef = np.where(hit, np.arctan(zg / np.where(hit, s1, 1.0)), 0.0)
            Ew = cw * (2.0 / AO.NAZ) * (F(th) * Lup + F(ef) * Llo + (math.pi / 4 - F(ef)) * Lg)
            Eu = (np.sin(th) ** 2) * Lup / AO.NAZ
            E += np.where(wall, Ew, np.where(up, Eu, 0.0)).astype(np.float32)
        # undersides (balcony / eave soffits): lit ground below
        iy, ix, ok = cell(P[:, 0], P[:, 1])
        Ed = RHO_GROUND * sel * (np.where(ok, S[iy, ix], 0.0) <= 0.05)
        if e1 is not None:
            Ed = Ed + RHO_GROUND * np.where(ok, e1["g"][iy, ix], 0.0)
        out[c0:c0 + chunk] = np.where(down, Ed, E)
    return np.clip(out, 0.0, 1.0).astype(np.float32)


def _dilate(v, have, iters=16):
    """Spread raster values into cells without one (3x3 mean of valued neighbours, `iters` rings): wall values reach the building interior,
    where coarse ray steps land after passing the facade."""
    v = np.where(have, v, 0.0).astype(np.float32); have = have.copy()
    for _ in range(iters):
        if have.all():
            break
        sv = np.zeros_like(v); sn = np.zeros_like(v)
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                if a or b:
                    sv += _shift(v, a, b); sn += _shift(have.astype(np.float32), a, b)
        new = ~have & (sn > 0)
        v = np.where(new, sv / np.maximum(sn, 1.0), v); have |= new
    return v


def prep2(hm):
    """BAKE_GI2 first-bounce rasters (cached in hm): wall cells (building cells next to open ground) at a low (<= 2 m) and a high (0.6 H)
    point, open ground cells at 0.1 m facing up. Values in sun units like _GI."""
    if "_gi2" in hm:
        return hm["_gi2"]
    g = prep(hm)
    h, x0, y0 = hm["h"], hm["x0"], hm["y0"]
    bld = h > 1.0
    opn = ~bld
    edge = bld & (_shift(opn, 1, 0, True) | _shift(opn, -1, 0, True) | _shift(opn, 0, 1, True) | _shift(opn, 0, -1, True))
    iy, ix = np.nonzero(edge)
    nwx, nwy = g["nwx"][iy, ix], g["nwy"][iy, ix]
    cx = x0 + (ix + 0.5) * AO.RES + 0.5 * nwx; cy = y0 + (iy + 0.5) * AO.RES + 0.5 * nwy
    hh = h[iy, ix]
    pts, nrm = [], []
    for zz in (np.minimum(2.0, 0.5 * hh), 0.6 * hh):
        pts.append(np.stack([cx, cy, zz], 1)); nrm.append(np.stack([nwx, nwy, np.zeros_like(nwx)], 1))
    gy, gx = np.nonzero(opn)
    pts.append(np.stack([x0 + (gx + 0.5) * AO.RES, y0 + (gy + 0.5) * AO.RES, np.full(len(gx), 0.1)], 1))
    nrm.append(np.tile(np.array([[0.0, 0.0, 1.0]]), (len(gx), 1)))
    e = gi_points(hm, np.concatenate(pts).astype(np.float32), np.concatenate(nrm).astype(np.float32))
    n = len(ix)
    tabs = {}
    for k, vals in (("wlo", e[:n]), ("whi", e[n:2 * n])):
        r = np.zeros_like(h); r[iy, ix] = vals
        tabs[k] = _dilate(r, edge)
    r = np.zeros_like(h); r[gy, gx] = e[2 * n:]
    tabs["g"] = r
    hm["_gi2"] = tabs
    return tabs


def bake_points(hm, pts, nrm):
    """(ao, gi) for points with bake normals; unique (point, normal) rows are baked once (exact: the bake is per point)."""
    key = np.concatenate([pts.astype(np.float32), nrm.astype(np.float32)], 1)
    uq, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    P, N = uq[:, :3], uq[:, 3:]
    ao = np.clip(0.06 + 0.94 * AO.ao_points(hm, P, N), 0.0, 1.0).astype(np.float32)
    gi = gi_points(hm, P, N, e1=prep2(hm) if V2 else None)
    return ao[inv], gi[inv]


def bake(hm, pos, facade=False):
    """pos (3n,3) triangle corners -> (ao (3n,), gi (3n,)). facade=True: near / facade detail (normals from the nearest wall, see outward_normals)."""
    nrm = AO.corner_normals(pos)
    if facade:
        nrm = outward_normals(hm, pos, nrm)
    if V2:
        return bake_points(hm, pos, nrm)
    ao = np.clip(0.06 + 0.94 * AO.ao_points(hm, pos, nrm), 0.0, 1.0).astype(np.float32)
    return ao, gi_points(hm, pos, nrm)
