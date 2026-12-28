"""Build only the iconic buildings (iconic.py) -> data/work/landmarks/iconic.glb + check renders.

Run: blender -b -t 3 --python pipeline/landmarks/build_iconic.py -- [--no-preview] [Node ...]
Out: $ICONIC_OUT (default data/work/landmarks/iconic.glb, Draco), <out>_stats.json (tris per node, bytes),
     data/preview/landmark_<Node>.png (Cycles CPU, 3/4 view from the main facade side).
Full game build: build_landmarks.py also calls iconic.build_all() (one landmarks.glb).
"""
import json
import math
import os
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bl_common as C  # noqa: E402
import iconic  # noqa: E402

ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ONLY = [a for a in ARGS if not a.startswith('--')] or None
OUT = os.environ.get('ICONIC_OUT', os.path.join(C.ROOT, 'data', 'work', 'landmarks', 'iconic.glb'))
PREV = os.path.join(C.ROOT, 'data', 'preview')
# camera side for the check render (Blender x east, y north) = the main facade direction used in iconic.py
FRONT = {'NhaHatLon': (-1, 0.25), 'NhaThoLon': (1, -0.1), 'BuuDienHN': (-1, 0), 'TrangTienPlaza': (-1, 1), 'UBNDHaNoi': (-1, 0.1),
         'NganHangNN': (-1, 1), 'BacBoPhu': (1, 0), 'Metropole': (-1, 0), 'ThapHoaPhong': (-1, 0.3), 'DenBaKieu': (-1, 0),
         'ToaAnToiCao': (0, 1), 'BuuDienLeThach': (0, 1),
         'LyThaiToStatue': (-1, 0), 'LeThaiToMonument': (1, 0), 'Nha48HangNgang': (0.9, 0.43), 'ChuaLyTrieu': (0.92, 0.39)}
CLOSE = {'Nha48HangNgang': 15.0, 'ChuaLyTrieu': 20.0}   # close-up on the front face (deep narrow lot / small gate)


def tris_of(root):
    return sum(len(p.vertices) - 2 for o in root.children if o.type == 'MESH' for p in o.data.polygons)


def previews(roots):
    sc = bpy.context.scene
    # game look (main, 2026-12-24): HDRI DaySkyHDRI067B, warm sun 0xffe2bc at azimuth 110 deg / elevation 39.3 deg, env 1.1
    w = bpy.data.worlds.new('W')
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    hdri = os.path.join(C.ROOT, 'data', 'raw', 'hdri_survey', 'exr', 'DaySkyHDRI067B_1K.exr')
    if os.path.exists(hdri):
        env = nt.nodes.new('ShaderNodeTexEnvironment')
        env.image = bpy.data.images.load(hdri)
        nt.links.new(env.outputs['Color'], nt.nodes['Background'].inputs['Color'])
        nt.nodes['Background'].inputs['Strength'].default_value = 0.55
    else:
        nt.nodes['Background'].inputs['Color'].default_value = (0.55, 0.65, 0.8, 1)
        nt.nodes['Background'].inputs['Strength'].default_value = 0.5
    sun = bpy.data.lights.new('Sun', 'SUN')
    sun.energy = 3.2
    sun.color = (1.0, 0.886, 0.737)
    sun.angle = math.radians(1.5)
    so = bpy.data.objects.new('Sun', sun)
    so.rotation_euler = (math.radians(90 - 39.3), 0, math.radians(180 - 110))
    sc.collection.objects.link(so)
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.exposure = -0.35
    bpy.ops.mesh.primitive_plane_add(size=4000, location=(0, 0, -0.02))
    g = bpy.context.object
    gm = bpy.data.materials.new('G')
    gm.use_nodes = True
    gm.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.28, 0.28, 0.27, 1)
    g.data.materials.append(gm)
    cam = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam'))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.lens = 26
    cam.data.clip_end = 3000
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = 24
    sc.cycles.use_denoising = True
    sc.render.threads_mode = 'FIXED'
    sc.render.threads = 3
    sc.render.resolution_x, sc.render.resolution_y = 1000, 650
    sc.render.image_settings.file_format = 'PNG'
    bpy.context.view_layer.update()
    for r in roots:
        pts = [o.matrix_world @ Vector(c) for o in r.children if o.type == 'MESH' for c in o.bound_box]
        lo = Vector((min(p.x for p in pts), min(p.y for p in pts), 0))
        hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
        ctr = (lo + hi) / 2
        diag = (hi - lo).length
        fx, fy = FRONT.get(r.name, (-1, 0))
        a = math.atan2(fy, fx) + math.radians(32)
        dist = max(diag * 0.95, 22.0)
        cam.location = (ctr.x + math.cos(a) * dist, ctr.y + math.sin(a) * dist, max(hi.z * 0.45, 1.7) + dist * 0.12)
        tgt = Vector((ctr.x, ctr.y, hi.z * 0.38))
        if r.name in CLOSE:                       # aim at the front plane of the bounds, from CLOSE metres
            fl = math.hypot(fx, fy)
            ext = max((p.x - ctr.x) * fx / fl + (p.y - ctr.y) * fy / fl for p in pts)
            tgt = Vector((ctr.x + fx / fl * ext, ctr.y + fy / fl * ext, hi.z * 0.38))
            dist = CLOSE[r.name]
            cam.location = (tgt.x + math.cos(a) * dist, tgt.y + math.sin(a) * dist, 1.7 + dist * 0.12)
        cam.rotation_euler = (tgt - cam.location).to_track_quat('-Z', 'Y').to_euler()
        sc.render.filepath = os.path.join(PREV, 'landmark_%s.png' % r.name)
        bpy.ops.render.render(write_still=True)
        print('PREVIEW', sc.render.filepath, flush=True)


def main():
    C.lower_priority()
    C.reset_scene()
    bs = iconic.build_all(ONLY)
    if '--proc' in ARGS:                       # also the automatic tier (procedural.py), filtered by the same node list
        import procedural
        bs += procedural.build_all(os.environ.get('LANDMARKS_REGION', 'ha-noi'), skip=set(iconic.NODES), only=ONLY)
    roots = [B.finish()[0] for B in bs]
    bpy.context.view_layer.update()
    per = {r.name: tris_of(r) for r in roots}
    print('ICONIC_TRIS', sum(per.values()), json.dumps(per), flush=True)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    C.export_glb(OUT, draco=True)
    size = os.path.getsize(OUT)
    print('WROTE', OUT, size, flush=True)
    with open(OUT[:-4] + '_stats.json', 'w') as f:
        json.dump(dict(tris=per, total_tris=sum(per.values()), bytes=size), f, indent=1)
    if '--no-preview' not in ARGS:
        os.makedirs(PREV, exist_ok=True)
        previews(roots)


main()
