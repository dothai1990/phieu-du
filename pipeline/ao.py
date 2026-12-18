"""Baked ambient occlusion for city meshes (vertex attribute `_AO`, 0 = fully occluded .. 1 = open).

Horizon-based: a 1 m height raster of all lots (their roof heights); each vertex casts 16 azimuth rays over 10 distances (1..48 m) and takes the
highest occluder elevation per ray; visibility = 1 - sin(elevation), averaged with a cosine weight toward the surface normal (walls only see
outward). So alleys, courtyards and the foot of tall neighbours get dark, roofs and wall tops stay at ~1. Deterministic, numpy only.
"""
import math
import numpy as np

RES = 1.0
STEPS = np.array([1.0, 2.0, 3.5, 5.5, 8.0, 12.0, 17.0, 24.0, 34.0, 48.0], np.float32)
NAZ = 16


def build_hmap(lots, bounds, pitched_extra=1.2):
    x0, y0, x1, y1 = bounds
    x0, y0 = math.floor(x0) - 2, math.floor(y0) - 2
    nx, ny = int(math.ceil(x1 - x0)) + 6, int(math.ceil(y1 - y0)) + 6
    h = np.zeros((ny, nx), np.float32)
    for l in lots:
        ring = l["ring"]
        xs = [p[0] for p in ring]; ys = [p[1] for p in ring]
        i0, i1 = max(0, int((min(xs) - x0) / RES)), min(nx - 1, int((max(xs) - x0) / RES) + 1)
        j0, j1 = max(0, int((min(ys) - y0) / RES)), min(ny - 1, int((max(ys) - y0) / RES) + 1)
        if i1 < i0 or j1 < j0:
            continue
        X, Y = np.meshgrid(x0 + (np.arange(i0, i1 + 1) + 0.5) * RES, y0 + (np.arange(j0, j1 + 1) + 0.5) * RES)
        inside = np.zeros(X.shape, bool)
        n = len(ring)
        for k in range(n):
            ax, ay = ring[k]; bx, by = ring[(k + 1) % n]
            if ay == by:
                continue
            cond = (ay > Y) != (by > Y)
            inside ^= cond & (X < (bx - ax) * (Y - ay) / (by - ay) + ax)
        top = l["H"] + (pitched_extra if l.get("rtype") in (1, 2) else 0.0)
        sub = h[j0:j1 + 1, i0:i1 + 1]
        np.maximum(sub, np.where(inside, np.float32(top), np.float32(0)), out=sub)
    return {"h": h, "x0": np.float64(x0), "y0": np.float64(y0)}


def save_hmap(hm, path):
    np.savez_compressed(path + ".tmp.npz", h=hm["h"], x0=hm["x0"], y0=hm["y0"])
    import os
    os.replace(path + ".tmp.npz", path)


def load_hmap(path):
    z = np.load(path)
    return {"h": z["h"], "x0": float(z["x0"]), "y0": float(z["y0"])}


def corner_normals(pos):
    t = pos.reshape(-1, 3, 3)
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    l = np.linalg.norm(n, axis=1, keepdims=True)
    n = np.where(l > 1e-12, n / np.maximum(l, 1e-12), np.array([0, 0, 1.0]))
    return np.repeat(n, 3, axis=0).astype(np.float32)


def ao_points(hm, pos, nrm, chunk=40000):
    h, x0, y0 = hm["h"], hm["x0"], hm["y0"]
    ny, nx = h.shape
    out = np.empty(len(pos), np.float32)
    ang = (np.arange(NAZ) + 0.5) * 2 * math.pi / NAZ
    dxs, dys = np.cos(ang).astype(np.float32), np.sin(ang).astype(np.float32)
    for c0 in range(0, len(pos), chunk):
        P = pos[c0:c0 + chunk]; Nn = nrm[c0:c0 + chunk]
        nh = Nn[:, :2].copy()
        hl = np.linalg.norm(nh, axis=1)
        up = np.abs(Nn[:, 2]) > 0.7
        nh = nh / np.maximum(hl, 1e-6)[:, None]
        off = np.where(up, 0.0, 0.7).astype(np.float32)
        px = P[:, 0] + nh[:, 0] * off; py = P[:, 1] + nh[:, 1] * off
        z0 = P[:, 2]
        num = np.zeros(len(P), np.float32); den = np.zeros(len(P), np.float32)
        for k in range(NAZ):
            best = np.zeros(len(P), np.float32)
            for s in STEPS:
                ix = ((px + dxs[k] * s - x0) / RES).astype(np.int32); iy = ((py + dys[k] * s - y0) / RES).astype(np.int32)
                ok = (ix >= 0) & (ix < nx) & (iy >= 0) & (iy < ny)
                hh = np.where(ok, h[np.clip(iy, 0, ny - 1), np.clip(ix, 0, nx - 1)], 0.0)
                np.maximum(best, (hh - z0 - 0.05) / (s + off), out=best)
            sn = best / np.sqrt(1.0 + best * best)
            w = np.where(up, 1.0, np.maximum(0.0, dxs[k] * nh[:, 0] + dys[k] * nh[:, 1]) + 0.02).astype(np.float32)
            num += w * (1.0 - sn); den += w
        out[c0:c0 + chunk] = num / den
    return out


def bake(hm, pos):
    """pos (3n,3) triangle corners -> AO (3n,) in 0..1 (gentle curve so the darkest alleys stay readable)."""
    v = ao_points(hm, pos, corner_normals(pos))
    return np.clip(0.06 + 0.94 * v, 0.0, 1.0).astype(np.float32)


# ------------------------------------------------------------------ ground refinement
def wall_ring(hm, r=2, hmin=1.5):
    """Boolean raster (same grid as hm['h']): cells within r m outside a building footprint (the strip where wall-base AO changes)."""
    b = hm["h"] > hmin
    m = b.copy()
    for _ in range(r):
        p = np.pad(m, 1)
        m = p[1:-1, 1:-1] | p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]
    return m & ~b


_BARY = np.array([(i / 6.0, j / 6.0, 1.0 - (i + j) / 6.0) for i in range(7) for j in range(7 - i)], np.float32)


def refine_ground(hm, pos, uv, col, mat, tmax=2.4, passes=7):
    """Bisect ground triangles (longest edge) while they are longer than tmax and touch the 2 m strip along wall bases, so the per-vertex baked
    _AO can darken alleys and wall feet smoothly instead of one value per 4-30 m triangle. Geometry is unchanged (flat splits)."""
    ring = wall_ring(hm)
    x0, y0 = hm["x0"], hm["y0"]; ny, nx = ring.shape
    P = pos.reshape(-1, 3, 3).astype(np.float32); U = uv.reshape(-1, 3, 2).astype(np.float32); C = col.reshape(-1, 3, 4).astype(np.float32); M = mat.copy()
    for _ in range(passes):
        el = np.stack([np.linalg.norm(P[:, i, :2] - P[:, (i + 1) % 3, :2], axis=1) for i in range(3)], axis=1)
        mx = el.max(axis=1)
        cand = np.nonzero(mx > tmax)[0]
        if len(cand) == 0:
            break
        pts = np.einsum("sk,tkd->tsd", _BARY, P[cand][:, :, :2])               # (nc, 28, 2)
        ix = np.clip(((pts[..., 0] - x0) / RES).astype(np.int32), 0, nx - 1); iy = np.clip(((pts[..., 1] - y0) / RES).astype(np.int32), 0, ny - 1)
        hit = ring[iy, ix].any(axis=1)
        sp = cand[hit]
        if len(sp) == 0:
            break
        k = el[sp].argmax(axis=1)
        a = P[sp, k]; b = P[sp, (k + 1) % 3]; c = P[sp, (k + 2) % 3]
        ua = U[sp, k]; ub = U[sp, (k + 1) % 3]; uc = U[sp, (k + 2) % 3]
        ca = C[sp, k]; cb = C[sp, (k + 1) % 3]; cc = C[sp, (k + 2) % 3]
        pm, um, cm = (a + b) / 2, (ua + ub) / 2, (ca + cb) / 2
        keep = np.ones(len(P), bool); keep[sp] = False
        t1 = np.stack([a, pm, c], 1); t2 = np.stack([pm, b, c], 1)
        u1 = np.stack([ua, um, uc], 1); u2 = np.stack([um, ub, uc], 1)
        c1 = np.stack([ca, cm, cc], 1); c2 = np.stack([cm, cb, cc], 1)
        P = np.concatenate([P[keep], t1, t2]); U = np.concatenate([U[keep], u1, u2]); C = np.concatenate([C[keep], c1, c2])
        M = np.concatenate([M[keep], M[sp], M[sp]])
    return P.reshape(-1, 3), U.reshape(-1, 2), np.rint(C).astype(np.uint8).reshape(-1, 4), M
