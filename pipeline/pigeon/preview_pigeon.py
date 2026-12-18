# Executed by pipeline/landmarks/preview.py (shares its helpers): poses the re-imported pigeon.glb and renders check images.
bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, "web", "assets", "pigeon.glb"))
setup_world(ground=False)
setup_view()
bpy.ops.mesh.primitive_plane_add(size=3, location=(0, 0, 0))
g = bpy.context.object
gm = bpy.data.materials.new("G")
gm.use_nodes = True
gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.35, 0.33, 0.30, 1)
g.data.materials.append(gm)
arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
print("ACTIONS", [a.name for a in bpy.data.actions], "ARM", arm.name)
sel = [x for x in sys.argv[sys.argv.index("--") + 1:] if x != "pigeon"]
POSES = [("Idle", 0), ("Walk", 0), ("Walk", 6), ("Flap", 0), ("Flap", 3), ("Glide", 0), ("Land", 6), ("Land", 15)]
mid = Vector((0, 0, 0.13))
for name, fr in POSES:
    act = bpy.data.actions.get(name)
    if not act:
        print("MISSING", name)
        continue
    arm.animation_data_create()
    arm.animation_data.action = act
    if hasattr(arm.animation_data, "action_slot") and act.slots:
        arm.animation_data.action_slot = act.slots[0]
    sc.frame_set(fr)
    bpy.context.view_layer.update()
    wide = name in ("Flap", "Glide", "Land")
    for view, cp in (("side", (0.9, 0.0, 0.16)), ("top", (0.001, -0.05, 1.0)), ("front", (0.0, 0.9, 0.2))):
        if not wide and view == "top":
            continue
        render(os.path.join(PREV, "pigeon_%s%d_%s.png" % (name, fr, view)), mid + Vector(cp), mid, 60, (900, 600))
