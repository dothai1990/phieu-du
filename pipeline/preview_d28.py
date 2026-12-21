"""D28 check: Eevee view of an Old Quarter street at 4 m (stacked signage, blade signs, tarps, pavement plants; city + near cells only, no browser).
Run: blender -b -t 2 --python pipeline/preview_d28.py   -> data/preview/d28_street.png (+ d28_street2.png closer, d28_street3.png oblique)
Needs data/work/cells/{Bldg,Near,Ground,Side}_*.npz and prep.pkl. Facade = crude node stand-in of the web shader (windows = brick pattern)."""
import math, os, pickle, sys
import bpy
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import preview_near as PN
import groundgen as G
import signage as SG

ROOT, CELLS = PN.ROOT, PN.CELLS


def main():
    os.makedirs(PN.OUT, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    P = pickle.load(open(os.path.join(ROOT, "data", "work", "prep.pkl"), "rb"))
    # try the longest streets first; keep the one whose surroundings hold the most near-detail triangles
    import numpy as np
    SG.set_roads(P["roads"])
    segs = []
    for r in P["roads"]:
        if not r["name"] or r["hw"] not in ("residential", "tertiary", "living_street", "unclassified"):
            continue
        for i in range(len(r["pts"]) - 1):
            a, b = r["pts"][i], r["pts"][i + 1]
            L = math.hypot(b[0] - a[0], b[1] - a[1]); m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            if L >= 40 and 350 < m[1] < 700 and abs(m[0]) < 450:
                segs.append((L, a, b, r["name"]))
    segs.sort(key=lambda t: -t[0])
    best, bt = None, -1
    for L, a, b, nm in segs[:25]:
        m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        c = G.cell_of(*m)
        p = os.path.join(CELLS, "Near_%d_%d_NoCol.npz" % c)
        if os.path.exists(p):
            z = np.load(p)["pos"]
            n = int(((np.abs(z[:, 0] - m[0]) < 40) & (np.abs(z[:, 1] - m[1]) < 40) & (z[:, 2] > 2.4) & (z[:, 2] < 6.0)).sum())
            if n > bt:
                best, bt = (L, a, b, nm), n
    L, a, b, nm = best
    d = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    print("[d28] street", nm, "len", round(L), "near verts around", bt, flush=True)
    M = PN.mats()
    mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    c0 = G.cell_of(*mid)
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            c = (c0[0] + i, c0[1] + j)
            for pre in ("Bldg", "Ground"):
                p = os.path.join(CELLS, "%s_%d_%d.npz" % (pre, *c))
                if os.path.exists(p):
                    ps = [p] + ([os.path.join(CELLS, "Side_%d_%d.npz" % c)] if pre == "Ground" and os.path.exists(os.path.join(CELLS, "Side_%d_%d.npz" % c)) else [])
                    ob = PN.soup_obj("%s_%d_%d" % (pre, *c), ps, M)
                    if ob:
                        sc.collection.objects.link(ob)
            p = os.path.join(CELLS, "Near_%d_%d_NoCol.npz" % c)
            if os.path.exists(p):
                sc.collection.objects.link(PN.soup_obj("Near_%d_%d" % c, [p], M))
    sc.render.engine = "BLENDER_EEVEE_NEXT"
    sc.render.resolution_x, sc.render.resolution_y = 1600, 900
    sc.eevee.taa_render_samples = 16
    sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("W"); w.use_nodes = True; sc.world = w
    bg = w.node_tree.nodes["Background"]; bg.inputs["Color"].default_value = (0.6, 0.72, 0.9, 1); bg.inputs["Strength"].default_value = 1.1
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN")); sc.collection.objects.link(sun)
    sun.data.energy = 3.5; sun.rotation_euler = (math.radians(50), 0, math.radians(-40)); sun.data.angle = 0.03
    # camera on the street axis at 4 m, a little before the middle of the stretch, looking along it; a second one closer to a wall
    cam = (mid[0] - d[0] * L * 0.35, mid[1] - d[1] * L * 0.35, 4.0)
    PN.render("d28_street.png", cam, (cam[0] + d[0] * 30, cam[1] + d[1] * 30, 4.6), lens=28)
    nx, ny = d[1], -d[0]
    cam2 = (mid[0] + d[0] * 2 - nx * 1.5, mid[1] + d[1] * 2 - ny * 1.5, 2.6)
    PN.render("d28_street2.png", cam2, (cam2[0] + d[0] * 9 + nx * 4, cam2[1] + d[1] * 9 + ny * 4, 3.6), lens=26)
    cam3 = (mid[0] - d[0] * 14 + nx * 1.2, mid[1] - d[1] * 14 + ny * 1.2, 3.2)
    PN.render("d28_street3.png", cam3, (cam3[0] + d[0] * 8 - nx * 4, cam3[1] + d[1] * 8 - ny * 4, 4.0), lens=26)


main()
