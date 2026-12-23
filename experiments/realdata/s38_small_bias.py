"""Round 3: use the (noisy, but size-independent-calibrated) shadow height as a second opinion over many buildings to
estimate the size-class BIAS of Google-calibrated / GBA-calibrated heights, and write data/raw/heights/calib_hanoi.json.
Shadow height: h_s = a + b L (s37 lin fit on OSM truth, valid range 6-30 m). Only buildings with good shadows, L 3-17 m.
Visual QC of sheet out/v3_qc_0.png: ACCEPT ids below (shadow on open ground, edge clear); rest of sheet rejected
(shadow cast BY a taller neighbour onto the target, unmapped roofs west of the target, tree canopy)."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from evallib import *
import numpy as np

ACCEPT = {1355430151: "red roof, shadow on grey ground W", 1365835369: "red roof, shadow W onto lower yard", 1231587828: "shadow on tan courtyard W"}
F = json.load(open(os.path.join(OUT, "v3_shadow_fit.json"))); a, b = F["a"], F["b"]
S = json.load(open(os.path.join(OUT, "v3_shadow.json")))["res"]
R = {str(r["id"]): r for r in json.load(open(os.path.join(OUT, "v2_table.json"), encoding="utf8"))}
G = json.load(open(os.path.join(OUT, "v2_google.json")))
from s36_shadow_cal import good

gcal = lambda g: min(120, max(7.2, 1.81 + 0.80 * g))
bcal = lambda x: min(120, max(7.2, 0.56 + 0.76 * x))
rows = []
for k, s in S.items():
    r = R.get(k)
    if not r or not good(s) or not (3 <= s["L"] <= 17):
        continue
    g = G.get(k, {})
    rows.append({"id": k, "A": r["area"], "hs": a + b * s["L"], "L": s["L"], "truth": r["truth_h"],
                 "g": gcal(g["g_h"]) if g.get("g_h") is not None and (g.get("g_pres") or 0) >= .3 else None,
                 "b": bcal(r["gba_h"]) if r["gba_h"] is not None and r["gba_iou"] >= .4 else None})
out = {"fit": F, "classes": {}}
print(f"shadow fit h = {a:.2f} + {b:.2f} L (LOO on truth: {F['loo_lin']})")
for lo, hi in ((20, 40), (40, 80), (80, 150), (150, 600), (600, 1e9)):
    c = [x for x in rows if lo <= x["A"] < hi]
    dg = [x["g"] - x["hs"] for x in c if x["g"]]; db = [x["b"] - x["hs"] for x in c if x["b"]]
    rawg = [x["g"] for x in c if x["g"]]
    rec = {"n": len(c), "n_g": len(dg), "med_gcal_minus_shadow": round(float(np.median(dg)), 2) if dg else None,
           "mean_gcal_minus_shadow": round(float(np.mean(dg)), 2) if dg else None, "n_gba": len(db),
           "med_gbacal_minus_shadow": round(float(np.median(db)), 2) if db else None,
           "med_shadow_h": round(float(np.median([x["hs"] for x in c])), 1) if c else None, "med_gcal": round(float(np.median(rawg)), 1) if rawg else None}
    out["classes"][f"{lo}-{int(min(hi, 99999))}"] = rec; print(lo, hi, rec)
# reference: same comparison on truth rows (google_cal - truth) and (shadow - truth)
t = [x for x in rows if x["truth"] and 6 <= x["truth"] <= 30]
out["truth_ref"] = {"n": len(t), "med_gcal_minus_truth": round(float(np.median([x["g"] - x["truth"] for x in t if x["g"]])), 2),
                    "med_shadow_minus_truth": round(float(np.median([x["hs"] - x["truth"] for x in t])), 2)}
print("truth ref", out["truth_ref"])
json.dump(out, open(os.path.join(OUT, "v3_small_bias.json"), "w"), indent=1)

# calib file for agent A: visually accepted = medium; other small (20-80 m2) automated shadow cases = low (statistics only)
cal = []
for x in rows:
    if not (20 <= x["A"] <= 80) or x["truth"]:
        continue
    oid = int(x["id"]); acc = oid in ACCEPT
    cal.append({"osm_id": oid, "floors": int(floors(x["hs"])), "height_m": round(x["hs"], 1), "method": "shadow_esri_z19_2025-06-01",
                "evidence": {"shadow_len_m": x["L"], "fit": f"h={a:.2f}+{b:.2f}*L", "img": "experiments/realdata/cache/esri_z19_mosaic.png",
                             "qc_sheet": "experiments/realdata/out/v3_qc_0.png" if acc else None, "note": ACCEPT.get(oid)},
                "conf": "medium" if acc else "low", "area_m2": round(x["A"], 1)})
os.makedirs(os.path.join(ROOT, "data", "raw", "heights"), exist_ok=True)
p = os.path.join(ROOT, "data", "raw", "heights", "calib_hanoi.json")
json.dump({"_readme": "Round-3 small tube-house calibration set (docs/research/realdata_feasibility.md 'Vong 3'). conf=low rows are "
                      "automated shadow estimates (MAE ~3.8 m / 1.2 floors on OSM truth): use ONLY for class-level bias, never to override "
                      "a single house. size_class_offset_m = recommended additive correction to google-calibrated height by footprint area.",
           "size_class_offset_m": out.get("offset"), "rows": cal}, open(p + ".tmp", "w"), indent=0)
os.replace(p + ".tmp", p)
print("calib rows", len(cal), "medium", sum(c["conf"] == "medium" for c in cal))
