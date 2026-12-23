"""Round 2 / steps 3-4: Google 2.5D accuracy, calibration, blends, combo rule. Train/val split = 70/30 by id hash (+ 5-fold repeated CV for stability).
Out: out/v2_eval.json, out/v2_eval.log (via tee), out/v2_combo.json (per-building combo height for the whole bbox)"""
import json, os, sys, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from evallib import *
import numpy as np

R = json.load(open(os.path.join(OUT, "v2_table.json"), encoding="utf8"))
G = json.load(open(os.path.join(OUT, "v2_google.json")))
for r in R:
    g = G.get(str(r["id"]), {})
    r["g_h"] = g.get("g_h"); r["g_p90"] = g.get("g_p90"); r["g_pres"] = g.get("g_pres")
    r["gba_ok"] = r["gba_iou"] >= .4 and r["gba_h"] is not None
    r["g_ok"] = r["g_h"] is not None and (r["g_pres"] or 0) >= 0.3
T = [r for r in R if r["truth_h"]]
res = {}


def rep(name, rows, getp):
    rr = [r for r in rows if getp(r) is not None]
    m = metrics([getp(r) for r in rr], [r["truth_h"] for r in rr]); res[name] = m
    print(f"{name:34s}", m); return m


print("coverage: google ok", sum(r["g_ok"] for r in R), "of", len(R), "| gba ok", sum(r["gba_ok"] for r in R), "| either", sum(r["g_ok"] or r["gba_ok"] for r in R), "| both", sum(r["g_ok"] and r["gba_ok"] for r in R))
print("coverage by class (google/gba/either):")
for c in ("small", "mid", "large"):
    s = [r for r in R if r["cls"] == c]
    print("  ", c, len(s), round(100 * np.mean([r["g_ok"] for r in s])), round(100 * np.mean([r["gba_ok"] for r in s])), round(100 * np.mean([r["g_ok"] or r["gba_ok"] for r in s])))
print("coverage on truth set: google", sum(r["g_ok"] for r in T), "gba", sum(r["gba_ok"] for r in T), "both", sum(r["g_ok"] and r["gba_ok"] for r in T), "of", len(T))

print("--- RAW on truth (all)")
rep("google_raw_all", [r for r in T if r["g_ok"]], lambda r: r["g_h"])
rep("google_p90_all", [r for r in T if r["g_ok"]], lambda r: r["g_p90"])
rep("gba_raw_all", [r for r in T if r["gba_ok"]], lambda r: r["gba_h"])
B = [r for r in T if r["g_ok"] and r["gba_ok"]]
rep("google_raw_both", B, lambda r: r["g_h"]); rep("gba_raw_both", B, lambda r: r["gba_h"]); rep("guess_both", B, lambda r: r["guess_h"])
for c in ("small", "mid", "large"):
    s = [r for r in T if r["cls"] == c and r["g_ok"]]
    rep("google_raw_" + c, s, lambda r: r["g_h"])
print("corr google vs gba (matched, all bbox):", np.corrcoef([r["g_h"] for r in R if r["g_ok"] and r["gba_ok"]], [r["gba_h"] for r in R if r["g_ok"] and r["gba_ok"]])[0, 1].round(2),
      " n=", sum(r["g_ok"] and r["gba_ok"] for r in R))
print("mean heights all bbox: google", np.mean([r["g_h"] for r in R if r["g_ok"]]).round(1), "gba", np.mean([r["gba_h"] for r in R if r["gba_ok"]]).round(1), "guess", np.mean([r["guess_h"] for r in R]).round(1))


# ---------- models: functions fit(train) -> predictor(r) ----------
def X(r, kind):
    if kind == "g": return [1, r["g_h"]]
    if kind == "b": return [1, r["gba_h"]]
    if kind == "gb": return [1, r["g_h"], r["gba_h"]]


def avail(r, kind):
    return {"g": r["g_ok"], "b": r["gba_ok"], "gb": r["g_ok"] and r["gba_ok"]}[kind]


def fit(train, kind):
    tt = [r for r in train if avail(r, kind)]
    A = np.array([X(r, kind) for r in tt], float); y = np.array([r["truth_h"] for r in tt], float)
    w = np.ones(len(y))
    for _ in range(30):  # IRLS ~ LAD
        W = np.sqrt(w)[:, None]
        c = np.linalg.lstsq(A * W, y * W[:, 0], rcond=None)[0]
        w = 1 / np.maximum(np.abs(y - A @ c), .5)
    return c


def combo_pred(coefs, r, mode="best"):
    """best available calibrated source: gb (both) > b > g > None"""
    if avail(r, "gb") and "gb" in coefs: return float(np.dot(coefs["gb"], X(r, "gb"))), "gb"
    if avail(r, "b"): return float(np.dot(coefs["b"], X(r, "b"))), "b"
    if avail(r, "g"): return float(np.dot(coefs["g"], X(r, "g"))), "g"
    return None, None


def clamp(h, area):
    lo = 2 * FH + .6 if area < 150 else 2 * FH + .6
    return float(min(max(h, lo), 120))


trn = [r for r in T if not r["val"]]; val = [r for r in T if r["val"]]
cf = {k: fit(trn, k) for k in ("g", "b", "gb")}
print("coefs (train n=%d): " % len(trn), {k: [round(x, 3) for x in v] for k, v in cf.items()})
res["coefs_train"] = {k: [float(x) for x in v] for k, v in cf.items()}
print("--- VALIDATION (30 pct held out, n=%d truth)" % len(val))
rep("val_guess", val, lambda r: r["guess_h"])
rep("val_google_raw", [r for r in val if r["g_ok"]], lambda r: r["g_h"])
rep("val_google_cal", [r for r in val if r["g_ok"]], lambda r: float(np.dot(cf["g"], X(r, "g"))))
rep("val_gba_cal", [r for r in val if r["gba_ok"]], lambda r: float(np.dot(cf["b"], X(r, "b"))))
rep("val_gb_cal(both)", [r for r in val if avail(r, "gb")], lambda r: float(np.dot(cf["gb"], X(r, "gb"))))
# same subset comparisons for fairness
vb = [r for r in val if avail(r, "gb")]
rep("val_both:guess", vb, lambda r: r["guess_h"]); rep("val_both:gba_cal", vb, lambda r: float(np.dot(cf["b"], X(r, "b")))); rep("val_both:google_cal", vb, lambda r: float(np.dot(cf["g"], X(r, "g"))))
rep("val_combo_best(any src)", val, lambda r: (combo_pred(cf, r)[0] if combo_pred(cf, r)[0] is not None else r["guess_h"]))


# ---------- repeated 5-fold CV over all truth (more stable) ----------
def cv(getfn, reps=20, k=5):
    ps, ts = [], []
    for s in range(reps):
        idx = np.random.RandomState(s).permutation(len(T))
        for f in range(k):
            te = [T[i] for i in idx[f::k]]; tr_ = [T[i] for i in idx if i not in set(idx[f::k])]
            c = {kk: fit(tr_, kk) for kk in ("g", "b", "gb")}
            for r in te:
                v = getfn(c, r)
                if v is not None: ps.append(v); ts.append(r["truth_h"])
    return metrics(ps, ts)


res["cv_google_cal"] = cv(lambda c, r: float(np.dot(c["g"], X(r, "g"))) if r["g_ok"] else None)
res["cv_gba_cal"] = cv(lambda c, r: float(np.dot(c["b"], X(r, "b"))) if r["gba_ok"] else None)
res["cv_both_gb"] = cv(lambda c, r: float(np.dot(c["gb"], X(r, "gb"))) if avail(r, "gb") else None)
res["cv_both_avg_cal"] = cv(lambda c, r: 0.5 * float(np.dot(c["g"], X(r, "g"))) + 0.5 * float(np.dot(c["b"], X(r, "b"))) if avail(r, "gb") else None)
res["cv_combo_best_else_guess"] = cv(lambda c, r: combo_pred(c, r)[0] if combo_pred(c, r)[0] is not None else r["guess_h"])
res["cv_guess_all"] = cv(lambda c, r: r["guess_h"])
res["cv_guess_on_both"] = cv(lambda c, r: r["guess_h"] if avail(r, "gb") else None)
for k in ("cv_google_cal", "cv_gba_cal", "cv_both_gb", "cv_both_avg_cal", "cv_combo_best_else_guess", "cv_guess_all", "cv_guess_on_both"):
    print(f"{k:28s}", res[k])
# CV by class for the combo
for c in ("small", "mid", "large"):
    sub = [r for r in T if r["cls"] == c]
    ps, ts = [], []
    for s in range(10):
        idx = np.random.RandomState(s).permutation(len(T))
        for f in range(5):
            te = set(idx[f::5]); trn_ = [T[i] for i in idx if i not in te]
            cc = {kk: fit(trn_, kk) for kk in ("g", "b", "gb")}
            for i in te:
                r = T[i]
                if r["cls"] != c: continue
                v = combo_pred(cc, r)[0]
                v = v if v is not None else r["guess_h"]
                ps.append(v); ts.append(r["truth_h"])
    res["cv_combo_" + c] = metrics(ps, ts); print("cv combo", c, res["cv_combo_" + c])
# floors-bias diagnostics: calibrated error vs truth floors (regression to mean)
cfull = {k: fit(T, k) for k in ("g", "b", "gb")}
res["coefs_full"] = {k: [float(x) for x in v] for k, v in cfull.items()}
print("coefs full:", {k: [round(float(x), 3) for x in v] for k, v in cfull.items()})
# ---------- apply combo to the whole bbox ----------
out = {}
n = {"gb": 0, "b": 0, "g": 0, "guess": 0, "osm": 0}
for r in R:
    if r["truth_h"]:
        out[r["id"]] = {"h": r["truth_h"], "src": "osm", "area": r["area"]}; n["osm"] += 1; continue
    p, s = combo_pred(cfull, r)
    if p is None:
        out[r["id"]] = {"h": r["guess_h"], "src": "guess", "area": r["area"]}; n["guess"] += 1
    else:
        out[r["id"]] = {"h": round(clamp(p, r["area"]), 2), "src": s, "area": r["area"]}; n[s] += 1
res["bbox_coverage"] = n; print("whole-bbox sources:", n, "of", len(R))
json.dump(res, open(os.path.join(OUT, "v2_eval.json"), "w"), indent=1)
json.dump({str(k): v for k, v in out.items()}, open(os.path.join(OUT, "v2_combo.json"), "w"))
# per-class source shares
for c in ("small", "mid", "large"):
    ids = [r for r in R if r["cls"] == c and not r["truth_h"]]
    print(" ", c, {s: sum(1 for r in ids if out[r["id"]]["src"] == s) for s in ("gb", "b", "g", "guess")}, "of", len(ids))
