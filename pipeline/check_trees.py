"""Check infill trees: facade distance >= 2.6 m and tree spacing >= 12 m. python pipeline/check_trees.py  (needs data/work/prep.pkl + trees_debug.json)"""
import json, math, os, pickle, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import osmdata as O
d = json.load(open(os.path.join(ROOT, "data", "work", "trees_debug.json")))
P = pickle.load(open(os.path.join(ROOT, "data", "work", "prep.pkl"), "rb"))
rings = [b["ring"] for b in P["buildings"]]
inf = [t for t in d if t["src"] == "infill"]
md = min(min(O.ring_dist((t["x"], -t["z"]), r) for r in rings) for t in inf)   # scene z = -blender y
sp = min(math.hypot(p["x"] - q["x"], p["z"] - q["z"]) for i, p in enumerate(inf) for q in inf[:i])
print("infill", len(inf), "min facade %.2f m (>=2.6)" % md, "min spacing %.2f m (>=12)" % sp)
sys.exit(0 if md >= 2.6 and sp >= 12 else 1)
