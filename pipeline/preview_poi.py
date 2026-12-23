"""POI facade classes check (pipeline/poi_facade.py): a synthetic street with 7 tube houses per side, class 0 (typical) .. 6 (civic) left to right.
North side = far-city lots (bldg.gen_lot + neardetail/signage near geometry), south side = lake-zone kit houses (citygen.gen_building + kit.bay).
Soups go to npz in data/work/preview_poi/ and are drawn with the preview_near materials (facade = crude stand-in of the web shader: the painted
shop band per class is NOT shown here, only geometry). No glb export.
Run: blender -b -t 2 --python pipeline/preview_poi.py  -> data/preview/poi_classes.png (lots), poi_classes_kit.png (kit), poi_classes_close.png"""
import math, os, sys
import bpy
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import citygen as C
C.Soup.tess = staticmethod(lambda ring, holes=(): (list(ring), [(0, i, i + 1) for i in range(1, len(ring) - 1)]))
import bldg as BG
import neardetail as ND
import signage as SG
import poi_facade as PF
import preview_near as PN

W, D0, D1 = 4.8, 5.5, 19.0        # house width, front / back distance from the road axis
WORK = os.path.join(PN.ROOT, "data", "work", "preview_poi")


def main():
    os.makedirs(WORK, exist_ok=True); os.makedirs(PN.OUT, exist_ok=True)
    roads = [{"id": 1, "pts": [(-12.0, 0.0), (7 * W + 12.0, 0.0)], "hw": "residential", "name": "Phố Thử", "tags": {}}]
    rg = BG.road_grid(roads); SG.set_roads(roads)
    BG.typology = lambda *a, **k: BG.T_TUBE                     # force tube houses on this test street
    tab = {}
    north, south = [], []
    for k in range(7):
        x0, x1 = k * W, (k + 1) * W
        hn = {"id": 990000 + k, "ring": [(x0, D0), (x1, D0), (x1, D1), (x0, D1)], "tags": {}, "part": False, "hsrc": "osm", "levels": 4 + (k % 2), "height": 4 * 3.6 + (k % 2) * 3.4,
              "detail": False}
        hs = {"id": 991000 + k, "ring": [(x0, -D1), (x1, -D1), (x1, -D0), (x0, -D0)], "tags": {}, "part": False, "hsrc": "osm", "levels": 4, "height": 3.9 + 3 * 3.3 + 0.4,
              "detail": [2]}
        for b in (hn, hs):
            b["c"] = ((x0 + x1) / 2, (D0 + D1) / 2 * (1 if b is hn else -1))
            if k:
                tab[b["id"]] = {"class": PF.CLASSES[k - 1], "srcs": ["osm"], "conf": 1.0, "n": 1}
        north.append(hn); south.append(hs)
    PF._CACHE[BG.POI_REGION] = tab
    lots = BG.make_lots(north + south, rg)
    grid = BG.LotGrid([l for l in lots if not l["whole"]])
    S, Dd, N = C.Soup(), C.Soup(), C.Soup()
    for l in lots:
        if l["whole"]:
            C.gen_building(S, l["b"], Dd)
        else:
            BG.gen_lot(S, l, grid, rg)
            ND.lot_detail(N, l, grid, rg)
    print("[poi] lots", [(l["b"]["id"], l["typ"], l.get("poi")) for l in lots], flush=True)
    paths = {}
    for nm, s in (("body", S), ("detail", Dd), ("near", N)):
        paths[nm] = os.path.join(WORK, nm + ".npz"); s.save(paths[nm])


def scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE_NEXT"; sc.render.resolution_x, sc.render.resolution_y = 1600, 800
    sc.eevee.taa_render_samples = 16; sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("W"); w.use_nodes = True; sc.world = w
    bg = w.node_tree.nodes["Background"]; bg.inputs["Color"].default_value = (0.55, 0.7, 0.9, 1); bg.inputs["Strength"].default_value = 1.0
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN")); sc.collection.objects.link(sun)
    sun.data.energy = 4.0; sun.rotation_euler = (math.radians(50), 0, math.radians(20)); sun.data.angle = 0.02
    M = PN.mats()
    M["bfacade"] = PN.vc_mat("bfacade", rough=0.9)
    at = bpy.data.materials.new("P_atlas"); at.use_nodes = True; at.blend_method = "HASHED"; at.use_backface_culling = False
    nt = at.node_tree; tx = nt.nodes.new("ShaderNodeTexImage"); tx.image = bpy.data.images.load(os.path.join(PN.ROOT, "data", "work", "tex", "detail_atlas.png"))
    va = nt.nodes.new("ShaderNodeAttribute"); va.attribute_name = "Color"
    mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"; mx.inputs[0].default_value = 1.0
    nt.links.new(tx.outputs["Color"], mx.inputs[6]); nt.links.new(va.outputs["Color"], mx.inputs[7])
    bs = nt.nodes["Principled BSDF"]; nt.links.new(mx.outputs[2], bs.inputs["Base Color"]); nt.links.new(tx.outputs["Alpha"], bs.inputs["Alpha"])
    M["atlas"] = at
    for nm in ("body", "detail", "near"):
        ob = PN.soup_obj(nm, [os.path.join(WORK, nm + ".npz")], M)
        if ob:
            sc.collection.objects.link(ob)
    gm = bpy.data.materials.new("G"); gm.use_nodes = True; gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.2, 0.2, 0.2, 1)
    me = bpy.data.meshes.new("ground"); me.from_pydata([(-40, -40, 0), (80, -40, 0), (80, 40, 0), (-40, 40, 0)], [], [(0, 1, 2, 3)]); me.materials.append(gm)
    sc.collection.objects.link(bpy.data.objects.new("ground", me))
    L = 7 * W
    # cameras on the road axis (y = 0): awnings / canopies reach y = +-4 at 2.5-3 m. North row = classes 0..6 with x, south row = same.
    PN.render("poi_classes.png", (-4.0, -1.0, 2.2), (L * 0.55, D0 + 1.0, 3.6), lens=16)        # north row (far lots + near geometry), oblique from the west
    PN.render("poi_classes_b.png", (L + 4.0, -1.0, 2.2), (L * 0.45, D0 + 1.0, 3.6), lens=16)    # same row from the east (classes 6..0)
    PN.render("poi_classes_kit.png", (-4.0, 1.0, 2.2), (L * 0.55, -D0 - 1.0, 3.6), lens=16)    # south row (kit houses)
    PN.render("poi_classes_kit_b.png", (L + 4.0, 1.0, 2.2), (L * 0.45, -D0 - 1.0, 3.6), lens=16)
    PN.render("poi_classes_close.png", (4.0 * W, -0.5, 1.7), (4.0 * W, D0, 2.6), lens=14)      # straight on: eatery / office / hotel lots

main()
scene()
