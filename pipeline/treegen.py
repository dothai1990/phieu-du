"""Procedural tree library (pure Python + numpy + PIL): 9 species x 2-3 variants, LOD0 meshes (trunk/branch tubes + alpha leaf cards).
Writes web/assets/trees_models.glb (nodes <species>_v<k>, primitives <node>_bark / <node>_leaf), web/assets/trees/{lib.json,leaf_atlas.png,bark_*.jpg,bark_*_n.jpg}.
LOD1 (8-view impostor) is baked in the browser from these meshes (web/src/treeimp.js). Run: python pipeline/treegen.py [species ...]  (resumable via --force).
Axes: glTF (+Y up); trunk base at the origin; trees lean toward +X (placement yaws them, e.g. toward the water)."""
import json, math, os, struct, sys, time
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import treegen_tex as TX

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.environ.get("TREEGEN_ASSETS") or os.path.join(ROOT, "web", "assets")  # env: test into a scratch web root
OUT = os.path.join(ASSETS, "trees")
BARK_RAW = os.path.join(ROOT, "data", "raw", "trees", "bark")
Y = np.array([0.0, 1.0, 0.0])
LEAF_DENS = 1.7  # 2026-12-24: cards are ~0.72x the old size, so ~1.7x as many keep the crown cover
STYLE = {}  # trunk style of the tree being built (main() sets it from BASE): flare, bump, phase
# 2026-12-24 per species: (base flare, trunk bump, surface roots, root length x trunk radius). Xà cừ / si have big surface roots in Hà Nội.
BASE = {"lieu": (0.25, 0.05, 4, 4.0), "locvung": (0.35, 0.06, 5, 4.5), "si": (0.45, 0.07, 9, 5.5), "sau": (0.3, 0.04, 5, 4.5),
        "xacu": (0.5, 0.05, 8, 6.0), "phuong": (0.4, 0.05, 6, 5.0), "bang": (0.35, 0.05, 5, 4.5), "sua": (0.25, 0.05, 4, 4.0),
        "banglang": (0.25, 0.06, 4, 4.0)}
AO_CELL, AO_K = 0.55, 0.2  # crown AO grid cell (m) and extinction per m2 of leaf card per m3 (cards are ~half alpha + random tilt)


def nrm(v):
    n = np.linalg.norm(v)
    return v / n if n > 1e-9 else np.array([0.0, 1.0, 0.0])


def perp(d):
    r = np.array([1.0, 0, 0]) if abs(d[0]) < 0.9 else np.array([0.0, 0, 1.0])
    u = nrm(np.cross(d, r))
    return u, np.cross(d, u)


def tilt(d, a, az):
    """Rotate unit vector d by angle a away from itself, toward azimuth az around d."""
    u, v = perp(d)
    return nrm(math.cos(a) * d + math.sin(a) * (math.cos(az) * u + math.sin(az) * v))


class Mesh:
    """Triangle soup with the vertex attributes the web shader needs: pos, normal, uv, colour (tint*AO), wind (sway, flutter, phase, hang)."""
    def __init__(self):
        self.P, self.N, self.UV, self.C, self.W, self.I = [], [], [], [], [], []
        self.n = 0

    def add(self, p, nr, uv, col, wind, idx):
        self.P.append(p); self.N.append(nr); self.UV.append(uv); self.C.append(col); self.W.append(wind)
        self.I.append(np.asarray(idx) + self.n); self.n += len(p)

    def tube(self, pts, radii, sides, col=1.0, flute=(0, 0.0), uvr=0.9, windk=1.0):
        pts = np.asarray(pts, float); n = len(pts)
        T = np.gradient(pts, axis=0); T = T / np.maximum(np.linalg.norm(T, axis=1)[:, None], 1e-9)
        N0, B0 = perp(T[0]); Ns = []; Bs = []
        for i in range(n):
            if i:
                N0 = N0 - T[i] * np.dot(N0, T[i]); N0 = nrm(N0)
            Ns.append(N0); Bs.append(np.cross(T[i], N0))
        seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
        s = np.concatenate([[0], np.cumsum(seg)])
        circ = 2 * math.pi * radii[0]
        ur = max(1, round(circ / uvr))
        # radius grid R[i, j]; trunks (flute set) also get STYLE: base flare + sharp buttress ridges + low-frequency bumps (less tube-like)
        st = STYLE if flute[0] else {}
        fl, bump, ph = st.get("flare", 0.0), st.get("bump", 0.0), st.get("phase", (0.0, 0.0, 0.0))
        R = np.zeros((n, sides + 1)); D = []
        for i in range(n):
            Di = []
            for j in range(sides + 1):
                a = 2 * math.pi * j / sides
                Di.append(math.cos(a) * Ns[i] + math.sin(a) * Bs[i])
                r = radii[i]
                if flute[0]:  # buttress / fluting near the base
                    rib = math.sin(flute[0] * a + 0.7)
                    if fl:  # 2026-12-24: ridges peak sharper (roots run into the trunk), base swells
                        rib = (abs(rib) ** 0.6) * 1.6 - 0.55
                    r *= 1 + flute[1] * math.exp(-s[i] / 1.6) * rib
                    r *= 1 + fl * math.exp(-s[i] / 0.55)
                    if bump:
                        r *= 1 + bump * (math.sin(2 * a + ph[0] + s[i] * 0.9) * 0.5 + math.sin(3 * a + ph[1] - s[i] * 1.7) * 0.3 + math.sin(s[i] * 2.3 + ph[2]) * 0.4)
                R[i, j] = r
            D.append(Di)
        dR = np.gradient(R, s, axis=0) if n > 1 and s[-1] > 0 else np.zeros_like(R)
        P, Nn, UV = [], [], []
        for i in range(n):
            for j in range(sides + 1):
                d = D[i][j]
                P.append(pts[i] + d * R[i, j]); Nn.append(nrm(d - T[i] * float(np.clip(dR[i, j], -3, 3)))); UV.append((ur * j / sides, s[i] / uvr))
        P = np.array(P); h = np.clip(P[:, 1], 0, None)
        idx = []
        for i in range(n - 1):
            for j in range(sides):
                a = i * (sides + 1) + j; b = a + 1; c = a + sides + 1; d = c + 1
                idx += [a, c, b, b, c, d]
        wind = np.zeros((len(P), 4)); wind[:, 0] = np.clip((h / self.H) ** 1.6 * windk, 0, 1); wind[:, 2] = 0.5
        colv = np.full((len(P), 3), col)
        self.add(P, np.array(Nn), np.array(UV), colv, wind, idx)

    def card(self, c, right, up, hw, hh, uv, col, nr, flutter=1.0, hang=False, phase=0.0, top_anchor=False, uv_flip=False):
        c = np.asarray(c, float)
        if top_anchor:  # c is the top-centre of the card (strands)
            c = c - up * hh
        P = np.array([c - right * hw - up * hh, c + right * hw - up * hh, c + right * hw + up * hh, c - right * hw + up * hh])
        u0, v0, u1, v1 = uv
        UV = np.array([(u0, v1), (u1, v1), (u1, v0), (u0, v0)])
        wind = np.zeros((4, 4))
        sw = np.clip((np.maximum(P[:, 1], 0) / self.H) ** 1.6, 0, 1)
        wind[:, 0] = sw; wind[:, 1] = flutter * np.array([1.0, 1.0, 1.0, 1.0]); wind[:, 2] = phase % 1.0
        if hang:
            wind[:, 3] = np.array([1.0, 1.0, 0.0, 0.0]); wind[:, 1] = 0.3
        colv = np.tile(np.asarray(col, float), (4, 1))
        self.add(P, np.tile(nr, (4, 1)), UV, colv, wind, [0, 1, 2, 0, 2, 3])

    def arrays(self):
        P = np.concatenate(self.P).astype(np.float32); N = np.concatenate(self.N).astype(np.float32)
        UV = np.concatenate(self.UV).astype(np.float32); C = np.concatenate(self.C).astype(np.float32)
        W = np.concatenate(self.W).astype(np.float32); I = np.concatenate(self.I).astype(np.uint32)
        return P, N, UV, C, W, I


class Tree:
    def __init__(self, rng, H):
        self.rng = rng; self.H = H
        self.bark = Mesh(); self.leaf = Mesh()
        self.bark.H = H; self.leaf.H = H
        self.crown_c = np.array([0, H * 0.6, 0.0]); self.crown_r = np.array([4.0, H * 0.4, 4.0])
        self.pts_end = []   # terminal branch point sets for leafing
        self.branch_pts = []  # (p, d, r, level) samples for strands / roots
        self.az = rng.uniform(0, 6.28)

    def golden(self):
        self.az += 2.399
        return self.az


def trunk_path(rng, H0, lean, wob, n=10):
    pts = []
    for i in range(n + 1):
        t = i / n
        pts.append(np.array([lean * t ** 2 + rng.normal(0, wob) * t, H0 * t, rng.normal(0, wob) * t * 0.6]))
    return pts


def limb(T, rng, p, d, L, r0, lv, levels, P):
    """Recursive branch: tube + children + leaf anchors. levels[lv] gives child counts etc."""
    cfg = levels[lv]
    seg = P.get("seg", 0.8)
    n = max(3, int(L / seg))
    pts = [np.array(p, float)]; rad = [r0]
    dd = nrm(d)
    cur = pts[0]
    for i in range(n):
        dd = dd + rng.normal(0, cfg.get("wob", 0.12), 3) + Y * cfg.get("trop", 0.0) * (1.0 / n) * 2.2
        # keep crown inside its envelope: bend toward the axis when the tip is too far out
        hor = np.array([cur[0] - T.cx, 0, cur[2]])
        ex = np.linalg.norm(hor) / max(T.Rc, 1e-3)
        if ex > 1.0:
            dd = dd - nrm(hor) * (ex - 1.0) * 1.2
        if cur[1] < P.get("floor", 1.3) and lv > 0:
            dd = dd + Y * (P.get("floor", 1.3) - cur[1]) * 0.9
        dd = nrm(dd)
        cur = cur + dd * (L / n)
        pts.append(cur.copy())
        rad.append(max(0.008, r0 * (1 - (1 - cfg.get("tip", 0.25)) * (i + 1) / n)))
    sides = cfg.get("sides", 6)
    T.bark.tube(pts, rad, sides, col=P.get("bark_col", 1.0) * (0.85 if lv else 1.0), windk=cfg.get("windk", 1.0))
    T.branch_pts.append((pts, rad, lv))
    if lv + 1 < len(levels):
        nc = cfg["n"] if isinstance(cfg["n"], int) else rng.integers(cfg["n"][0], cfg["n"][1] + 1)
        t0, t1 = cfg.get("t", (0.25, 0.95))
        for k in range(nc):
            t = t0 + (t1 - t0) * (k + rng.random() * 0.8) / nc
            i = min(len(pts) - 2, int(t * (len(pts) - 1)))
            cp = pts[i]; tang = nrm(pts[i + 1] - pts[i])
            a = rng.uniform(*cfg["ang"]); az = T.golden() + rng.normal(0, 0.3)
            cd = tilt(tang, a, az)
            ln = L * cfg["len"] * (1 - 0.45 * t) * rng.uniform(0.8, 1.15)
            limb(T, rng, cp, cd, ln, rad[i] * cfg.get("rad", 0.55), lv + 1, levels, P)
    else:
        T.pts_end.append((pts, dd))


def leafify(T, rng, P):
    """Leaf cards along terminal branches. P['tiles'] = list of (tile id, card w, card h, weight)."""
    tiles = P["tiles"]; wts = np.array([t[3] for t in tiles], float); wts /= wts.sum()
    cc, cr = T.crown_c, T.crown_r
    per = P.get("clusters", 3); cards = int(round(P.get("cards", 4) * P.get("dens", 1.7) * LEAF_DENS)); spread = P.get("spread", 0.5) * 1.1
    t0 = P.get("leaf_t0", 0.35)
    horiz = P.get("horizontal", 0.0)
    for pts, d in T.pts_end:
        m = len(pts)
        for k in range(per):
            f = t0 + (1 - t0) * (k + 0.6) / per if k < per - 1 else 1.0
            i = min(m - 1, int(f * (m - 1)))
            ctr = pts[i]
            for q in range(cards):
                off = rng.normal(0, spread, 3) * np.array([1, 0.7, 1])
                c = ctr + off
                ti = rng.choice(len(tiles), p=wts)
                tid = tiles[ti][0]; w, h = TX.TILES[tid][2:4]  # card = the tile's real size (photo leaves at true scale)
                rad = nrm((c - cc) / cr)
                ao = P.get("leaf_tint", 1.0) * rng.uniform(0.9, 1.08)  # 2026-12-24: occlusion now from crown_ao() (leaf-density rays)
                if horiz > 0:  # umbrella / tiered crowns: leaf plates lie almost flat
                    nc = nrm(Y * (0.6 + horiz) + rng.normal(0, 0.35, 3))
                else:
                    nc = nrm(rad * 0.75 + rng.normal(0, 0.65, 3))
                u, v = perp(nc)
                rot = rng.uniform(0, 6.28) if horiz > 0 else rng.normal(0, 0.9)
                # card "up" = world up projected on the plane (leaves hang naturally), then rotated
                up = Y - nc * np.dot(Y, nc)
                up = nrm(up) if np.linalg.norm(up) > 0.2 else u
                right = nrm(np.cross(up, nc))
                up2 = math.cos(rot) * up + math.sin(rot) * right
                right2 = nrm(np.cross(up2, nc))
                sz = rng.uniform(0.85, 1.2) * P.get("leaf_scale", 1.0)
                snr = nrm(rad * 0.7 + Y * 0.3 + nc * 0.2)  # smoothed normal: soft crown lighting
                T.leaf.card(c, right2, up2, w * sz / 2, h * sz / 2, TX.tile_uv(tid), (ao,) * 3, snr, flutter=1.0, phase=rng.random())


def strands(T, rng, P, count, tile, w, lens, ground_clear=1.0, sources=None, flutter=0.3, trunk=None, keep=(0.0, 0.0), ragged=0.0):
    """Hanging curtains (willow twigs, aerial roots, flower racemes): two crossed vertical cards from points on branches.
    trunk/keep=(radius, floor): strands rooted within `radius` m (horizontal) of the trunk path stay above `floor` m, so the trunk and the
    first forks read through the curtain instead of being cut by its flat lower edge; ragged = random extra clearance (m) per strand."""
    cand = []
    for pts, rad, lv in (sources or T.branch_pts):
        if lv < P.get("strand_lv", 1):
            continue
        for i in range(1, len(pts)):
            cand.append(pts[i])
    if not cand:
        return
    tpx = np.array([[q[0], q[2]] for q in trunk]) if trunk is not None else None
    for k in range(count):
        p = cand[rng.integers(len(cand))] + rng.normal(0, 0.12, 3)
        gc = ground_clear + (rng.random() ** 1.5) * ragged
        if tpx is not None and keep[0] > 0:
            dmin = np.min(np.hypot(tpx[:, 0] - p[0], tpx[:, 1] - p[2]))
            if dmin < keep[0]:
                gc = max(gc, keep[1] * (1 - 0.5 * dmin / keep[0]))
        room = p[1] - gc
        if room < 0.6:
            continue
        L = min(rng.uniform(*lens), room)
        hw = w * rng.uniform(0.8, 1.2) / 2
        hh = L / 2
        ang = rng.uniform(0, math.pi)
        for a in (ang, ang + math.pi / 2):
            right = np.array([math.cos(a), 0, math.sin(a)])
            nc = np.array([-math.sin(a), 0, math.cos(a)])
            tint = (float(np.clip(0.7 + 0.35 * rng.random(), 0.6, 1.1)),) * 3
            T.leaf.card(p, right, Y, hw, hh, TX.tile_uv(tile), tint, nrm(nc * 0.4 + Y * 0.5 + rng.normal(0, 0.2, 3)), flutter=flutter, hang=True, phase=rng.random(), top_anchor=True)


def roots(T, rng, count, pillars, base_r):
    """Aerial roots: thin tubes from lower limb points down to the ground; a few thicken into pillar roots."""
    cand = []
    for pts, rad, lv in T.branch_pts:
        if lv == 0:
            continue
        for i in range(1, len(pts) - 1):
            if pts[i][1] > 3.0:
                cand.append((pts[i], rad[i]))
    for k in range(count):
        p, r = cand[rng.integers(len(cand))]
        n = 6
        h = p[1]
        pts = [p + np.array([rng.normal(0, 0.05), -h * i / n, rng.normal(0, 0.05)]) + np.array([math.sin(i * 0.9 + k) * 0.08, 0, math.cos(i * 0.7 + k) * 0.08]) for i in range(n + 1)]
        pillar = k < pillars
        r0 = (rng.uniform(0.07, 0.14) if pillar else rng.uniform(0.012, 0.03))
        rads = [r0 * (0.6 + 0.4 * (i / n) ** 0.7) if pillar else r0 for i in range(n + 1)]
        T.bark.tube(pts, rads, 5 if pillar else 3, col=0.9, uvr=0.7, windk=0.4 if not pillar else 0.0)


def surface_roots(T, rng, r0, count, lenk):
    """2026-12-24: roots that leave the flared base and run out along the ground, sinking into it (xà cừ / si on Hà Nội pavements)."""
    for k in range(count):
        a = 2 * math.pi * (k + rng.uniform(-0.3, 0.3)) / count
        L = r0 * lenk * rng.uniform(0.55, 1.2) * 0.75      # 2026-12-29: shorter, blunt roots (were spiky claws); applies at the next treegen run
        n = 7; pts = []; rads = []
        wob = rng.uniform(-0.25, 0.25)
        for i in range(n + 1):
            t = i / n
            aa = a + wob * t + 0.12 * math.sin(t * 5 + k)
            rr = r0 * 0.55 + L * t
            pts.append(np.array([rr * math.cos(aa), r0 * 0.42 * (1 - t) ** 1.6 + 0.02 - 0.07 * t ** 2, rr * math.sin(aa)]))
            rads.append(r0 * 0.3 * (1 - t) ** 0.8 + 0.05)
        T.bark.tube(pts, rads, 5, col=0.82, uvr=0.7, windk=0.0)


def crown_ao(T, arrs):
    """2026-12-24: per-vertex sky visibility through the crown. Leaf card area is splatted into a grid (AO_CELL), then 16 rays
    (upper hemisphere + a little below the horizon, weighted toward the sky) march through it: vis = weighted mean of exp(-optical depth)."""
    nb, nl = arrs
    if len(nl[0]) < 4:
        return None
    LP = nl[0].reshape(-1, 4, 3).astype(float)
    ctr = LP.mean(1); area = np.linalg.norm(np.cross(LP[:, 1] - LP[:, 0], LP[:, 3] - LP[:, 0]), axis=1)
    allp = np.concatenate([nb[0], nl[0]]).astype(float)
    lo = allp.min(0) - 2 * AO_CELL; dims = np.ceil((allp.max(0) + 2 * AO_CELL - lo) / AO_CELL).astype(int) + 1
    dens = np.zeros(dims)
    ci = np.clip(((ctr - lo) / AO_CELL).astype(int), 0, dims - 1)
    np.add.at(dens, (ci[:, 0], ci[:, 1], ci[:, 2]), area)
    sig = AO_K * dens / AO_CELL ** 3 * AO_CELL  # optical depth per step of one cell
    K = 16; dirs = []; wts = []
    for k in range(K):
        y = 1.0 - (k + 0.5) / K * 1.12; r = math.sqrt(max(0.0, 1 - y * y)); a = k * 2.399963
        dirs.append((r * math.cos(a), y, r * math.sin(a))); wts.append(max(0.08, y + 0.35))
    wts = np.array(wts) / sum(wts)
    nsteps = int(np.ceil(np.linalg.norm(dims) * 1.0))
    out = []
    for P in (nb[0], nl[0]):
        P = P.astype(float); vis = np.zeros(len(P))
        for d, w in zip(dirs, wts):
            d = np.array(d); tau = np.zeros(len(P)); alive = np.ones(len(P), bool)
            for s in range(nsteps):
                q = P + d * (0.6 + s) * AO_CELL
                g = ((q - lo) / AO_CELL).astype(int)
                inside = np.all((g >= 0) & (g < dims), axis=1)
                alive &= inside
                if not alive.any():
                    break
                gi = g[alive]
                tau[alive] += sig[gi[:, 0], gi[:, 1], gi[:, 2]]
                if d[1] < 0:
                    tau[alive & (q[:, 1] < 0)] += 3.0  # ground blocks rays below the horizon
            vis += w * np.exp(-tau)
        out.append(vis)
    return out


# ---------------------------------------------------------------- species
def S(name, latin, bark, **kw):
    return dict(name=name, latin=latin, bark=bark, **kw)


def build_lieu(rng, v):
    H = [10.0, 11.5, 8.5][v]; Rc = [5.8, 6.4, 5.0][v]
    T = Tree(rng, H); T.cx = 0.0; T.Rc = Rc; T.crown_c = np.array([0.6, H * 0.62, 0]); T.crown_r = np.array([Rc, H * 0.42, Rc])
    lean = [0.9, 1.4, 0.4][v]; th = [3.1, 3.5, 2.7][v]
    tp = trunk_path(rng, th, lean, 0.05)
    T.bark.tube(tp, [0.34 * (1 - 0.25 * i / 10) for i in range(11)], 10, flute=(4, 0.12), windk=0.2)
    top = tp[-1]
    P = dict(seg=0.7, tiles=[("lieu_clump", 1.2, 1.2, 1)], clusters=3, cards=2, spread=0.55, leaf_t0=0.5, leaf_tint=1.0, strand_lv=1)
    levels = [dict(n=(3, 3), ang=(0.5, 0.9), len=0.6, rad=0.55, trop=0.35, t=(0.2, 0.95), sides=6, wob=0.1),
              dict(n=4, ang=(0.5, 1.0), len=0.6, rad=0.5, trop=-0.35, sides=5, t=(0.2, 0.95)),
              dict(n=3, ang=(0.4, 0.9), len=0.6, rad=0.5, trop=-0.7, sides=4, t=(0.3, 0.95), tip=0.4)]
    for k in range(6):
        d = tilt(Y * 0.9 + np.array([lean, 0, 0]) * 0.1, rng.uniform(0.55, 0.95), T.golden())
        limb(T, rng, top - Y * rng.uniform(0, 0.4), d, Rc * 1.25, 0.23, 0, levels, P)
    leafify(T, rng, P)
    strands(T, rng, P, 240, "lieu_strand", 0.45, (1.6, 4.4), ground_clear=0.9, flutter=0.25, trunk=tp, keep=(3.2, th + 0.6), ragged=2.2)
    return T, 0.34


def build_locvung(rng, v):
    H = [7.5, 8.5][v]; Rc = [4.6, 5.2][v]
    T = Tree(rng, H); T.cx = 0.0; T.Rc = Rc; T.crown_c = np.array([1.8, H * 0.65, 0]); T.crown_r = np.array([Rc, H * 0.36, Rc])
    lean = [2.2, 2.8][v]
    tp = trunk_path(rng, 2.6, lean, 0.12, 8)
    T.bark.tube(tp, [0.30 * (1 - 0.3 * i / 8) for i in range(9)], 9, flute=(3, 0.1), windk=0.2)
    top = tp[-1]
    P = dict(seg=0.7, tiles=[("locvung_clump", 1.15, 1.15, 1)], clusters=3, cards=3, spread=0.5, leaf_t0=0.45, strand_lv=2, leaf_tint=1.0)
    levels = [dict(n=(4, 5), ang=(0.35, 0.8), len=0.7, rad=0.55, trop=0.15, t=(0.1, 0.9), sides=6),
              dict(n=4, ang=(0.5, 1.0), len=0.55, rad=0.5, trop=0.05, sides=5),
              dict(n=3, ang=(0.5, 1.0), len=0.55, rad=0.5, trop=-0.1, sides=4, tip=0.4)]
    for k in range(5):
        d = tilt(nrm(Y * 0.7 + np.array([1, 0, 0]) * 0.5), rng.uniform(0.3, 0.9), T.golden())
        limb(T, rng, top - Y * rng.uniform(0, 0.5), d, Rc * 1.2, 0.17, 0, levels, P)
    leafify(T, rng, P)
    if v == 1:
        strands(T, rng, P, 70, "locvung_flower", 0.55, (0.9, 1.5), ground_clear=1.6, flutter=0.35)
    return T, 0.30


def build_si(rng, v):
    H = [18.0, 14.5, 21.0][v]; Rc = [10.0, 8.0, 11.5][v]
    T = Tree(rng, H); T.cx = 0.0; T.Rc = Rc; T.crown_c = np.array([0, H * 0.68, 0]); T.crown_r = np.array([Rc, H * 0.3, Rc])
    th = [4.2, 3.2, 5.0][v]; r0 = [0.78, 0.6, 0.95][v]
    tp = trunk_path(rng, th, 0.5, 0.1, 10)
    T.bark.tube(tp, [r0 * (1 - 0.3 * (i / 10)) for i in range(11)], 12, flute=(6, 0.22), uvr=1.2, windk=0.1)
    top = tp[-1]
    P = dict(seg=1.0, tiles=[("si_clump", 1.3, 1.3, 1)], clusters=3, cards=4, spread=0.7, leaf_t0=0.4, leaf_tint=0.95, strand_lv=1, bark_col=0.95)
    levels = [dict(n=(7, 8), ang=(0.9, 1.45), len=0.75, rad=0.5, trop=0.12, t=(0.05, 0.9), sides=8, windk=0.5),
              dict(n=5, ang=(0.6, 1.2), len=0.55, rad=0.5, trop=0.05, sides=5, windk=0.7),
              dict(n=3, ang=(0.5, 1.1), len=0.55, rad=0.5, trop=-0.05, sides=4, tip=0.4)]
    for k in range(8):
        d = tilt(Y, rng.uniform(0.8, 1.35), T.golden())
        limb(T, rng, top - Y * rng.uniform(0, 1.2), d, Rc * 1.15, r0 * 0.5, 0, levels, P)
    leafify(T, rng, P)
    roots(T, rng, [26, 20, 30][v], [6, 4, 8][v], r0)
    strands(T, rng, P, [70, 50, 80][v], "si_root", 0.9, (2.5, 7.0), ground_clear=0.6, flutter=0.2)
    return T, r0


def build_sau(rng, v):
    H = [19.0, 16.0][v]; Rc = [5.2, 4.5][v]
    T = Tree(rng, H); T.cx = 0.0; T.Rc = Rc; T.crown_c = np.array([0, H * 0.67, 0]); T.crown_r = np.array([Rc, H * 0.3, Rc])
    th = H * 0.62
    tp = trunk_path(rng, th, 0.3, 0.05, 12)
    T.bark.tube(tp, [0.36 * (1 - 0.35 * i / 12) for i in range(13)], 9, flute=(5, 0.07), windk=0.3)
    P = dict(seg=0.9, tiles=[("sau_leaf", 1.5, 1.5, 1)], clusters=3, cards=3, spread=0.55, leaf_t0=0.35, strand_lv=9)
    levels = [dict(n=(2, 3), ang=(0.35, 0.8), len=0.75, rad=0.5, trop=0.15, t=(0.1, 1.0), sides=6),
              dict(n=4, ang=(0.5, 1.0), len=0.5, rad=0.5, trop=0.05, sides=5, tip=0.4)]
    n1 = 13
    for k in range(n1):
        t = 0.25 + 0.75 * k / n1
        base = tp[int(t * 12)]
        prof = max(0.25, math.sin(math.pi * min(1, 0.15 + 0.85 * (k / n1))) )
        d = tilt(Y, 0.45 + 0.5 * (1 - t) + rng.uniform(0, 0.3), T.golden())
        limb(T, rng, base, d, Rc * 1.2 * (0.45 + 0.7 * prof), 0.1, 0, levels, P)
    # leader leaf cluster at the top
    T.pts_end.append(([tp[-1] + Y * 0.3, tp[-1] + Y * 1.2], Y))
    leafify(T, rng, P)
    return T, 0.36


def build_xacu(rng, v):
    H = [21.0, 17.5][v]; Rc = [9.5, 8.0][v]
    T = Tree(rng, H); T.cx = 0.0; T.Rc = Rc; T.crown_c = np.array([0, H * 0.7, 0]); T.crown_r = np.array([Rc, H * 0.27, Rc])
    th = H * 0.35
    tp = trunk_path(rng, th, 0.2, 0.05, 10)
    T.bark.tube(tp, [0.58 * (1 - 0.25 * i / 10) for i in range(11)], 12, flute=(5, 0.14), uvr=1.1, windk=0.1)
    top = tp[-1]
    P = dict(seg=1.0, tiles=[("xacu_leaf", 1.6, 1.6, 1)], clusters=3, cards=4, spread=0.65, leaf_t0=0.4, strand_lv=9)
    levels = [dict(n=(5, 6), ang=(0.4, 1.0), len=0.8, rad=0.55, trop=0.2, t=(0.0, 0.8), sides=8, windk=0.5),
              dict(n=5, ang=(0.5, 1.1), len=0.55, rad=0.5, trop=0.05, sides=5),
              dict(n=3, ang=(0.5, 1.1), len=0.5, rad=0.5, trop=0.0, sides=4, tip=0.4)]
    for k in range(6):
        d = tilt(Y, rng.uniform(0.35, 0.85), T.golden())
        limb(T, rng, top - Y * rng.uniform(0, 1.6), d, Rc * 1.3, 0.3, 0, levels, P)
    d = tilt(Y, 0.1, 0.0)
    limb(T, rng, top, d, H * 0.25, 0.28, 0, levels, P)
    leafify(T, rng, P)
    return T, 0.58


def build_phuong(rng, v):
    H = [10.0, 9.0][v]; Rc = [7.8, 7.0][v]
    T = Tree(rng, H); T.cx = 0.0; T.Rc = Rc; T.crown_c = np.array([0, H * 0.8, 0]); T.crown_r = np.array([Rc, H * 0.2, Rc])
    th = [3.2, 2.8][v]
    tp = trunk_path(rng, th, 0.3, 0.08, 8)
    T.bark.tube(tp, [0.4 * (1 - 0.3 * i / 8) for i in range(9)], 10, flute=(4, 0.1), windk=0.2)
    top = tp[-1]
    P = dict(seg=0.8, tiles=[("phuong_leaf", 1.8, 1.8, 1), ("phuong_leaf2", 1.8, 1.8, 1)], clusters=4, cards=3, spread=0.6, leaf_t0=0.3, horizontal=0.9, strand_lv=9)
    levels = [dict(n=(4, 4), ang=(0.9, 1.25), len=0.8, rad=0.55, trop=0.18, t=(0.0, 0.8), sides=7, windk=0.5),
              dict(n=5, ang=(0.6, 1.2), len=0.5, rad=0.5, trop=-0.05, sides=5),
              dict(n=3, ang=(0.5, 1.2), len=0.5, rad=0.5, trop=-0.1, sides=4, tip=0.4)]
    for k in range(5):
        d = tilt(Y, rng.uniform(0.85, 1.3), T.golden())
        limb(T, rng, top - Y * rng.uniform(0, 0.8), d, Rc * 1.3, 0.2, 0, levels, P)
    leafify(T, rng, P)
    if v == 1:  # in bloom: red clusters on top of the crown
        for _ in range(150):
            a = rng.uniform(0, 6.28); r = Rc * math.sqrt(rng.random()) * 0.95
            c = np.array([math.cos(a) * r, H * 0.78 + rng.uniform(0.0, 1.8) * (1 - r / Rc * 0.6), math.sin(a) * r])
            nc = nrm(Y + rng.normal(0, 0.4, 3)); u, w = perp(nc)
            T.leaf.card(c, u, w, 0.5, 0.5, TX.tile_uv("phuong_flower"), (1.0,) * 3, nrm(Y * 0.7 + nc * 0.3), flutter=0.8, phase=rng.random())
    return T, 0.40


def build_bang(rng, v):
    H = [12.5, 10.5][v]; Rc = [5.8, 5.0][v]
    T = Tree(rng, H); T.cx = 0.0; T.Rc = Rc; T.crown_c = np.array([0, H * 0.62, 0]); T.crown_r = np.array([Rc, H * 0.35, Rc])
    th = H * 0.85
    tp = trunk_path(rng, th, 0.15, 0.04, 12)
    T.bark.tube(tp, [0.34 * (1 - 0.7 * i / 12) for i in range(13)], 9, flute=(4, 0.08), windk=0.2)
    P = dict(seg=0.8, tiles=[("bang_leaf", 1.9, 1.9, 1)], clusters=3, cards=3, spread=0.5, leaf_t0=0.5, horizontal=0.8, strand_lv=9)
    levels = [dict(n=(3, 4), ang=(0.6, 1.0), len=0.55, rad=0.5, trop=0.05, sides=5, t=(0.3, 0.95)),
              dict(n=2, ang=(0.5, 1.0), len=0.5, rad=0.5, trop=0.0, sides=4, tip=0.4)]
    tiers = [3.4 / 12.5 * H + i * (H * 0.62 - 3.4 / 12.5 * H) / 3 for i in range(4)]
    for ti, hy in enumerate(tiers):
        base = tp[min(12, int(hy / th * 12))]
        L = Rc * 1.15 * (1 - 0.18 * ti)
        for k in range(5):
            d = tilt(Y, 1.45 + rng.normal(0, 0.1), T.golden() + ti * 0.9)
            limb(T, rng, base + (0, rng.uniform(-0.15, 0.15), 0), d, L * rng.uniform(0.8, 1.1), 0.1 * (1 - 0.15 * ti), 0, levels, P)
    T.pts_end.append(([tp[-1] - Y * 0.5, tp[-1] + Y * 0.3], Y))
    leafify(T, rng, P)
    return T, 0.34


def build_sua(rng, v):
    H = [14.0, 11.5][v]; Rc = [3.9, 3.4][v]
    T = Tree(rng, H); T.cx = 0.0; T.Rc = Rc; T.crown_c = np.array([0, H * 0.68, 0]); T.crown_r = np.array([Rc, H * 0.3, Rc])
    th = H * 0.5
    tp = trunk_path(rng, th, 0.4, 0.06, 10)
    T.bark.tube(tp, [0.27 * (1 - 0.4 * i / 10) for i in range(11)], 8, flute=(3, 0.06), windk=0.3)
    P = dict(seg=0.8, tiles=[("sua_leaf", 1.4, 1.4, 1)], clusters=3, cards=2, spread=0.5, leaf_t0=0.3, leaf_tint=1.05, strand_lv=9)
    levels = [dict(n=(2, 3), ang=(0.35, 0.8), len=0.8, rad=0.5, trop=0.1, t=(0.2, 1.0), sides=6),
              dict(n=4, ang=(0.5, 1.0), len=0.5, rad=0.5, trop=-0.2, sides=4, tip=0.4)]
    for k in range(10):
        t = 0.2 + 0.8 * k / 10
        base = tp[int(t * 10)]
        d = tilt(Y, 0.5 + 0.5 * (1 - t) + rng.uniform(0, 0.3), T.golden())
        limb(T, rng, base, d, Rc * 1.3 * (0.5 + 0.7 * math.sin(math.pi * (0.2 + 0.7 * k / 10))), 0.07, 0, levels, P)
    T.pts_end.append(([tp[-1], tp[-1] + Y * 1.0], Y))
    leafify(T, rng, P)
    return T, 0.27


def build_banglang(rng, v):
    H = [9.0, 8.0][v]; Rc = [4.6, 4.2][v]
    T = Tree(rng, H); T.cx = 0.0; T.Rc = Rc; T.crown_c = np.array([0, H * 0.66, 0]); T.crown_r = np.array([Rc, H * 0.32, Rc])
    th = 2.8
    stems = 2 if v == 1 else 1
    P = dict(seg=0.7, tiles=[("banglang_clump", 1.4, 1.4, 1)], clusters=3, cards=3, spread=0.5, leaf_t0=0.4, strand_lv=9)
    levels = [dict(n=(3, 4), ang=(0.4, 0.9), len=0.8, rad=0.55, trop=0.2, t=(0.1, 0.9), sides=6),
              dict(n=4, ang=(0.5, 1.0), len=0.55, rad=0.5, trop=0.05, sides=5),
              dict(n=3, ang=(0.5, 1.0), len=0.5, rad=0.5, trop=0.0, sides=4, tip=0.4)]
    for s in range(stems):
        off = np.array([0.18 * s, 0, 0.1 * s])
        tp = [p + off + Y * 0 + np.array([0.25 * s * (i / 8), 0, 0]) for i, p in enumerate(trunk_path(rng, th, 0.3 + 0.3 * s, 0.05, 8))]
        T.bark.tube(tp, [(0.22 if stems > 1 else 0.28) * (1 - 0.3 * i / 8) for i in range(9)], 8, flute=(3, 0.05), windk=0.2)
        for k in range(4):
            d = tilt(Y, rng.uniform(0.35, 0.9), T.golden())
            limb(T, rng, tp[-1] - Y * rng.uniform(0, 0.4), d, Rc * 1.2, 0.12, 0, levels, P)
    leafify(T, rng, P)
    if v == 1:  # flowering: pink-purple panicles at the canopy surface
        for _ in range(110):
            a = rng.uniform(0, 6.28); b = rng.uniform(0.1, 1.2); r = Rc * 0.95
            c = T.crown_c + np.array([math.cos(a) * math.cos(b) * r, math.sin(b) * T.crown_r[1] * 0.95, math.sin(a) * math.cos(b) * r])
            nc = nrm((c - T.crown_c) / T.crown_r); u, w = perp(nc)
            T.leaf.card(c, u, Y if abs(nc[1]) < 0.9 else w, 0.38, 0.5, TX.tile_uv("banglang_flower"), (1.0,) * 3, nc, flutter=0.5, phase=rng.random())
    return T, 0.28


SPECIES = [
    S("lieu", "Salix babylonica", "Bark001", builder=build_lieu, nv=3, albedo=(0.115, 0.095, 0.077), vn="Liễu rủ"),
    S("locvung", "Barringtonia acutangula", "Bark002", builder=build_locvung, nv=2, albedo=(0.136, 0.102, 0.076), vn="Lộc vừng"),
    S("si", "Ficus microcarpa / F. virens", "Bark011", builder=build_si, nv=3, albedo=(0.162, 0.140, 0.119), vn="Si, đa"),
    S("sau", "Dracontomelon duperreanum", "Bark004", builder=build_sau, nv=2, albedo=(0.145, 0.119, 0.098), vn="Sấu"),
    S("xacu", "Khaya senegalensis", "Bark006", builder=build_xacu, nv=2, albedo=(0.136, 0.115, 0.093), vn="Xà cừ"),
    S("phuong", "Delonix regia", "Bark003", builder=build_phuong, nv=2, albedo=(0.145, 0.115, 0.085), vn="Phượng vĩ"),
    S("bang", "Terminalia catappa", "Bark012", builder=build_bang, nv=2, albedo=(0.128, 0.098, 0.072), vn="Bàng"),
    S("sua", "Dalbergia tonkinensis", "Bark007", builder=build_sua, nv=2, albedo=(0.170, 0.136, 0.102), vn="Sưa"),
    S("banglang", "Lagerstroemia speciosa", "Bark009", builder=build_banglang, nv=2, albedo=(0.204, 0.162, 0.128), vn="Bằng lăng"),
]


# ---------------------------------------------------------------- glTF binary writer
def write_glb(path, nodes, materials):
    """nodes: [(name, [(prim_name, mesh_arrays, material_name)])]. Custom attribute _WIND; quantised normals/uv/colour to keep size down."""
    blob = bytearray(); views = []; accs = []

    def add_view(data, stride=None, target=None):
        while len(blob) % 4:
            blob.append(0)
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(data), **({"byteStride": stride} if stride else {}), **({"target": target} if target else {})})
        blob.extend(data)
        return len(views) - 1

    def add_acc(view, ctype, count, typ, norm=False, mn=None, mx=None):
        a = {"bufferView": view, "componentType": ctype, "count": count, "type": typ}
        if norm: a["normalized"] = True
        if mn is not None: a["min"] = mn; a["max"] = mx
        accs.append(a); return len(accs) - 1

    meshes, gnodes = [], []
    for name, prims in nodes:
        jp = []
        for pname, (P, N, UV, C, W, I), mat in prims:
            n = len(P)
            vP = add_view(P.astype("<f4").tobytes(), 12, 34962)
            nb = np.zeros((n, 4), np.int8); nb[:, :3] = np.round(N * 127).astype(np.int8)
            vN = add_view(nb.tobytes(), 4, 34962)
            if UV.max() <= 1.0 and UV.min() >= 0.0:
                ub = np.round(UV * 65535).astype("<u2"); vU = add_view(ub.tobytes(), 4, 34962); uacc = add_acc(vU, 5123, n, "VEC2", True)
            else:
                vU = add_view(UV.astype("<f4").tobytes(), 8, 34962); uacc = add_acc(vU, 5126, n, "VEC2")
            cb = np.zeros((n, 4), np.uint8); cb[:, :3] = np.clip(C * 200, 0, 255).astype(np.uint8); cb[:, 3] = 255  # 200 = 1.0, so AO tint can exceed 1
            vC = add_view(cb.tobytes(), 4, 34962)
            wb = np.clip(W * 255, 0, 255).astype(np.uint8)
            vW = add_view(wb.tobytes(), 4, 34962)
            ib = I.astype("<u2") if n < 65535 else I.astype("<u4")
            vI = add_view(ib.tobytes(), None, 34963)
            attrs = {"POSITION": add_acc(vP, 5126, n, "VEC3", False, P.min(0).tolist(), P.max(0).tolist()),
                     "NORMAL": add_acc(vN, 5120, n, "VEC3", True), "TEXCOORD_0": uacc,
                     "COLOR_0": add_acc(vC, 5121, n, "VEC4", True), "_WIND": add_acc(vW, 5121, n, "VEC4", True)}
            jp.append({"attributes": attrs, "indices": add_acc(vI, 5123 if n < 65535 else 5125, len(I), "SCALAR"), "material": materials.index(pname.rsplit("_", 1)[1] if False else mat), "extras": {"name": pname}})
        meshes.append({"name": name, "primitives": jp})
        gnodes.append({"name": name, "mesh": len(meshes) - 1})
    js = {"asset": {"version": "2.0", "generator": "hoguom3d treegen"}, "scene": 0, "scenes": [{"nodes": list(range(len(gnodes)))}], "nodes": gnodes, "meshes": meshes,
          "materials": [{"name": m, "doubleSided": True, **({"alphaMode": "MASK", "alphaCutoff": 0.4} if m == "M_leaf" else {})} for m in materials],
          "accessors": accs, "bufferViews": views, "buffers": [{"byteLength": len(blob)}]}
    jb = json.dumps(js, separators=(",", ":")).encode()
    jb += b" " * (-len(jb) % 4)
    while len(blob) % 4:
        blob.append(0)
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(jb) + 8 + len(blob)))
        f.write(struct.pack("<II", len(jb), 0x4E4F534A)); f.write(jb)
        f.write(struct.pack("<II", len(blob), 0x004E4942)); f.write(bytes(blob))
    os.replace(tmp, path)


def prep_bark(bid, out_stem):
    for kind, suf in (("diff", ""), ("nor", "_n")):
        src = os.path.join(BARK_RAW, bid, kind + ".jpg")
        dst = os.path.join(OUT, out_stem + suf + ".jpg")
        Image.open(src).convert("RGB").resize((512, 512), Image.LANCZOS).save(dst, quality=84)


def main():
    t0 = time.time()
    os.makedirs(OUT, exist_ok=True)
    only = [a for a in sys.argv[1:] if not a.startswith("--")]
    atlas, natlas = TX.draw_all()  # 2026-12-24: photo leaf clusters + tangent-space normal atlas (loaded at Cao/Tối đa only)
    # 2026-12-24: WebP (browser image loader = same TextureLoader path): lossy colour + lossless alpha, exact = keep colour under alpha 0
    hi = atlas.size[0] > 2048  # 2026-12-25 (TREEGEN_T=1024): full-res atlas as leaf_atlas_hi.webp (Cao/Tối đa), 2048 copy for Thấp
    if hi:
        atlas.save(os.path.join(OUT, "leaf_atlas_hi.webp"), quality=90, alpha_quality=100, method=6, exact=True)
        atlas = atlas.resize((2048, 2048), Image.LANCZOS)
    atlas.save(os.path.join(OUT, "leaf_atlas.webp"), quality=90, alpha_quality=100, method=6, exact=True)
    natlas.save(os.path.join(OUT, "leaf_atlas_n.webp"), quality=88, method=6)  # normal atlas: Cao/Tối đa only, so full res
    for old in ("leaf_atlas.png", "leaf_atlas_n.jpg"):  # replaced by the .webp pair
        if os.path.exists(os.path.join(OUT, old)):
            os.remove(os.path.join(OUT, old))
    nodes, lib = [], {"version": 2, "atlas": "trees/leaf_atlas.webp", "atlasN": "trees/leaf_atlas_n.webp", "species": []}
    if hi:
        lib["atlasHi"] = "trees/leaf_atlas_hi.webp"
    for si, sp in enumerate(SPECIES):
        if only and sp["name"] not in only and sp["bark"] not in only:
            pass
        prep_bark(sp["bark"], "bark_" + sp["name"])
        # bark colour: the shader/bake multiply albedo (sRGB texture, linear mean) by tint * 1.275; solve tint so the lit bark lands on the species' grey-brown
        tex = np.asarray(Image.open(os.path.join(OUT, "bark_%s.jpg" % sp["name"])).convert("RGB"), float) / 255.0
        lin = np.where(tex <= 0.04045, tex / 12.92, ((tex + 0.055) / 1.055) ** 2.4).reshape(-1, 3).mean(0)
        sp["tint"] = tuple(np.clip(np.array(sp["albedo"]) / lin / 1.275, 0.2, 2.2))
        ent = {"id": sp["name"], "vn": sp["vn"], "latin": sp["latin"], "bark": "trees/bark_%s.jpg" % sp["name"], "barkN": "trees/bark_%s_n.jpg" % sp["name"],
               "tint": [round(float(c), 3) for c in sp["tint"]], "variants": []}
        for v in range(sp["nv"]):
            rng = np.random.default_rng(1000 * (si + 1) + v)
            rb = np.random.default_rng(7000 + 1000 * (si + 1) + v)  # own stream: the crown/branches stay as before
            fl, bump, nroot, lenk = BASE.get(sp["name"], (0.0, 0.0, 0, 0.0))
            STYLE.clear(); STYLE.update(flare=fl, bump=bump, phase=tuple(rb.uniform(0, 6.28, 3)))
            T, trunk_r = sp["builder"](rng, v)
            STYLE.clear()
            if nroot:
                surface_roots(T, rb, trunk_r, nroot, lenk)
            nb, nl = T.bark.arrays(), T.leaf.arrays()
            vis = crown_ao(T, (nb, nl))
            if vis is not None:
                # contrast from the rays, overall level pinned (median) to the old radial AO so dense crowns (si) do not go dark
                mb = 0.55 + 0.5 * np.sqrt(vis[0]); mb = np.clip(mb * 0.85 / np.median(mb), 0.4, 1.1)
                ml = 0.5 + 0.72 * np.sqrt(vis[1]); ml = np.clip(ml * 0.92 / np.median(ml), 0.42, 1.18)
                nb[3][:] *= mb[:, None]
                nl[3][:] *= ml[:, None]
                print("  ao leaf p10/p50/p90 %.2f/%.2f/%.2f bark p50 %.2f" % (*np.percentile(vis[1], [10, 50, 90]), np.median(vis[0])), flush=True)
            allp = np.concatenate([nb[0], nl[0]])
            node = "%s_v%d" % (sp["name"], v)
            nodes.append((node, [(node + "_bark", nb, "M_bark_" + sp["name"]), (node + "_leaf", nl, "M_leaf")]))
            hor = np.linalg.norm(allp[:, [0, 2]], axis=1)
            ent["variants"].append({"node": node, "H": round(float(allp[:, 1].max()), 2), "R": round(float(np.percentile(hor, 99.5)), 2),
                                    "minY": round(float(allp[:, 1].min()), 2), "bbox": [round(float(x), 2) for x in list(allp.min(0)) + list(allp.max(0))],
                                    "trunkR": round(trunk_r, 2), "trunkH": round(float(T.crown_c[1] - T.crown_r[1]), 2),
                                    "tris": int(len(nb[5]) // 3 + len(nl[5]) // 3), "cards": int(len(nl[0]) // 4)})
            print(node, ent["variants"][-1], flush=True)
        lib["species"].append(ent)
    mats = ["M_leaf"] + ["M_bark_" + sp["name"] for sp in SPECIES]
    write_glb(os.path.join(ASSETS, "trees_models.glb"), nodes, mats)
    _lp = os.path.join(OUT, "lib.json")
    with open(_lp + ".tmp", "w", encoding="utf8", newline="\n") as _f:    # LF on every OS: manifest sizes must match the repo
        json.dump(lib, _f, ensure_ascii=False, indent=1)
    os.replace(_lp + ".tmp", _lp)
    print("done %.1fs, glb %.2f MB" % (time.time() - t0, os.path.getsize(os.path.join(ASSETS, "trees_models.glb")) / 1e6))


if __name__ == "__main__":
    main()
