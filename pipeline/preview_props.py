"""Close-up Eevee previews of the real small-object models (propmodels.py) -> data/preview/props_*.png.
Run: blender -b -t 3 --python pipeline/preview_props.py   (no city data needed; builds meshes straight from the soups, welded + smoothed like step_props).
Outputs: props_all.png (top row new Prop_<t>, bottom row old PropLod_<t>), props_<t>.png per type, props_facade.png (wall AC, signs, awning, hood, pots)."""
import math, os, sys, random
import bpy, bmesh

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import citygen as C          # noqa: E402
import rooftop as RP         # noqa: E402
import propmodels as PM      # noqa: E402
import neardetail as ND      # noqa: E402
import signage as SG         # noqa: E402
from prim import Fr          # noqa: E402

OUT = os.path.join(os.path.dirname(HERE), "data", "preview")
os.makedirs(OUT, exist_ok=True)
MATS = {}


def mat(name):
    if name in MATS:
        return MATS[name]
    m = bpy.data.materials.new("pv_" + name); m.use_nodes = True
    nt = m.node_tree; bs = nt.nodes["Principled BSDF"]
    ca = nt.nodes.new("ShaderNodeVertexColor"); nt.links.new(ca.outputs["Color"], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = {"iron": 0.45, "cloth": 0.95}.get(name, 0.65)
    bs.inputs["Metallic"].default_value = 0.35 if name == "iron" else 0.0
    m.use_backface_culling = name not in ("iron", "cloth")
    MATS[name] = m
    return m


def soup_obj(name, S, loc=(0, 0, 0), smooth=True):
    me = bpy.data.meshes.new(name)
    nv = len(S.pos)
    me.from_pydata([tuple(p) for p in S.pos], [], [(3 * i, 3 * i + 1, 3 * i + 2) for i in range(nv // 3)])
    ca = me.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
    for i, c in enumerate(S.col):
        ca.data[i].color = (c[0] / 255.0, c[1] / 255.0, c[2] / 255.0, 1.0)
    names = C.MATS
    used = sorted(set(S.mat))
    for mi in used:
        me.materials.append(mat(names[mi]))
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


def setup(res=(1280, 720)):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    MATS.clear()
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items] else "BLENDER_EEVEE"
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.view_settings.view_transform = "AgX" if "AgX" in [v.identifier for v in sc.view_settings.bl_rna.properties["view_transform"].enum_items] else "Filmic"
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.62, 0.72, 0.85, 1); w.node_tree.nodes["Background"].inputs[1].default_value = 0.9
    sun = bpy.data.lights.new("sun", "SUN"); sun.energy = 3.2; so = bpy.data.objects.new("sun", sun)
    so.rotation_euler = (math.radians(52), 0, math.radians(200)); sc.collection.objects.link(so)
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
    types = list(RP.LIB.keys())
    sc = setup((1920, 720))
    for k, t in enumerate(types):
        x = (k - (len(types) - 1) / 2) * 3.0
        soup_obj("Prop_" + t, RP.LIB[t](), (x, 1.8, 0))
        soup_obj("PropLod_" + t, RP.LIB_LO[t](), (x, -2.2, 0), smooth=False)
    shoot(sc, os.path.join(OUT, "props_all.png"), (0, -26, 9), (0, 0, 1.0), lens=30)
    for k, t in enumerate(types):                                         # one close-up each (camera in front-left, 3/4 view)
        x = (k - (len(types) - 1) / 2) * 3.0
        h = 2.2 if t in ("antenna",) else 1.0
        dist = 5.5 if t in ("antenna", "laundry") else 3.4
        shoot(sc, os.path.join(OUT, "props_%s.png" % t), (x + dist * 0.55, 1.8 - dist, 1.5 + h * 0.6), (x, 1.8, h * 0.8 if t != "antenna" else 2.6), lens=45)
    # facade parts on a plain wall
    sc = setup((1600, 900))
    N = C.Soup(); f = Fr((0.0, 0.0), (12.0, 0.0))                         # wall along +x, outward normal = -y (toward the camera)
    wm = bpy.data.meshes.new("wall"); wm.from_pydata([(0, 0, 0), (12, 0, 0), (12, 0, 8), (0, 0, 8)], [], [(0, 1, 2, 3)])
    wo = bpy.data.objects.new("wall", wm); sc.collection.objects.link(wo)
    wmat = bpy.data.materials.new("wallm"); wmat.use_nodes = True
    wmat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.75, 0.68, 0.55, 1); wm.materials.append(wmat)
    rs = random.Random(5)
    ND.ac_unit(N, f, 2.0, 4.4); ND.ac_unit(N, f, 9.0, 4.6); ND.ac_unit(N, f, 9.6, 7.4)
    ND.awning(N, f, 0.6, 4.2, 3.2, random.Random(3))
    ND.blade_sign(N, f, 5.0, 3.0, random.Random(4))
    SG.sign_stack(N, f, 6.0, 11.0, 3.9, None, rs, SG.BOARD)
    PM.shutter_hood(N, f, 6.2, 10.8, 2.7)
    for k, u in enumerate((1.0, 1.6, 2.4)):
        x, y, _ = f.P(u, 0.45, 0.0)
        SG.pot(N, x, y, 0.0, 0.16 + 0.03 * k, 0.3 + 0.05 * k, SG.POT[k], n=10)
    soup_obj("facade", N, smooth=False)
    shoot(sc, os.path.join(OUT, "props_facade.png"), (2.0, -9.5, 2.2), (6.0, 0.0, 3.6), lens=32)
    shoot(sc, os.path.join(OUT, "props_facade_close.png"), (3.6, -2.4, 4.0), (2.0, 0.0, 4.4), lens=35)
    print("PREVIEW_DONE")


def test_glb(out):
    """Real props.glb (build_city.step_props path: materials, weld/smooth, PropLod_ nodes) written to `out`, never web/assets.
    build_city.py runs main() at import, so its source is exec'd without that last call."""
    src = open(os.path.join(HERE, "build_city.py"), encoding="utf-8").read()
    src = src[:src.rstrip().rfind("\nmain()")]
    ns = {"__name__": "build_city_lib", "__file__": os.path.join(HERE, "build_city.py")}
    exec(compile(src, "build_city.py", "exec"), ns)
    ns["WORK"] = os.path.dirname(out)
    os.environ["PROPS_OUT"] = out
    ns["step_props"]()
    print("GLB_DONE", out, os.path.getsize(out))


if "--glb" in sys.argv:
    test_glb(os.path.abspath(sys.argv[sys.argv.index("--glb") + 1]))
else:
    main()
