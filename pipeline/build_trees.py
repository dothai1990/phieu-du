"""Tree step without Blender and without touching city.glb: placement -> web/assets/trees.json; optional library rebuild.
  python pipeline/build_trees.py            # trees.json only (needs data/work/prep.pkl from build_city 'prep')
  python pipeline/build_trees.py --lib      # also treegen.py (trees_models.glb + web/assets/trees/*)
Then: python pipeline/write_manifest.py && python setup/make_data_manifest.py"""
import collections, json, os, pickle, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import geo, trees as T  # noqa: E402

ROOT = os.path.dirname(HERE)
ASSETS = os.path.join(ROOT, "web", "assets")
x0, y0 = geo.to_blender(geo.BBOX[0], geo.BBOX[1])[:2]
x1, y1 = geo.to_blender(geo.BBOX[2], geo.BBOX[3])[:2]
BOUNDS = (x0, y0, x1, y1)


def main():
    try:
        import ctypes
        ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)  # BELOW_NORMAL
    except Exception:
        pass
    if "--lib" in sys.argv:
        import treegen
        treegen.main()
    P = pickle.load(open(os.path.join(ROOT, "data", "work", "prep.pkl"), "rb"))
    lst, n_osm = T.place_trees(P["lake"], P["roads"], P["buildings"], P["green"], BOUNDS)
    print("trees", len(lst), "osm", n_osm)
    print("by species", dict(collections.Counter(t["s"] for t in lst)))
    print("by rule", dict(collections.Counter(t["rule"] for t in lst)))
    out = {"trees": [{k: v for k, v in t.items() if k not in ("src", "rule")} for t in lst],
           "info": "x,z scene metres (+X east, -Z north), y ground, h height m, r crown radius m, s species id, v variant index of that species, yaw rad (rotation about +Y; lean toward water already applied) in trees_models.glb nodes <s>_v<v>; scale = h / variant H (assets/trees/lib.json)"}
    tmp = os.path.join(ASSETS, "trees.json.tmp")
    json.dump(out, open(tmp, "w", newline="\n"), separators=(",", ":"))  # LF like the repo
    os.replace(tmp, os.path.join(ASSETS, "trees.json"))
    json.dump([{"x": t["x"], "z": t["z"], "s": t["s"], "src": t["src"], "rule": t["rule"]} for t in lst],
              open(os.path.join(ROOT, "data", "work", "trees_debug.json"), "w"))


if __name__ == "__main__":
    main()
