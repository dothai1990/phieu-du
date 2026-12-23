"""Round 3: refit shadow->height in its valid range (truth h <= 30 m, L >= 3 m: tall shadows run past the 22 m reach / are
covered by roof lean), then pick small tube houses (20-80 m2) with a clean shadow and render QC sheets (red tick = measured
shadow end from the casting edge midpoint). Out: out/v3_shadow_fit.json, out/v3_qc_<k>.png, out/v3_small_cands.json"""
import json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from evallib import *
import numpy as np
from PIL import ImageDraw
import s32_view as V

S = json.load(open(os.path.join(OUT, "v3_shadow.json")))
AZ = S["az"]; S = S["res"]
R = {str(r["id"]): r for r in json.load(open(os.path.join(OUT, "v2_table.json"), encoding="utf8"))}
from s36_shadow_cal import good

T = [(k, S[k]["L"], R[k]["truth_h"]) for k in S if k in R and R[k]["truth_h"] and 6 <= R[k]["truth_h"] <= 30 and S[k]["L"] >= 3 and good(S[k])]
L = np.array([t[1] for t in T]); H = np.array([t[2] for t in T])


def fit0(L, H):  # robust ratio h = k L (median of ratios)
    return float(np.median(H / L))


k = fit0(L, H); a, b = fit_lin(L, H)
loo0 = np.array([fit0(np.delete(L, i), np.delete(H, i)) * L[i] for i in range(len(T))])
loo1 = np.array([(lambda ab: ab[0] + ab[1] * L[i])(fit_lin(np.delete(L, i), np.delete(H, i))) for i in range(len(T))])
print(f"n={len(T)} ratio k={k:.3f} | lin a={a:.2f} b={b:.2f} corr={np.corrcoef(L, H)[0, 1]:.2f}")
print("LOO ratio", metrics(loo0, H)); print("LOO lin  ", metrics(loo1, H))
json.dump({"k": k, "a": a, "b": b, "n": len(T), "loo_ratio": metrics(loo0, H), "loo_lin": metrics(loo1, H), "az": AZ}, open(os.path.join(OUT, "v3_shadow_fit.json"), "w"))

# small-house candidates
C = []
for oid, s in S.items():
    r = R.get(oid)
    if not r or not (20 <= r["area"] <= 80) or r["truth_h"] or not good(s) or not (2.5 <= s["L"] <= 17):
        continue
    C.append((s["n"] * min(s["contrast"], 120) / (1 + s["iqr"]), oid, s))
C.sort(reverse=True)
print("small candidates", len(C))
Bd = V.bld(); u = (math.sin(math.radians(AZ)), math.cos(math.radians(AZ)))


def qc_crop(oid, s):
    b = Bd[int(oid)]; r = b["ring"]; sg = 1 if area(r) > 0 else -1
    im = V.crop(int(oid), half=16, scale=3, label=f"{oid} L={s['L']} h~{k * s['L']:.1f}")
    best = None
    for i in range(len(r)):
        p, q = np.array(r[i]), np.array(r[(i + 1) % len(r)]); e = q - p; le = np.linalg.norm(e)
        if le < 2: continue
        nrm = np.array([e[1], -e[0]]) / le * sg
        if nrm @ u > math.cos(math.radians(40)) and (best is None or le > best[1]): best = ((p + q) / 2, le)
    if best:
        ce, cn = centroid(r); la, lo = ll(ce, cn); cx, cy = V.px_of(la, lo, V.META); rr = 16 / V.mpp(la)
        def P(e_, n_):
            x, y = V.px_of(*ll(e_, n_), V.META); return ((x - cx + rr) * 3, (y - cy + rr) * 3)
        m = best[0]; st = s["start"]
        d = ImageDraw.Draw(im)
        p0 = P(m[0] + u[0] * st, m[1] + u[1] * st); p1 = P(m[0] + u[0] * (st + s["L"]), m[1] + u[1] * (st + s["L"]))
        d.line((p0, p1), fill=(255, 40, 40), width=2); d.ellipse((p1[0] - 4, p1[1] - 4, p1[0] + 4, p1[1] + 4), outline=(255, 40, 40), width=2)
    return im


N = int(sys.argv[1]) if len(sys.argv) > 1 else 48
pick = C[:N]
from PIL import Image
for sh in range(0, len(pick), 16):
    ims = [qc_crop(o, s) for _, o, s in pick[sh:sh + 16]]
    w, h = ims[0].size; Sx = Image.new("RGB", (4 * w, ((len(ims) + 3) // 4) * h))
    for j, im in enumerate(ims): Sx.paste(im, ((j % 4) * w, (j // 4) * h))
    Sx.save(os.path.join(OUT, f"v3_qc_{sh // 16}.png"))
json.dump([{"osm_id": int(o), **s, "h_shadow": round(k * s["L"], 1), "sheet": i // 16, "slot": i % 16} for i, (_, o, s) in enumerate(pick)],
          open(os.path.join(OUT, "v3_small_cands.json"), "w"), indent=0)
