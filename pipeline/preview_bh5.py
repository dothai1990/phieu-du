"""BH5 ("bo hoan hao") check: Eevee views of far-city lots generated IN MEMORY (no cells written), before vs after.
Run: BH5=1|0 PYTHONHASHSEED=0 blender -b -t 2 --python pipeline/preview_bh5.py -- <tag> [street|roof|oblique|towers ...]
  -> data/preview/bh5_<tag>_<view>.png   (tag "before" = run with BH5=0, "after" = BH5=1)
Views: street (close facade at 4 m / 2.6 m), roof (roof edge close-up from across the street), oblique (30 deg over the old quarter), towers (high-rise cluster from 300 m).
Uses data/work/prep.pkl + the existing Ground/Side cells; Bldg + Near soups of the target cells are built here (gen_lot + neardetail.lot_detail) with the BH5 warp.
Facade = the crude node stand-in of preview_near (windows = brick pattern); near units show as plain vertex colour (the atlas photo is a web-side skin).
"""
import math, os, pickle, sys, time
import numpy as np
import bpy
import mathutils
from mathutils import Vector
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import preview_near as PN
import citygen as C, groundgen as G, bldg as BG, neardetail as ND, signage as SG, bh5 as BH5

ROOT, CELLS, OUT = PN.ROOT, PN.CELLS, PN.OUT
TMP = os.path.join(ROOT, "data", "work", "bh5_prev")
os.makedirs(TMP, exist_ok=True)


def tess(ring, holes=()):
    polys = [[Vector((p[0], p[1], 0)) for p in ring]] + [[Vector((p[0], p[1], 0)) for p in h] for h in holes]
    verts = [p for poly in (ring, *holes) for p in poly]
    try:
        tris = mathutils.geometry.tessellate_polygon(polys)
    except Exception:
        tris = []
    if not tris and not holes and len(ring) >= 3:
        tris = [(0, i, i + 1) for i in range(1, len(ring) - 1)]
    return verts, tris


C.Soup.tess = staticmethod(tess)


class Scene:
    def __init__(self):
        P = pickle.load(open(os.path.join(ROOT, "data", "work", "prep.pkl"), "rb"))
        SG.set_roads(P["roads"])
        self.P = P
        self.rg = BG.road_grid(P["roads"])
        t0 = time.time()
        self.lots = BG.make_lots(P["buildings"], self.rg)
        self.grid = BG.LotGrid(self.lots)
        self.by_cell = {}
        for l in self.lots:
            self.by_cell.setdefault(G.cell_of(*l["c"]), []).append(l)
        print("[bh5] lots", len(self.lots), "%.0fs" % (time.time() - t0), flush=True)
        self.M = PN.mats()
        self.M["facadeAtlas"] = PN.vc_mat("facadeAtlas")
        self.cache = {}

    def cell(self, c):
        """-> (Bldg path, Near path or None, Detail path or None) built in memory for cell c"""
        if c in self.cache:
            return self.cache[c]
        S = C.Soup(); NS = C.Soup(); D = C.Soup()
        for l in self.by_cell.get(c, []):
            if l["whole"]:
                C.gen_building(S, l["b"], D)
            else:
                BG.gen_lot(S, l, self.grid, self.rg)
                ND.lot_detail(NS, l, self.grid, self.rg)
        pb = os.path.join(TMP, "B_%d_%d.npz" % c); pn = os.path.join(TMP, "N_%d_%d.npz" % c); pd = os.path.join(TMP, "D_%d_%d.npz" % c)
        out = [None, None, None]
        if S.n_tris():
            S.save(pb, warp=True); out[0] = pb
        if NS.n_tris():
            NS.save(pn, warp=True); out[1] = pn
        if D.n_tris():
            D.save(pd, warp=True); out[2] = pd
        self.cache[c] = (out, S.n_tris(), NS.n_tris())
        return self.cache[c]

    def link(self, centre, rb, rn):
        """link Bldg cells within rb cells of centre cell, Near/Detail within rn, plus Ground."""
        sc = bpy.context.scene
        c0 = G.cell_of(*centre); tris = [0, 0]
        for i in range(-rb, rb + 1):
            for j in range(-rb, rb + 1):
                c = (c0[0] + i, c0[1] + j)
                gp = os.path.join(CELLS, "Ground_%d_%d.npz" % c)
                if os.path.exists(gp):
                    ps = [gp] + ([os.path.join(CELLS, "Side_%d_%d.npz" % c)] if os.path.exists(os.path.join(CELLS, "Side_%d_%d.npz" % c)) else [])
                    ob = PN.soup_obj("G%d_%d" % c, ps, self.M)
                    if ob:
                        sc.collection.objects.link(ob)
                (pb, pn, pd), tb, tn = self.cell(c)
                tris[0] += tb
                if pb:
                    ob = PN.soup_obj("B%d_%d" % c, [pb], self.M)
                    if ob:
                        sc.collection.objects.link(ob)
                if abs(i) <= rn and abs(j) <= rn:
                    tris[1] += tn
                    for nm, p in (("N", pn), ("D", pd)):
                        if p:
                            ob = PN.soup_obj("%s%d_%d" % (nm, c[0], c[1]), [p], self.M)
                            if ob:
                                sc.collection.objects.link(ob)
        print("[bh5] linked tris bldg", tris[0], "near", tris[1], flush=True)


def setup_render(w=1600, h=900):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE_NEXT"
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.eevee.taa_render_samples = 16
    sc.view_settings.view_transform = "Standard"
    wd = bpy.data.worlds.new("W"); wd.use_nodes = True; sc.world = wd
    bg = wd.node_tree.nodes["Background"]; bg.inputs["Color"].default_value = (0.6, 0.72, 0.9, 1); bg.inputs["Strength"].default_value = 1.1
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN")); sc.collection.objects.link(sun)
    sun.data.energy = 3.5; sun.rotation_euler = (math.radians(50), 0, math.radians(-40)); sun.data.angle = 0.03


def clear():
    for ob in list(bpy.data.objects):
        if ob.type == "MESH":
            bpy.data.objects.remove(ob, do_unlink=True)


def pick_street(S):
    """the old-quarter street (same rule as preview_d28) -> (L, a, b, name)"""
    segs = []
    for r in S.P["roads"]:
        if not r["name"] or r["hw"] not in ("residential", "tertiary", "living_street", "unclassified"):
            continue
        for i in range(len(r["pts"]) - 1):
            a, b = r["pts"][i], r["pts"][i + 1]
            L = math.hypot(b[0] - a[0], b[1] - a[1]); m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            if L >= 40 and 350 < m[1] < 700 and abs(m[0]) < 450:
                segs.append((L, a, b, r["name"], m))
    best, bt = None, -1
    for L, a, b, nm, m in sorted(segs, key=lambda t: -t[0])[:25]:
        c = G.cell_of(*m)
        n = 0
        for l in S.by_cell.get(c, []):
            if l["typ"] in (BG.T_TUBE, BG.T_OLD) and not l["whole"] and l["floors"] >= 3 and math.hypot(l["c"][0] - m[0], l["c"][1] - m[1]) < 40:
                n += 1
        if n > bt:
            best, bt = (L, a, b, nm), n
    return best


def view_street(S, tag):
    L, a, b, nm = pick_street(S)
    d = ((b[0] - a[0]) / L, (b[1] - a[1]) / L); nx, ny = d[1], -d[0]
    mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    print("[bh5] street", nm, round(L), mid, flush=True)
    clear(); S.link(mid, 1, 1)
    cam = (mid[0] - d[0] * L * 0.35, mid[1] - d[1] * L * 0.35, 4.0)
    PN.render("bh5_%s_street.png" % tag, cam, (cam[0] + d[0] * 30, cam[1] + d[1] * 30, 4.6), lens=28)
    cam2 = (mid[0] + d[0] * 2 - nx * 1.5, mid[1] + d[1] * 2 - ny * 1.5, 2.6)
    PN.render("bh5_%s_street2.png" % tag, cam2, (cam2[0] + d[0] * 9 + nx * 4, cam2[1] + d[1] * 9 + ny * 4, 3.6), lens=26)
    return mid, d, (nx, ny)


def view_roof(S, tag, mid=None, d=None, n=None):
    """Roof-edge close-ups: camera hovers at roof height + 2.5 m over the street centre line and looks across at the roof line of a 3-5 floor lot
    (8-10 m away, level), so cornice chips, gutters, curled tin, rebar and moss read in one frame."""
    L, a, b, nm = pick_street(S)
    d = ((b[0] - a[0]) / L, (b[1] - a[1]) / L); n = (d[1], -d[0]); mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    clear(); S.link(mid, 1, 1)
    cand = []
    for c in S.by_cell.get(G.cell_of(*mid), []):
        if c["typ"] not in (BG.T_TUBE, BG.T_OLD) or c.get("whole") or not (3 <= c["floors"] <= 5):
            continue
        t = ((c["c"][0] - a[0]) * d[0] + (c["c"][1] - a[1]) * d[1])
        if not (4 < t < L - 4):
            continue
        P = (a[0] + d[0] * t, a[1] + d[1] * t)
        off = (c["c"][0] - P[0]) * n[0] + (c["c"][1] - P[1]) * n[1]
        if 5 < abs(off) < 20:
            cand.append((abs(t - L / 2), c, P, off))
    cand.sort(key=lambda x: x[0])
    names = ["roof", "roof2"]
    used = []
    for _, c, P, off in cand:
        if len(used) >= 2:
            break
        sg = 1.0 if off > 0 else -1.0
        if any(math.hypot(c["c"][0] - u[0], c["c"][1] - u[1]) < 8 for u in used):
            continue
        H = c["H"]
        cam = (P[0] - n[0] * sg * 4.5 - d[0] * 3.0, P[1] - n[1] * sg * 4.5 - d[1] * 3.0, H + 1.6)
        tgt = (P[0] + n[0] * sg * 3.5 + d[0] * 1.0, P[1] + n[1] * sg * 3.5 + d[1] * 1.0, H - 0.3)
        PN.render("bh5_%s_%s.png" % (tag, names[len(used)]), cam, tgt, lens=55)
        used.append(c["c"])
    print("[bh5] roof views", len(used), flush=True)


def view_oblique(S, tag):
    L, a, b, nm = pick_street(S)
    mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    clear(); S.link(mid, 2, 1)
    # 30 deg down-angle from the south side, 230 m away
    dist = 230.0
    cam = (mid[0], mid[1] - dist, dist * math.tan(math.radians(30)))
    PN.render("bh5_%s_oblique.png" % tag, cam, (mid[0], mid[1], 8.0), lens=34)


def view_towers(S, tag):
    best, bn = None, -1
    for c, ls in S.by_cell.items():
        n = sum(1 for l in ls if l["typ"] == BG.T_MOD and l["floors"] >= 8)
        if n > bn:
            best, bn = c, n
    cx, cy = (best[0] + 0.5) * G.CELL, -(best[1] + 0.5) * G.CELL
    print("[bh5] towers cell", best, bn, flush=True)
    clear(); S.link((cx, cy), 3, 0)
    dist = 300.0
    cam = (cx + dist * 0.5, cy - dist * 0.86, 90.0)
    PN.render("bh5_%s_towers.png" % tag, cam, (cx, cy, 25.0), lens=34)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    tag = argv[0] if argv else ("after" if BH5.ON else "before")
    views = argv[1:] or ["street", "roof", "oblique", "towers"]
    os.makedirs(OUT, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    setup_render()
    S = Scene()
    if "street" in views:
        view_street(S, tag)
    if "roof" in views:
        view_roof(S, tag)
    if "oblique" in views:
        view_oblique(S, tag)
    if "towers" in views:
        view_towers(S, tag)


main()
