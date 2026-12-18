"""Enable BlenderGIS headless and check its modules import (run: blender -b --python pipeline/bgis_check.py)."""
import bpy, addon_utils, sys, importlib
print("BLENDER", bpy.app.version_string, "scripts", bpy.utils.script_paths())
try:
    m = addon_utils.enable("BlenderGIS", default_set=True, persistent=True)
    print("ENABLED", m)
except Exception as e:
    print("ENABLE FAIL", e)
for mod in ["BlenderGIS.core.proj.srs", "BlenderGIS.core.basemaps", "BlenderGIS.operators.io_import_osm", "BlenderGIS.core.georaster"]:
    try:
        importlib.import_module(mod); print("OK ", mod)
    except Exception as e:
        print("ERR", mod, type(e).__name__, e)
bpy.ops.wm.save_userpref()
