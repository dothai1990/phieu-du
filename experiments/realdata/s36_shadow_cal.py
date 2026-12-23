"""Round 3: calibrate shadow length L (s34) -> height on the OSM truth set, leave-one-out; list small-house candidates.
Out: out/v3_shadow_cal.json, prints fit + LOO metrics by class."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from evallib import *
import numpy as np

S = json.load(open(os.path.join(OUT, "v3_shadow.json")))["res"]
R = {str(r["id"]): r for r in json.load(open(os.path.join(OUT, "v2_table.json"), encoding="utf8"))}
G = json.load(open(os.path.join(OUT, "v2_google.json")))
QMIN = dict(n=3, contrast=35, iqr_rel=0.35)


def good(s):
    return s["n"] >= QMIN["n"] and s["contrast"] >= QMIN["contrast"] and s["iqr"] <= max(1.0, QMIN["iqr_rel"] * s["L"]) and s["L"] >= 1.0


T = [(k, s, R[k]["truth_h"], R[k]["area"]) for k, s in S.items() if k in R and R[k]["truth_h"] and R[k]["truth_h"] >= 6 and good(s)]
print("truth with shadow (good):", len(T), "of truth", sum(1 for r in R.values() if r["truth_h"]), "| all good shadows", sum(good(s) for s in S.values()))
L = np.array([t[1]["L"] for t in T]); H = np.array([t[2] for t in T]); A = np.array([t[3] for t in T])
for k, s, h, a in sorted(T, key=lambda t: t[2]):
    print(f"  {k:>11} h={h:5.1f} L={s['L']:5.2f} iqr={s['iqr']:4.1f} n={s['n']:2d} c={s['contrast']:5.1f} A={a:6.0f} ratio={h / s['L']:.2f}")
a, b = fit_lin(L, H)
print(f"fit h = {a:.2f} + {b:.2f} L ; corr {np.corrcoef(L, H)[0, 1]:.2f}")
loo = []
for i in range(len(T)):
    m = np.arange(len(T)) != i
    ai, bi = fit_lin(L[m], H[m]); loo.append(ai + bi * L[i])
loo = np.array(loo)
print("LOO all", metrics(loo, H))
for c, msk in (("A<=120", A <= 120), ("A>120", A > 120)):
    print("LOO", c, metrics(loo[msk], H[msk]))
gk = [i for i, t in enumerate(T) if G.get(t[0], {}).get("g_h") is not None]
print("google raw on same rows", metrics([G[T[i][0]]["g_h"] for i in gk], H[gk]), "| shadow LOO", metrics(loo[gk], H[gk]))
json.dump({"a": a, "b": b, "n": len(T), "qmin": QMIN, "loo": metrics(loo, H), "rows": [[t[0], t[1]["L"], t[2], t[3]] for t in T]},
          open(os.path.join(OUT, "v3_shadow_cal.json"), "w"))
