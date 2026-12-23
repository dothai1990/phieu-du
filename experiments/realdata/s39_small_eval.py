"""Round 3: Google-cal / GBA-cal vs shadow height on small houses (20-80 m2, conf low) and the visually accepted rows; patch offset into calib file."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from evallib import *
C = json.load(open(os.path.join(ROOT, "data/raw/heights/calib_hanoi.json"), encoding="utf8"))
R = {r["id"]: r for r in json.load(open(os.path.join(OUT, "v2_table.json"), encoding="utf8"))}
G = json.load(open(os.path.join(OUT, "v2_google.json")))
gcal = lambda g: min(120, max(7.2, 1.81 + 0.80 * g)); bcal = lambda x: min(120, max(7.2, 0.56 + 0.76 * x))
res = {}
for name, sel in (("small_all_low", lambda c: True), ("small_medium", lambda c: c["conf"] == "medium")):
    rows = [c for c in C["rows"] if sel(c)]
    g = [(gcal(G[str(c["osm_id"])]["g_h"]), c["height_m"]) for c in rows if G.get(str(c["osm_id"]), {}).get("g_h") is not None and G[str(c["osm_id"])]["g_pres"] >= .3]
    b = [(bcal(R[c["osm_id"]]["gba_h"]), c["height_m"]) for c in rows if R[c["osm_id"]]["gba_h"] is not None and R[c["osm_id"]]["gba_iou"] >= .4]
    gu = [(G[str(c["osm_id"])]["g_h"], c["height_m"]) for c in rows if G.get(str(c["osm_id"]), {}).get("g_h") is not None and G[str(c["osm_id"])]["g_pres"] >= .3]
    gs = [(gcal(G[str(c["osm_id"])]["g_h"]) + 1.0, c["height_m"]) for c in rows if G.get(str(c["osm_id"]), {}).get("g_h") is not None and G[str(c["osm_id"])]["g_pres"] >= .3]
    res[name] = {"google_raw": metrics(*zip(*gu)) if gu else None, "google_cal": metrics(*zip(*g)) if g else None,
                 "google_cal_plus1": metrics(*zip(*gs)) if gs else None, "gba_cal": metrics(*zip(*b)) if b else None}
    print(name, json.dumps(res[name]))
C["size_class_offset_m"] = {"20-80": 0.0, "80-600": 0.0, "note": "no small-house offset: shadow check shows Google-cal minus shadow is the same (-1.5..-2.6 m) for 20-40, 40-80, 80-150, 150-600 m2 classes; relative small-vs-mid difference <= 1 m, inside noise"}
C["eval_vs_shadow"] = res
json.dump(C, open(os.path.join(ROOT, "data/raw/heights/calib_hanoi.json"), "w", encoding="utf8"), indent=0)
