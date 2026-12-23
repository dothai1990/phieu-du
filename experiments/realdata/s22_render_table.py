"""Round 2 / step 5 + segment coverage: side-by-side 3D (matplotlib) current vs combo heights around Dinh Tien Hoang segment; table of the 10 street-front houses (set A).
Out: out/v2_compare.png, out/v2_houses10.csv/.md, out/v2_segment_cov.json"""
import csv, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from matplotlib import cm, colors
from shapely.geometry import Polygon

R = {r["id"]: r for r in json.load(open(os.path.join(OUT, "v2_table.json"), encoding="utf8"))}
C = json.load(open(os.path.join(OUT, "v2_combo.json")))
G = json.load(open(os.path.join(OUT, "v2_google.json")))
seg = json.load(open(os.path.join(OUT, "segment.json"), encoding="utf8"))
A = [o["id"] for o in seg if o["set"] == "A"]; AB = [o["id"] for o in seg]


def cur(r):  # current game rule: OSM tag else seeded guess
    return r["truth_h"] if r["truth_h"] else r["guess_h"]


# ---- table of 10 houses
rows = []
for i in A:
    r = R.get(i)
    if not r: continue
    g = G.get(str(i), {})
    rows.append({"osm_id": i, "name": (r["name"] or "")[:28], "area_m2": r["area"], "truth": r["truth_h"], "current": round(cur(r), 1), "gba": r["gba_h"] if r["gba_iou"] >= .4 else None,
                 "google": g.get("g_h"), "combo": C[str(i)]["h"], "combo_src": C[str(i)]["src"]})
w = csv.DictWriter(open(os.path.join(OUT, "v2_houses10.csv"), "w", newline="", encoding="utf-8-sig"), fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
with open(os.path.join(OUT, "v2_houses10.md"), "w", encoding="utf8") as f:
    f.write("| OSM id | tên | m2 | OSM (m) | hiện tại (m) | GBA (m) | Google (m) | combo (m) | nguồn combo |\n|---|---|---|---|---|---|---|---|---|\n")
    for x in rows:
        f.write("| %s | %s | %s | %s | %s | %s | %s | %s | %s |\n" % (x["osm_id"], x["name"], x["area_m2"], x["truth"] or "-", x["current"], x["gba"] or "-", x["google"] or "-", x["combo"], x["combo_src"]))
print(open(os.path.join(OUT, "v2_houses10.md"), encoding="utf8").read())

# ---- segment coverage by source
cov = {}
for nm, ids in (("A10", A), ("A+B37", AB)):
    ids = [i for i in ids if i in R]
    cov[nm] = {"n": len(ids), "osm_tag": sum(1 for i in ids if R[i]["truth_h"]), "gba_iou04": sum(1 for i in ids if R[i]["gba_iou"] >= .4), "google": sum(1 for i in ids if G.get(str(i), {}).get("g_h") is not None),
               "combo_src": {s: sum(1 for i in ids if C[str(i)]["src"] == s) for s in ("osm", "gb", "b", "g", "guess")},
               "mean_abs_change_vs_current_m": round(float(np.mean([abs(C[str(i)]["h"] - cur(R[i])) for i in ids])), 1)}
json.dump(cov, open(os.path.join(OUT, "v2_segment_cov.json"), "w"), indent=1); print(json.dumps(cov))

# ---- render: 2 clusters (south: Trang Tien/Buu dien, north: Hang Dau/Lo Su) x (current, combo)
cx = np.mean([centroid(R[i]["ring"])[0] for i in A])
norm = colors.Normalize(0, 45)
CL = {"Nam (Tràng Tiền - Bưu điện)": (cx - 170, cx + 170, -430, -230), "Bắc (Hàng Dầu - Lò Sũ)": (cx - 170, cx + 170, 170, 380)}


def draw(ax, sel, hf, title, box):
    E0, E1, N0, N1 = box
    polys, cols = [], []
    for r in sel:
        h = hf(r); pg = Polygon(r["ring"]).buffer(0).simplify(0.3)
        if pg.geom_type != "Polygon" or pg.is_empty: continue
        ring = list(pg.exterior.coords)[:-1]
        base = cm.viridis(norm(h))
        for k in range(len(ring)):
            a, b = ring[k], ring[(k + 1) % len(ring)]
            polys.append([(a[0], a[1], 0), (b[0], b[1], 0), (b[0], b[1], h), (a[0], a[1], h)])
            nx, ny = (b[1] - a[1]), -(b[0] - a[0]); L = (nx * nx + ny * ny) ** .5 or 1
            sh = 0.75 + 0.25 * ((nx / L) * -.5 + (ny / L) * -.8)
            cols.append((base[0] * sh, base[1] * sh, base[2] * sh, 1))
        polys.append([(p[0], p[1], h) for p in ring]); cols.append(base)
    ax.add_collection3d(Poly3DCollection(polys, facecolors=cols, edgecolors=(0, 0, 0, .2), linewidths=.2))
    ax.set_xlim(E0, E1); ax.set_ylim(N0, N1); ax.set_zlim(0, 60)
    ax.set_box_aspect((E1 - E0, N1 - N0, 60)); ax.view_init(elev=42, azim=-58); ax.set_axis_off(); ax.set_title(title, fontsize=11)


fig = plt.figure(figsize=(16, 14), dpi=100)
k = 1
for nm, box in CL.items():
    sel = [r for r in R.values() if box[0] <= centroid(r["ring"])[0] <= box[1] and box[2] <= centroid(r["ring"])[1] <= box[3] and r["area"] >= 10]
    print(nm, len(sel), "buildings")
    ax1 = fig.add_subplot(2, 2, k, projection="3d"); ax2 = fig.add_subplot(2, 2, k + 1, projection="3d"); k += 2
    draw(ax1, sel, lambda r: cur(r), "Hiện tại (OSM nếu có, còn lại đoán) - " + nm, box)
    draw(ax2, sel, lambda r: C[str(r["id"])]["h"], "Theo dữ liệu (OSM > Google+GBA hiệu chỉnh) - " + nm, box)
fig.colorbar(cm.ScalarMappable(norm=norm, cmap="viridis"), ax=fig.axes, shrink=.4, label="cao (m)", pad=.01)
fig.suptitle("Chiều cao nhà quanh phố Đinh Tiên Hoàng (đông): hiện tại và theo dữ liệu", fontsize=14)
fig.savefig(os.path.join(OUT, "v2_compare.png")); print("saved")
