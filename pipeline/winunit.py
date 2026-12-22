"""TRUE 3D window units for near_detail.glb (D24 round 2): geometry gives the depth, the photo atlas only gives the "skin".

Every part is material `facadeAtlas` (glTF M_facadeAtlas, atlas bound by the web; uv0 = atlas uv, origin top-left like meta.json) and samples either a
material swatch (painted wood, weathered iron, plaster, interior; meta.json "swatches") or, for simplified shutters, a whole cell crop.
Unit (wall frame: u along the wall, w outward, v up), real sizes:
  - surround: a thickened wall reveal (plaster) projecting `dep` 14-22 cm, reveals on 3 sides, sill with drip edge (the glass sits 3.5 cm off the wall, so the
    visible recess is 11-19 cm); the wall mesh itself is not cut (city.glb)
  - sash frame 5-7 cm thick (+ mullion/transom on tube windows), glass/interior plane set back inside it
  - louvred shutter leaves (cua chop): real slanted slats 2-3 cm thick, ~6/m (full detail) or ONE slab with the slat photo (mid detail); closed / ajar / open flat
  - iron grille: square bars 1.6 cm (straight / grid / diamond), tube windows without a cage
lod 0 = full (floors near the ground), lod 1 = mid (single slab shutters, no outer sides / bars), lod 2 = lean (no top reveal / sill front, slab replaces the interior quad; side walls and upper front floors).
"""
import json, math, os, random
from prim import col4, shade
import bh5 as BH5

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
META = os.path.join(ROOT, "web", "assets", "facade_atlas", "meta.json")
FALLBACK = {"window_modern": "window_tube", "window_french": "window_tube", "shopfront": "door", "door": "shopfront", "window_tube": "window_french"}
_CELLS, _SW = {}, {}
STATS = {}                      # (style, lod) -> [units, triangles]
SLATS_PER_M = 5.0 if BH5.ON else 6.0               # louvre pitch at full detail (~6-10 per metre asked; lower end keeps near_detail inside its size budget)
G = 0.035                       # glass plane: just outside the solid wall mesh
PAL = {"green": ("paint_green", "louvre_teal"), "teal": ("paint_teal", "louvre_teal"), "brown": ("paint_brown", "louvre_wood"),
       "red": ("paint_red", "louvre_red"), "dark": ("louvre_dark", "louvre_dark")}
SLAB_TUBE = ("wt014b", "wt018v", "wt028a", "wt028b", "wt021a", "wt035")        # (old D24 list, kept for tools; slabs now use slab_cell())
EXCL_FALLBACK = ("sf014", "sf018", "sf068a", "sf069a", "sf069b")   # used only if meta.json has no "exclude" (single source: meta.exclude, written by pack_atlas)
SLAB_TYPE = {"tube": "window_tube", "french": "window_french", "modern": "window_modern"}


def _load():
    if not _CELLS and os.path.exists(META):
        m = json.load(open(META, encoding="utf8"))
        excl = set(m.get("exclude", EXCL_FALLBACK))     # lettering cells: never picked
        for c in m["cells"]:
            if c["id"] in excl:
                continue
            u0, v0, u1, v1 = c["u0"], c["v0"], c["u1"], c["v1"]
            gr = c.get("glass_rect") or [0.0, 0.0, 1.0, 1.0]
            g = dict(id=c["id"], type=c["type"], lit=bool(c.get("lit")), whole=(u0, v0, u1, v1),
                     rect=(u0 + (u1 - u0) * gr[0], v0 + (v1 - v0) * gr[1], u0 + (u1 - u0) * gr[2], v0 + (v1 - v0) * gr[3]))
            g["aspect"] = c["aspect"]
            g["g"] = c["aspect"] * (gr[2] - gr[0]) / max(gr[3] - gr[1], 1e-3)
            _CELLS.setdefault(c["type"], []).append(g)
        for s in m.get("swatches", []):
            _SW[s["id"]] = s


def cells():
    _load()
    return _CELLS


def sw(i):
    _load()
    return _SW.get(i) or next(iter(_SW.values()))


def cell_by_id(i):
    for lst in cells().values():
        for c in lst:
            if c["id"] == i:
                return c
    return None


def pick(typ, w, h, rng, lit=False):
    """(kept for tools) closest-shaped atlas cell of a type."""
    cs = cells()
    t = typ
    while not cs.get(t) and t in FALLBACK:
        t = FALLBACK[t]
    lst = cs.get(t) or []
    if not lst:
        return None
    lst = sorted(lst, key=lambda c: abs(math.log(c["g"] * h / w)))[:4]
    return lst[rng.randrange(len(lst))]


def slab_cell(style, w, h, rng):
    """D25 round 3: atlas cell for a single-slab window (any cell of the style's own type: window_tube 24 / window_french 24 / window_modern 8): one of
    the 4 whose photo shape is closest to the opening w x h (random among them), so nothing is stretched much."""
    lst = cells().get(SLAB_TYPE.get(style, "window_tube")) or cells().get("window_tube") or []
    lst = sorted(lst, key=lambda c: abs(math.log(max(c["aspect"], 0.05) * h / w)))[:4]
    return lst[rng.randrange(len(lst))] if lst else None


def balcony_cell(w, rng):
    """balcony photo (cells of type balcony, aspect <= 2.7) used as a Juliet-railing panel on a French window, or None."""
    lst = [c for c in cells().get("balcony", []) if 1.3 <= c["aspect"] <= 2.7]
    return lst[rng.randrange(len(lst))] if lst else None


# ---------------------------------------------------------------- primitives
CQ = 8                          # vertex-colour step (of 255)


def snapc(c):
    """vertex colour -> 4-channel, channels snapped to CQ steps (fewer distinct values = smaller Draco colour stream; <= 3 % banding)"""
    c = col4(c)
    return tuple(min(255, int(round(x / CQ)) * CQ) if CQ > 1 else x for x in c[:3]) + (c[3],)


class B:
    """Builder bound to a soup, a wall frame and an rng; counts triangles."""
    def __init__(self, N, f, rng):
        self.N, self.f, self.rng = N, f, rng
        self.ox, self.oy = rng.random(), rng.random()          # one swatch offset per window: equal-size quads get identical uv (cheap in Draco)
        self.tf = None                                         # BH5 per-window offset + tilt (set by unit): (cos, sin, cu, cv, du, dv)

    def suv(self, s, a, b):
        """uv (Blender, v up) of a random sub-rect of swatch s that covers an a x b m quad at the swatch's own scale (stretched if larger)."""
        wm = s["m"]; hm = wm * (s["v1"] - s["v0"]) / (s["u1"] - s["u0"])
        fx, fy = min(1.0, round(a / 0.04) * 0.04 / wm), min(1.0, round(b / 0.04) * 0.04 / hm)       # sizes in 4 cm steps -> few distinct rects
        ox, oy = self.ox * (1 - fx), self.oy * (1 - fy)
        ua = s["u0"] + (s["u1"] - s["u0"]) * ox; ub = ua + (s["u1"] - s["u0"]) * fx
        va = s["v0"] + (s["v1"] - s["v0"]) * oy; vb = va + (s["v1"] - s["v0"]) * fy
        return [(ua, 1 - vb), (ub, 1 - vb), (ub, 1 - va), (ua, 1 - va)]

    def Q(self, s, pts, hint, col, whole=None):
        """Quad p0-p1-p2-p3 given as (u, w, v); p0->p1 is the 'width', p1->p2 the 'height' for the swatch uv. whole = (u0,v0,u1,v1) meta rect: map it fully."""
        f = self.f
        tf = self.tf
        if tf is not None:
            ca, sa, cu, cv, du, dv = tf
            pts = [(cu + (p[0] - cu) * ca - (p[2] - cv) * sa + du, p[1], cv + (p[0] - cu) * sa + (p[2] - cv) * ca + dv) for p in pts]
        P = [f.P(*p) for p in pts]
        if whole:
            u0, v0, u1, v1 = whole
            uv = [(u0, 1 - v1), (u1, 1 - v1), (u1, 1 - v0), (u0, 1 - v0)]
        else:
            a = math.dist(P[0], P[1]); b = math.dist(P[1], P[2])
            uv = self.suv(s, a, b)
        hn = (f.t[0] * hint[0] + f.n[0] * hint[1], f.t[1] * hint[0] + f.n[1] * hint[1], hint[2])
        self.N.quad("facadeAtlas", P[0], P[1], P[2], P[3], hn, uv, [snapc(c) for c in col] if isinstance(col, list) else snapc(col))

    def box(self, s, u0, u1, w0, w1, v0, v1, col, faces="fTLR"):
        """Box in the wall frame; faces: f front (w1), b back (w0), T top, B bottom, L (u0), R (u1)."""
        Q = self.Q
        if "f" in faces: Q(s, [(u0, w1, v0), (u1, w1, v0), (u1, w1, v1), (u0, w1, v1)], (0, 1, 0), col)
        if "b" in faces: Q(s, [(u1, w0, v0), (u0, w0, v0), (u0, w0, v1), (u1, w0, v1)], (0, -1, 0), shade(col, 0.6))
        if "T" in faces: Q(s, [(u0, w0, v1), (u1, w0, v1), (u1, w1, v1), (u0, w1, v1)], (0, 0, 1), shade(col, 1.06))
        if "B" in faces: Q(s, [(u0, w1, v0), (u1, w1, v0), (u1, w0, v0), (u0, w0, v0)], (0, 0, -1), shade(col, 0.55))
        if "L" in faces: Q(s, [(u0, w0, v0), (u0, w1, v0), (u0, w1, v1), (u0, w0, v1)], (-1, 0, 0), shade(col, 0.82))
        if "R" in faces: Q(s, [(u1, w1, v0), (u1, w0, v0), (u1, w0, v1), (u1, w1, v1)], (1, 0, 0), shade(col, 0.82))

    def dbox(self, s, p0, p1, bw, w0, w1, col, faces="fLR"):
        """Diagonal bar from p0=(u,v) to p1=(u,v): bw wide in plane, w0..w1 deep. Faces: front and the two long sides."""
        du, dv = p1[0] - p0[0], p1[1] - p0[1]
        l = math.hypot(du, dv) or 1.0
        nu, nv = -dv / l * bw / 2, du / l * bw / 2
        a0, a1 = (p0[0] - nu, p0[1] - nv), (p1[0] - nu, p1[1] - nv)
        b0, b1 = (p0[0] + nu, p0[1] + nv), (p1[0] + nu, p1[1] + nv)
        Q = self.Q
        if "f" in faces: Q(s, [(a0[0], w1, a0[1]), (a1[0], w1, a1[1]), (b1[0], w1, b1[1]), (b0[0], w1, b0[1])], (0, 1, 0), col)
        if "L" in faces: Q(s, [(a0[0], w0, a0[1]), (a1[0], w0, a1[1]), (a1[0], w1, a1[1]), (a0[0], w1, a0[1])], (-nu, 0, -nv), shade(col, 0.8))
        if "R" in faces: Q(s, [(b1[0], w0, b1[1]), (b0[0], w0, b0[1]), (b0[0], w1, b0[1]), (b1[0], w1, b1[1])], (nu, 0, nv), shade(col, 0.8))


def tint(k, base=(255, 255, 255)):
    return tuple(max(0, min(255, int(c * k))) for c in base)


# ---------------------------------------------------------------- shutter leaf (louvred)
def leaf(b, hu, hw, d, n, lw, v0, v1, th, paint, louv, col, lod, state, rng):
    """One louvred leaf hinged at (hu, hw), running along d=(du,dw) for lw metres, facing n=(nu,nw), thickness th, v0..v1.
    lod 0: frame (stiles/rails) + back plate + real slats; lod 1: one slab with the louvre swatch (cell-like photo look)."""
    def LP(x, y, v):
        return (hu + d[0] * x + n[0] * y, hw + d[1] * x + n[1] * y, v)
    hd = (d[0], d[1], 0.0); hn = (n[0], n[1], 0.0)
    fw, rw = 0.055, 0.075
    edges = state != "closed"
    if lod >= 1:
        b.Q(louv, [LP(0, th, v0), LP(lw, th, v0), LP(lw, th, v1), LP(0, th, v1)], hn, col)
        b.Q(paint, [LP(lw, 0, v0), LP(lw, th, v0), LP(lw, th, v1), LP(lw, 0, v1)], hd, shade(col, 0.8))
        return
    # frame (inner faces only when the leaf is not shut flat: they are hidden otherwise)
    for x0, x1, inner in ((0, fw, (fw, 1)), (lw - fw, lw, (lw - fw, -1))):
        b.Q(paint, [LP(x0, th, v0), LP(x1, th, v0), LP(x1, th, v1), LP(x0, th, v1)], hn, col)
        xi = inner[0]
        if edges:
            b.Q(paint, [LP(xi, 0, v0 + rw), LP(xi, th, v0 + rw), LP(xi, th, v1 - rw), LP(xi, 0, v1 - rw)], (d[0] * inner[1], d[1] * inner[1], 0.0), shade(col, 0.75))
    for va, vb, up in ((v0, v0 + rw, 1), (v1 - rw, v1, -1)):
        b.Q(paint, [LP(fw, th, va), LP(lw - fw, th, va), LP(lw - fw, th, vb), LP(fw, th, vb)], hn, col)
        vi = vb if up == 1 else va
        if edges:
            b.Q(paint, [LP(fw, 0, vi), LP(lw - fw, 0, vi), LP(lw - fw, th, vi), LP(fw, th, vi)], (0, 0, up), shade(col, 0.7))
    # dark back plate between the slats
    b.Q(sw("interior_dark"), [LP(fw, th * 0.4, v0 + rw), LP(lw - fw, th * 0.4, v0 + rw), LP(lw - fw, th * 0.4, v1 - rw), LP(fw, th * 0.4, v1 - rw)], hn, tint(0.55))
    # slats: slanted boards (one quad each: sloped upper face; the 2.2 cm thick lower lip is a darker band in the vertex colours, no extra triangles)
    inner_h = (v1 - rw) - (v0 + rw)
    ns = max(3, int(round(inner_h * SLATS_PER_M)))
    p = inner_h / ns
    dz, dy, et = min(p * 0.92, 0.12), th * 0.85, 0.022
    for k in range(ns):
        zs = v0 + rw + k * p + et
        cl = shade(col, 1.0 + 0.1 * ((k * 7) % 3 - 1))
        P = [LP(fw, th * 0.98, zs), LP(lw - fw, th * 0.98, zs), LP(lw - fw, th * 0.98 - dy, zs + dz), LP(fw, th * 0.98 - dy, zs + dz)]
        b.Q(paint, P, (n[0], n[1], 0.45), [shade(cl, 0.5), shade(cl, 0.5), cl, cl])
    if edges:                                                   # free edges of an open / ajar leaf
        b.Q(paint, [LP(lw, 0, v0), LP(lw, th, v0), LP(lw, th, v1), LP(lw, 0, v1)], hd, shade(col, 0.8))
        b.Q(paint, [LP(0, th, v1), LP(lw, th, v1), LP(lw, 0, v1), LP(0, 0, v1)], (0, 0, 1), shade(col, 1.05))


# ---------------------------------------------------------------- grille
def grille(b, u0, u1, v0, v1, pattern, iron, col, w0, rng):
    """Iron bars (square 1.6 cm) in the opening plane at depth w0; pattern 0 straight bars, 1 grid, 2 diamond."""
    t = 0.016
    wi, hi = u1 - u0, v1 - v0
    n = max(3, min(7, int(wi / 0.16)))
    rails = (v0 + 0.03, v1 - 0.03) if pattern != 1 else (v0 + 0.03, v0 + hi * 0.5, v1 - 0.03)
    for k in range(n + 1):
        u = u0 + 0.03 + (wi - 0.06) * k / n
        b.box(iron, u - t / 2, u + t / 2, w0, w0 + t, v0 + 0.03, v1 - 0.03, col, "fR" if k < (n + 1) / 2 else "fL")     # front + the side that faces the window centre
    for v in rails:
        b.box(iron, u0 + 0.03, u1 - 0.03, w0 - 0.002, w0 + t + 0.004, v - t / 2, v + t / 2, col, "f")
    if pattern == 2:                                            # diamond in the middle
        uc, vc, r = (u0 + u1) / 2, v0 + hi * 0.5, min(wi, hi) * 0.28
        for a, c in (((uc - r, vc), (uc, vc + r)), ((uc, vc + r), (uc + r, vc)), ((uc + r, vc), (uc, vc - r)), ((uc, vc - r), (uc - r, vc))):
            b.dbox(iron, a, c, t, w0 + 0.004, w0 + t + 0.006, col, "fLR")


# ---------------------------------------------------------------- unit
def unit(N, f, uc, v0, w, h, style, dep, rng, wallcol, palette, state, lod, bay=2.6, lit=False, curtain=False, grill=None, shut_on=True):
    """style 'french' | 'tube'. state: closed / ajar / open (shutter leaves; for tube with shut_on False: no shutters, state casement only)."""
    t0 = N.n_tris()
    b = B(N, f, rng)
    if BH5.ON:      # per-window offset +-1.2 cm and tilt +-0.9 deg (own rng seeded by the wall position: the other streams do not move)
        jr = random.Random(int(round(f.a[0] * 53.0)) * 7919 + int(round(f.a[1] * 53.0)) * 104729 + int(round(uc * 100.0)) * 31 + int(round(v0 * 100.0)) * 17 + 5)
        ang = math.radians(jr.uniform(-0.9, 0.9))
        b.tf = (math.cos(ang), math.sin(ang), uc, v0 + h / 2, jr.uniform(-0.012, 0.012), jr.uniform(-0.01, 0.01))
    g = G
    u0, u1, v1 = uc - w / 2, uc + w / 2, v0 + h
    plaster = sw("plaster")
    pc = tuple(min(255, int(c * 1.12)) for c in wallcol)                              # plaster swatch is neutral: wall colour tints it
    ps, ls = PAL[palette]
    paint, louv = sw(ps), sw(ls)
    k = rng.uniform(0.9, 1.0)
    cw = rng.uniform(0.07, 0.10)
    # ---- surround (thick reveal) + sill
    top = v1 + cw
    b.Q(plaster, [(u0, dep, v1), (u1, dep, v1), (u1, dep, top), (u0, dep, top)], (0, 1, 0), pc)
    b.Q(plaster, [(u0 - cw, dep, v0), (u0, dep, v0), (u0, dep, top), (u0 - cw, dep, top)], (0, 1, 0), pc)
    b.Q(plaster, [(u1, dep, v0), (u1 + cw, dep, v0), (u1 + cw, dep, top), (u1, dep, top)], (0, 1, 0), pc)
    if BH5.ON:      # BH5: bevelled outer edges of the surround: sloped skirts from the front edge back to the wall (closes the open edge, reads as a rounded architrave)
        sk = max(0.05, dep * 0.45)
        sl = shade(pc, 0.9); sh = shade(pc, 1.04)
        b.Q(plaster, [(u0 - cw, dep, v0), (u0 - cw - sk, 0.0, v0), (u0 - cw - sk, 0.0, top), (u0 - cw, dep, top)], (-1, 1, 0), sl)
        b.Q(plaster, [(u1 + cw, dep, v0), (u1 + cw + sk, 0.0, v0), (u1 + cw + sk, 0.0, top), (u1 + cw, dep, top)], (1, 1, 0), sl)
        b.Q(plaster, [(u0 - cw, dep, top), (u1 + cw, dep, top), (u1 + cw + sk, 0.0, top + sk), (u0 - cw - sk, 0.0, top + sk)], (0, 1, 1), sh)
        b.Q(plaster, [(u0 - cw, dep, top), (u0 - cw - sk, 0.0, top), (u0 - cw - sk, 0.0, top + sk), (u0 - cw, dep, top)], (-1, 1, 0.5), sl)
        b.Q(plaster, [(u1 + cw, dep, top), (u1 + cw + sk, 0.0, top), (u1 + cw + sk, 0.0, top + sk), (u1 + cw, dep, top)], (1, 1, 0.5), sl)
        if lod == 0:  # lintel moulding: a thin proud band with a top face above the hood
            lw0, lw1, lz = u0 - cw - 0.05, u1 + cw + 0.05, top + sk * 0.5
            b.Q(plaster, [(lw0, dep * 0.5 + 0.03, lz), (lw1, dep * 0.5 + 0.03, lz), (lw1, dep * 0.5 + 0.03, lz + 0.07), (lw0, dep * 0.5 + 0.03, lz + 0.07)], (0, 1, 0), sh)
            b.Q(plaster, [(lw0, 0.0, lz + 0.07), (lw1, 0.0, lz + 0.07), (lw1, dep * 0.5 + 0.03, lz + 0.07), (lw0, dep * 0.5 + 0.03, lz + 0.07)], (0, 0, 1), shade(pc, 1.08))
    ci = shade(pc, 0.62)
    b.Q(plaster, [(u0, g, v0), (u0, dep, v0), (u0, dep, v1), (u0, g, v1)], (1, 0, 0), ci)                 # reveals (inner faces)
    b.Q(plaster, [(u1, dep, v0), (u1, g, v0), (u1, g, v1), (u1, dep, v1)], (-1, 0, 0), ci)
    if lod < 2:
        b.Q(plaster, [(u0, g, v1), (u1, g, v1), (u1, dep, v1), (u0, dep, v1)], (0, 0, -1), shade(pc, 0.5))
    ds = dep + 0.05
    su0, su1 = u0 - cw - 0.04, u1 + cw + 0.04
    b.Q(plaster, [(su0, g, v0), (su1, g, v0), (su1, ds, v0), (su0, ds, v0)], (0, 0, 1), shade(pc, 1.05))      # sill top
    if lod < 2:
        b.Q(plaster, [(su0, ds, v0 - 0.035), (su1, ds, v0 - 0.035), (su1, ds, v0), (su0, ds, v0)], (0, 1, 0), shade(pc, 0.9))
    if lod == 0:                                                # drip edge: underside of the sill lip
        b.Q(plaster, [(su0, ds - 0.035, v0 - 0.035), (su1, ds - 0.035, v0 - 0.035), (su1, ds, v0 - 0.035), (su0, ds, v0 - 0.035)], (0, 0, -1), shade(pc, 0.45))
    # ---- interior / glass plane
    if state == "open" and style == "french" or (state == "open" and not shut_on):
        isw = sw("interior_dark")
    elif curtain or lit:
        isw = sw("interior_panes" if lit else "interior_blind")
    else:
        isw = sw("interior_dark") if rng.random() < 0.6 else sw("interior_blind")
    if not (lod >= 2 and shut_on and state == "closed"):          # lean unit: a closed shutter slab replaces the interior quad
        b.Q(isw, [(u0, g + 0.012, v0), (u1, g + 0.012, v0), (u1, g + 0.012, v1), (u0, g + 0.012, v1)], (0, 1, 0), tint(rng.uniform(0.9, 1.05)))
    # ---- sash frame
    fcol = tint(k, (236, 232, 222)) if rng.random() < 0.55 else tint(k)
    fs = plaster if fcol[0] > 200 or style != "french" and rng.random() < 0.5 else paint
    fw, fd = rng.uniform(0.05, 0.07), 0.065
    if lod == 0:
        b.box(fs, u0, u0 + fw, g, g + fd, v0, v1, fcol, "fR")
        b.box(fs, u1 - fw, u1, g, g + fd, v0, v1, fcol, "fL")
        b.box(fs, u0 + fw, u1 - fw, g, g + fd, v1 - fw, v1, fcol, "f")
        b.box(fs, u0 + fw, u1 - fw, g, g + fd, v0, v0 + fw, fcol, "f")
        if style != "french":
            um = uc + rng.uniform(-0.03, 0.03)
            b.box(fs, um - 0.02, um + 0.02, g + 0.01, g + fd - 0.01, v0 + fw, v1 - fw, fcol, "fLR")

    # ---- grille (tube windows without shutters in the way)
    if grill is not None and lod == 0 and not (shut_on and state == "closed"):
        gsw = sw("iron_rust" if grill[1] else "iron_black")
        grille(b, u0 + fw, u1 - fw, v0 + fw, v1 - fw, grill[0], gsw, tint(rng.uniform(0.85, 1.0)), g + fd + 0.012, rng)
    # ---- shutter leaves
    if lod >= 1 and state == "ajar":
        state = "closed"
    if shut_on and lod >= 1 and state == "open":                # mid detail, open: two slabs flat on the wall, each half of a closed-shutter photo
        c = slab_cell(style, w, h, rng) or cells()["window_tube"][0]
        cu0, cv0, cu1, cv1 = c["whole"]; cm = (cu0 + cu1) / 2
        lw = min((w - 0.02) / 2, max(0.35, (bay - w) / 2 - cw - 0.08))
        for a0, a1, wh in ((u0 - cw - 0.02 - lw, u0 - cw - 0.02, (cu0, cv0, cm, cv1)), (u1 + cw + 0.02, u1 + cw + 0.02 + lw, (cm, cv0, cu1, cv1))):
            b.Q(None, [(a0, 0.045, v0 - 0.02), (a1, 0.045, v0 - 0.02), (a1, 0.045, v1 + cw * 0.6), (a0, 0.045, v1 + cw * 0.6)], (0, 1, 0), tint(rng.uniform(0.92, 1.0)), whole=wh)
    elif shut_on:
        lw = (w - 0.02) / 2
        th = 0.04
        col = tint(k)
        ang = math.radians(rng.uniform(20, 45))
        gap = max(0.0, (bay - w) / 2 - cw - 0.08)
        if state == "closed" and lod >= 1:
            c = slab_cell(style, w, h, rng) or cells()["window_tube"][0]
            b.Q(None, [(u0, g + fd + 0.012, v0), (u1, g + fd + 0.012, v0), (u1, g + fd + 0.012, v1), (u0, g + fd + 0.012, v1)], (0, 1, 0), tint(rng.uniform(0.92, 1.0)), whole=c["whole"])
            if style == "french":
                b.Q(paint, [(u1, g, v0), (u1, g + fd + 0.012, v0), (u1, g + fd + 0.012, v1), (u1, g, v1)], (1, 0, 0), shade(col, 0.6))
        elif state == "closed":
            wz = g + fd + 0.005
            leaf(b, u0 + 0.005, wz, (1, 0), (0, 1), lw, v0, v1, th, paint, louv, col, lod, "closed", rng)
            leaf(b, u1 - 0.005, wz, (-1, 0), (0, 1), lw, v0, v1, th, paint, louv, col, lod, "closed", rng)
        elif state == "ajar":
            wz = g + fd + 0.01
            for hu, sgn in ((u0 + 0.005, 1), (u1 - 0.005, -1)):
                dl = (sgn * math.cos(ang), math.sin(ang))
                nl = (-dl[1], dl[0]) if sgn > 0 else (dl[1], -dl[0])
                leaf(b, hu, wz, dl, nl, lw, v0, v1, th, paint, louv, col, lod, "ajar", rng)
        else:                                                   # open: leaves flat against the wall beside the surround
            lw2 = min(lw, max(0.35, gap + 0.0)) if gap < lw else lw
            for hu, sgn in ((u0 - cw - 0.02, -1), (u1 + cw + 0.02, 1)):
                leaf(b, hu, 0.0, (sgn, 0), (0, 1), lw2, v0 - 0.02, v1 + cw * 0.6, th, paint, louv, col, lod, "open", rng)
    else:
        if state == "ajar" and lod == 0:                        # casement leaves of the glass window swung out a little (no shutters)
            lw = (w - 2 * fw) / 2
            ang = math.radians(rng.uniform(25, 55))
            for hu, sgn in ((u0 + fw, 1), (u1 - fw, -1)):
                dl = (sgn * math.cos(ang), math.sin(ang))
                nl = (-dl[1], dl[0]) if sgn > 0 else (dl[1], -dl[0])
                cas(b, hu, g + fd + 0.01, dl, nl, lw, v0 + fw, v1 - fw, fs, fcol, isw)
    if style == "french" and lod >= 1 and rng.random() < 0.3:                     # Juliet-railing panel (balcony photo) across the lower part of the opening
        bc = balcony_cell(w, rng)
        if bc:
            bw = w + 0.1
            bh = min(bw / bc["aspect"], 0.95, h * 0.45)
            b.Q(None, [(uc - bw / 2, dep + 0.01, v0), (uc + bw / 2, dep + 0.01, v0), (uc + bw / 2, dep + 0.01, v0 + bh), (uc - bw / 2, dep + 0.01, v0 + bh)], (0, 1, 0),
                tint(rng.uniform(0.9, 1.0)), whole=bc["whole"])
    n = N.n_tris() - t0
    s = STATS.setdefault((style, lod), [0, 0]); s[0] += 1; s[1] += n
    return n


def cas(b, hu, hw, d, n, lw, v0, v1, fs, col, isw):
    """Open glass casement leaf: thin frame ring (4 front quads) + a pane facing the interior swatch."""
    def LP(x, y, v):
        return (hu + d[0] * x + n[0] * y, hw + d[1] * x + n[1] * y, v)
    fw, th = 0.05, 0.035
    hn = (n[0], n[1], 0.0)
    for x0, x1, a, c in ((0, fw, v0, v1), (lw - fw, lw, v0, v1), (fw, lw - fw, v1 - fw, v1), (fw, lw - fw, v0, v0 + fw)):
        b.Q(fs, [LP(x0, th, a), LP(x1, th, a), LP(x1, th, c), LP(x0, th, c)], hn, col)
    b.Q(isw, [LP(fw, th * 0.5, v0 + fw), LP(lw - fw, th * 0.5, v0 + fw), LP(lw - fw, th * 0.5, v1 - fw), LP(fw, th * 0.5, v1 - fw)], hn, tint(0.9))
    b.Q(fs, [LP(lw, 0, v0), LP(lw, th, v0), LP(lw, th, v1), LP(lw, 0, v1)], (d[0], d[1], 0.0), shade(col, 0.8))
