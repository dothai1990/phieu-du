"""Parked motorbikes: shared library bikes.glb (nodes Bike_<t> detailed, BikeLod_<t> far) + close-up previews.
Run (one Blender at a time, see data/work/.blender.lock):
  blender -b -t 3 --python pipeline/build_bikes.py -- [--out data/work/bikes/bikes.glb] [--preview]
--out: where bikes.glb goes (default data/work/bikes/bikes.glb; the integrated build writes web/assets/bikes.glb). --preview: Eevee shots
data/preview/bikes_all.png (top row detailed, bottom row LOD, each in a palette colour) + bikes_<t>.png (3/4 close-up, 1.6 m eye height).
Materials: "bike_paint" (body, near-white vertex colours -> tinted per instance in bikes.js) and "bike_rest" (real vertex colours)."""
import math, os, sys
import bpy, bmesh

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import citygen as C            # noqa: E402
import bikes as BK             # noqa: E402

ROOT = os.path.dirname(HERE)
MATS = {}


def mat(name, preview_tint=None):
    key = (name, preview_tint)
    if key in MATS:
        return MATS[key]
    m = bpy.data.materials.new("bike_" + ("paint" if name == "paint" else "rest") + ("" if preview_tint is None else "_pv%d" % len(MATS)))
    m.use_nodes = True
    nt = m.node_tree; bs = nt.nodes["Principled BSDF"]
    ca = nt.nodes.new("ShaderNodeVertexColor")
    if preview_tint is not None:                 # preview only: multiply like three's instanceColor
        mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "MULTIPLY"; mix.inputs[0].default_value = 1.0
        nt.links.new(ca.outputs["Color"], mix.inputs[6]); mix.inputs[7].default_value = preview_tint
        nt.links.new(mix.outputs[2], bs.inputs["Base Color"])
    else:
        nt.links.new(ca.outputs["Color"], bs.inputs["Base Color"])
    paint = name == "paint"
    bs.inputs["Roughness"].default_value = 0.32 if paint else 0.55
    bs.inputs["Metallic"].default_value = 0.1 if paint else 0.25
    m.use_backface_culling = False
    MATS[key] = m
    return m


def soup_obj(name, S, loc=(0, 0, 0), tint=None, smooth=True):
    me = bpy.data.meshes.new(name)
    nv = len(S.pos)
    me.from_pydata([tuple(p) for p in S.pos], [], [(3 * i, 3 * i + 1, 3 * i + 2) for i in range(nv // 3)])
    ca = me.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
    for i, c in enumerate(S.col):
        ca.data[i].color = (c[0] / 255.0, c[1] / 255.0, c[2] / 255.0, 1.0)
    used = sorted(set(S.mat))
    for mi in used:
        nm = C.MATS[mi]
        me.materials.append(mat("paint" if nm == "paint" else "rest", tint if nm == "paint" else None))
    idx = {mi: k for k, mi in enumerate(used)}
    for i, p in enumerate(me.polygons):
        p.material_index = idx[S.mat[i]]
    if smooth:
        bm = bmesh.new(); bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
        bm.to_mesh(me); bm.free()
        for p in me.polygons:
            p.use_smooth = True
        me.set_sharp_from_angle(angle=math.radians(40))
    ob = bpy.data.objects.new(name, me); ob.location = loc
    bpy.context.scene.collection.objects.link(ob)
    return ob


def export(objs, path):
    for o in bpy.context.scene.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    props = bpy.ops.export_scene.gltf.get_rna_type().properties.keys()
    kw = dict(filepath=path + ".tmp.glb", export_format="GLB", use_selection=True, export_apply=False, export_yup=True, export_materials="EXPORT",
              export_cameras=False, export_lights=False, export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
              export_draco_position_quantization=14, export_draco_normal_quantization=10, export_draco_color_quantization=8,
              export_vertex_color="ACTIVE", export_all_vertex_colors=True, export_attributes=True)
    bpy.ops.export_scene.gltf(**{k: v for k, v in kw.items() if k in props})
    os.replace(path + ".tmp.glb", path)


def srgb_lin(c):
    f = lambda v: (v / 255.0) / 12.92 if v <= 10 else ((v / 255.0 + 0.055) / 1.055) ** 2.4
    return (f(c[0]), f(c[1]), f(c[2]), 1.0)


def setup(res):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    MATS.clear()
    sc = bpy.context.scene
    eng = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    sc.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in eng else "BLENDER_EEVEE"
    sc.render.resolution_x, sc.render.resolution_y = res
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.62, 0.72, 0.85, 1); w.node_tree.nodes["Background"].inputs[1].default_value = 0.9
    sun = bpy.data.lights.new("sun", "SUN"); sun.energy = 3.2; so = bpy.data.objects.new("sun", sun)
    so.rotation_euler = (math.radians(50), 0, math.radians(210)); sc.collection.objects.link(so)
    gm = bpy.data.meshes.new("g"); gm.from_pydata([(-40, -40, 0), (40, -40, 0), (40, 40, 0), (-40, 40, 0)], [], [(0, 1, 2, 3)])
    g = bpy.data.objects.new("g", gm); sc.collection.objects.link(g)
    gmat = bpy.data.materials.new("ground"); gmat.use_nodes = True
    gmat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.42, 0.4, 0.37, 1); gm.materials.append(gmat)
    return sc


def shoot(sc, path, eye, target, lens=40):
    cam = bpy.data.cameras.new("c"); cam.lens = lens
    co = bpy.data.objects.new("c", cam); sc.collection.objects.link(co); co.location = eye
    d = [target[i] - eye[i] for i in range(3)]
    co.rotation_euler = (math.atan2(math.hypot(d[0], d[1]), -d[2]), 0, math.atan2(d[1], d[0]) - math.pi / 2)
    sc.camera = co; sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(co)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = argv[argv.index("--out") + 1] if "--out" in argv else os.path.join(ROOT, "data", "work", "bikes", "bikes.glb")
    out = out if os.path.isabs(out) else os.path.join(ROOT, out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    setup((640, 360))
    objs = []
    for pre, lib in (("Bike_", BK.LIB), ("BikeLod_", BK.LIB_LO)):
        for t, fn in lib.items():
            S = fn()
            ob = soup_obj(pre + t, S, smooth=(pre == "Bike_"))
            objs.append(ob)
            print("BIKE", pre + t, len(ob.data.polygons), "tris")
    export(objs, out)
    print("BIKES_GLB", out, os.path.getsize(out), "bytes")
    if "--preview" in argv:
        pv = os.path.join(ROOT, "data", "preview"); os.makedirs(pv, exist_ok=True)
        types = list(BK.LIB)
        sc = setup((1920, 720))
        for k, t in enumerate(types):
            x = (k - (len(types) - 1) / 2) * 1.6
            pal = BK.SPEC[t]["pal"]
            ob = soup_obj("pv_" + t, BK.LIB[t](), (x, 1.4, 0), tint=srgb_lin(pal[k % len(pal)]))
            ob.rotation_euler = (0, 0, math.radians(90))                     # front toward +y (away from the camera row), side view from -x
            ob2 = soup_obj("pvl_" + t, BK.LIB_LO[t](), (x, -1.4, 0), tint=srgb_lin(pal[(k + 1) % len(pal)]), smooth=False)
            ob2.rotation_euler = (0, 0, math.radians(90))
        shoot(sc, os.path.join(pv, "bikes_all.png"), (5.5, -11.0, 3.2), (0, 0, 0.5), lens=30)
        for k, t in enumerate(types):
            x = (k - (len(types) - 1) / 2) * 1.6
            shoot(sc, os.path.join(pv, "bikes_%s.png" % t), (x + 2.2, 1.4 - 1.6, 1.6), (x, 1.4, 0.6), lens=40)
        # a parked row as in the street: 7 bikes 0.8 m apart, perpendicular to a kerb line, mixed types/colours
        sc = setup((1600, 900))
        for i in range(7):
            t = types[(i * 5) % len(types)]; pal = BK.SPEC[t]["pal"]
            ob = soup_obj("row%d" % i, BK.LIB[t](), (i * 0.8 - 2.4, 0, 0), tint=srgb_lin(pal[i % len(pal)]))
            ob.rotation_euler = (0, 0, math.radians(90 + (6 if i % 3 == 0 else -4)))
        shoot(sc, os.path.join(pv, "bikes_row.png"), (1.5, -4.2, 1.7), (0, 0.3, 0.55), lens=32)
    print("BIKES_DONE")


main()
