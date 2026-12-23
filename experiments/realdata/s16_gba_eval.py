"""Round 2 / step 2: GBA LoD1 accuracy vs OSM truth (157 buildings), calibration, comparison with the current guess rule (zone.py)."""
import json, os, sys, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "pipeline"))
from common import *
from evallib import *
import numpy as np
import zone as Z

R = json.load(open(os.path.join(OUT, "v2_table.json"), encoding="utf8"))
T = [r for r in R if r["truth_h"]]
tr_ = [r for r in T if not r["val"]]; va = [r for r in T if r["val"]]
print("truth", len(T), "train", len(tr_), "val", len(va))
res = {}


def exp_guess(r, K=40):
    """expected metrics of the seeded guess rule over K different seeds (the rule is random per building)."""
    hs = []
    for k in range(K):
        lv, h, s = Z.levels_of({"id": r["id"] * 1000 + k, "tags": {}, "ring": r["ring"]})
        hs.append(h)
    return float(np.mean(hs))


def rep(name, rows, getp):
    rr = [r for r in rows if getp(r) is not None]
    m = metrics([getp(r) for r in rr], [r["truth_h"] for r in rr])
    res[name] = m
    print(f"{name:42s}", m)
    return rr


print("--- all truth: current guess rule (actual seeds)")
rep("guess_all", T, lambda r: r["guess_h"])
rep("guess_val", va, lambda r: r["guess_h"])
for c in ("small", "mid", "large"):
    rep("guess_" + c, [r for r in T if r["cls"] == c], lambda r: r["guess_h"])
print("--- GBA IoU>=.4 (all truth)")
M = [r for r in T if r["gba_iou"] >= .4]
rep("gba_raw_all", M, lambda r: r["gba_h"])
rep("guess_on_same", M, lambda r: r["guess_h"])
for c in ("small", "mid", "large"):
    rep("gba_raw_" + c, [r for r in M if r["cls"] == c], lambda r: r["gba_h"])
    rep("guess_same_" + c, [r for r in M if r["cls"] == c], lambda r: r["guess_h"])
print("--- GBA cover>=.5 (relaxed match), truth")
M2 = [r for r in T if r["gba_cover"] >= .5]
rep("gbaC_raw_all", M2, lambda r: r["gba_c_h"])
# calibration: linear on train, eval val ; also LOO over all matched
trm = [r for r in tr_ if r["gba_iou"] >= .4]; vam = [r for r in va if r["gba_iou"] >= .4]
a, b = fit_lin([r["gba_h"] for r in trm], [r["truth_h"] for r in trm])
print("linear fit (train) truth = %.2f + %.3f*gba  (n=%d)" % (a, b, len(trm)))
res["lin_ab"] = [a, b]
rep("gba_raw_val", vam, lambda r: r["gba_h"])
rep("gba_lin_val", vam, lambda r: a + b * r["gba_h"])
rep("guess_val_same", vam, lambda r: r["guess_h"])
# bias-only (mean shift) and per-class shift
bias = float(np.median([r["truth_h"] - r["gba_h"] for r in trm]))
rep("gba_shift_val", vam, lambda r: r["gba_h"] + bias)
print("median shift", bias)
res["shift"] = bias
cs = {c: float(np.median([r["truth_h"] - r["gba_h"] for r in trm if r["cls"] == c] or [0])) for c in ("small", "mid", "large")}
print("per-class shift", cs, {c: sum(1 for r in trm if r["cls"] == c) for c in cs})
rep("gba_clsshift_val", vam, lambda r: r["gba_h"] + cs[r["cls"]])
# LOO CV over all matched truth (more stable than the 30 % split)
loo = []
for i, r in enumerate(M):
    rest = [x for j, x in enumerate(M) if j != i]
    aa, bb = fit_lin([x["gba_h"] for x in rest], [x["truth_h"] for x in rest])
    loo.append(aa + bb * r["gba_h"])
res["gba_lin_LOO"] = metrics(loo, [r["truth_h"] for r in M]); print("gba_lin_LOO", res["gba_lin_LOO"])
# full-fit
a2, b2 = fit_lin([r["gba_h"] for r in M], [r["truth_h"] for r in M]); res["lin_full"] = [a2, b2]; print("full fit", a2, b2)
# by true floors: bias vs truth floors
for lo, hi in ((1, 3), (4, 5), (6, 8), (9, 40)):
    s = [r for r in M if lo <= floors(r["truth_h"]) <= hi]
    if s: print("truth floors %d-%d n=%d  gba mean %.1f truth mean %.1f" % (lo, hi, len(s), np.mean([r["gba_h"] for r in s]), np.mean([r["truth_h"] for r in s])))
# expected guess over seeds
eg = [exp_guess(r) for r in M]
res["guess_expected_seeds_mean_on_same"] = metrics(eg, [r["truth_h"] for r in M]); print("guess (mean of 40 seeds, point est.)", res["guess_expected_seeds_mean_on_same"])
# GBA 'var' as confidence
v = np.array([r["gba_var"] for r in M]); e = np.array([abs(r["gba_h"] - r["truth_h"]) for r in M])
print("corr(var, abs err)", np.corrcoef(v, e)[0, 1].round(2))
json.dump(res, open(os.path.join(OUT, "v2_gba_stats.json"), "w"), indent=1)
