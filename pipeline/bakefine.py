"""Error-driven mesh refinement for the baked per-vertex light (BAKE_GI2, t1231_bake).

The baked _AO / _GI live on vertices, so a 5-25 m wall or roof triangle can only hold a linear ramp: the dark strip where a low roof meets a
taller neighbour, the fall-off along an alley wall, the warm patch opposite a sunlit facade are lost (data/work/t1231_bake: 40 % of the wall
area and 72 % of the roof area of tile -3_-2 deviate > 0.08 AO from a dense bake). `refine` bisects only the edges whose midpoint bake differs
from the linear interpolation of its end points by more than a threshold, then closes the split conformingly (longest-edge bisection with
closure: every split triangle has its longest edge split, neighbours across a split edge are split too), so no T-junctions / cracks appear.
Flat splits: positions, UV, colours and the extra attributes are interpolated linearly, so the rendered surface is unchanged except the light.
"""
import os

import numpy as np

import ao as AO
import gi as GI

THR_AO = 0.08      # split an edge when its midpoint AO deviates more than this from the end points' mean
THR_GI = 0.025     # ... or its midpoint bounce (sun units; walls typically 0.02-0.15)
EMIN = 2.0         # never split edges shorter than this (m): the AO raster is 1 m, finer splits chase raster noise
PASSES = 3
if os.environ.get("BAKEFINE"):     # tuning: BAKEFINE=thr_ao,thr_gi,emin,passes
    _v = os.environ["BAKEFINE"].split(",")
    THR_AO, THR_GI, EMIN, PASSES = float(_v[0]), float(_v[1]), float(_v[2]), int(_v[3])


def _edge_ids(P):
    """Per-triangle edge ids (t, 3) of edge k = (corner k, corner k+1), shared by every triangle that has the same two end points (1 mm)."""
    q = np.round(P.reshape(-1, 3) * 1000.0).astype(np.int64)
    _, vid = np.unique(q, axis=0, return_inverse=True)
    vid = vid.reshape(-1, 3)
    a = vid; b = np.roll(vid, -1, axis=1)
    lo, hi = np.minimum(a, b), np.maximum(a, b)
    key = lo * (int(vid.max()) + 1) + hi
    _, eid = np.unique(key.reshape(-1), return_inverse=True)
    return eid.reshape(-1, 3)


def _split(P, A, marked, eid, longest):
    """Split every triangle with marked edges (its longest edge is marked by closure): 1 edge -> 2, 2 -> 3, 3 -> 4 triangles.
    P (t,3,3) positions, A (t,3,k) attributes interpolated with them. Winding is kept."""
    T = len(P)
    m = marked[eid]                                       # (t, 3)
    sel = m.any(axis=1)
    keepP, keepA = [P[~sel]], [A[~sel]]
    idx = np.nonzero(sel)[0]
    if len(idx):
        k = longest[idx]
        r = np.arange(len(idx))
        X = np.concatenate([P[idx], A[idx]], axis=2)       # (s, 3, 3+k): interpolate everything together
        a, b, c = X[r, k], X[r, (k + 1) % 3], X[r, (k + 2) % 3]
        mab = (a + b) * 0.5
        sbc = m[idx, (k + 1) % 3]                         # edge b-c marked
        sca = m[idx, (k + 2) % 3]                         # edge c-a marked
        mbc, mca = (b + c) * 0.5, (c + a) * 0.5
        out = []
        # child 1 = (a, mab, c): split at c-a if marked
        out.append(np.where(sca[:, None, None], np.stack([a, mab, mca], 1), np.stack([a, mab, c], 1)))
        out.append(np.stack([mab, c, mca], 1)[sca])
        # child 2 = (mab, b, c): split at b-c if marked
        out.append(np.where(sbc[:, None, None], np.stack([mab, b, mbc], 1), np.stack([mab, b, c], 1)))
        out.append(np.stack([mab, mbc, c], 1)[sbc])
        Y = np.concatenate(out)
        keepP.append(Y[..., :3]); keepA.append(Y[..., 3:])
    return np.concatenate(keepP), np.concatenate(keepA), sel


def refine(hm, pos, attrs, thr_ao=None, thr_gi=None, emin=None, passes=None):
    """pos (3n,3) triangle soup + list of per-corner attribute arrays (3n, k) -> refined (pos, attrs, stats). Only triangles created in the
    previous pass are tested again. Light is evaluated with the same bake as the final export (gi.bake_points)."""
    thr_ao = THR_AO if thr_ao is None else thr_ao; thr_gi = THR_GI if thr_gi is None else thr_gi
    emin = EMIN if emin is None else emin; passes = PASSES if passes is None else passes
    P = pos.reshape(-1, 3, 3).astype(np.float64)
    ks = [a.shape[1] for a in attrs]
    A = np.concatenate([a.reshape(-1, 3, a.shape[1]).astype(np.float64) for a in attrs], axis=2)
    n0 = len(P)
    active = np.ones(len(P), bool)
    for _ in range(passes):
        el = np.stack([np.linalg.norm(P[:, i] - P[:, (i + 1) % 3], axis=1) for i in range(3)], axis=1)
        longest = el.argmax(axis=1)
        eid = _edge_ids(P)
        cand = np.nonzero(active & (el.max(axis=1) > emin))[0]
        if len(cand) == 0:
            break
        C = P[cand]
        nrm = AO.corner_normals(C.reshape(-1, 3).astype(np.float32))           # face normal per corner
        mids = (C + np.roll(C, -1, axis=1)) * 0.5                               # midpoint of edge k
        pts = np.concatenate([C.reshape(-1, 3), mids.reshape(-1, 3)]).astype(np.float32)
        ao, gi = GI.bake_points(hm, pts, np.concatenate([nrm, nrm]))
        nc = len(cand) * 3
        ac, gc = ao[:nc].reshape(-1, 3), gi[:nc].reshape(-1, 3)
        am, gm = ao[nc:].reshape(-1, 3), gi[nc:].reshape(-1, 3)
        ea = np.abs(am - 0.5 * (ac + np.roll(ac, -1, axis=1)))
        eg = np.abs(gm - 0.5 * (gc + np.roll(gc, -1, axis=1)))
        want = ((ea > thr_ao) | (eg > thr_gi)) & (el[cand] > emin)
        marked = np.zeros(int(eid.max()) + 1, bool)
        marked[eid[cand][want]] = True
        if not marked.any():
            break
        while True:                                       # closure: a triangle with any marked edge gets its longest edge marked
            has = marked[eid].any(axis=1)
            lm = eid[np.arange(len(P)), longest]
            need = has & ~marked[lm]
            if not need.any():
                break
            marked[lm[need]] = True
        nkeep = int((~marked[eid].any(axis=1)).sum())
        P, A, _ = _split(P, A, marked, eid, longest)
        active = np.zeros(len(P), bool); active[nkeep:] = True
    out, o = [], 0
    for k in ks:
        out.append(A[..., o:o + k].reshape(-1, k)); o += k
    return P.reshape(-1, 3).astype(np.float32), out, (n0, len(P))
