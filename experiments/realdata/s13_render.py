"""Side-by-side 3D extrusion (matplotlib, CPU): current heights (zone.py rule) vs data-driven (OSM tag > GBA LoD1 > current). out/compare_heights.png"""
import csv, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
seg = json.load(open(os.path.join(OUT, "segment.json"), encoding="utf8"))
hs = {int(r["id"].lstrip("﻿")): r for r in csv.DictReader(open(os.path.join(OUT, "heights.csv"), encoding="utf-8-sig"))}
def data_h(o):
    r = hs[o["id"]]
    if r["osm_height"] or r["osm_levels"]: return o["our_h"], "osm"
    if r["gba_h"]: return float(r["gba_h"]), "gba"
    return o["our_h"], "guess"
col = {"osm": "#3b7dd8", "gba": "#2fa36b", "guess": "#d9a441"}
import matplotlib.cm as cm
from matplotlib.patches import Polygon as MP
fig, axs = plt.subplots(2, 2, figsize=(14, 12))
clusters = [(-420, -170, "Nam: Trang Tien - Buu dien"), (170, 350, "Bac: Hang Dau - Lo Su - Roi nuoc")]
norm = matplotlib.colors.Normalize(0, 30)
for ci, (n0, n1, ctitle) in enumerate(clusters):
    for k, title in enumerate(("Hien tai (luat doan D4)", "Theo du lieu (OSM tag > GBA > doan)")):
        ax = axs[ci][k]
        for o in seg:
            if not (n0 <= o["c"][1] <= n1): continue
            if k == 0: h, s = o["our_h"], ("osm" if o["our_src"] in ("height", "levels") else "guess")
            else: h, s = data_h(o)
            ax.add_patch(MP(o["ring"], closed=True, fc=cm.viridis(norm(h)), ec={"osm": "#1f5fd0", "gba": "#fff", "guess": "#c33"}[s], lw=1.6 if s != "gba" else .6))
            ax.text(o["c"][0], o["c"][1], f"{h:.0f}", fontsize=7, ha="center", va="center", color="w" if h < 18 else "k")
        ax.set_xlim(110, 290); ax.set_ylim(n0, n1); ax.set_aspect("equal"); ax.set_title(f"{ctitle} - {title}", fontsize=9)
fig.suptitle("Cao do (m): vien xanh duong = OSM tag, vien do = doan theo seed, vien trang = GBA LoD1 (CC BY-NC). Mau viridis 0-30 m")
fig.tight_layout(); fig.savefig(os.path.join(OUT, "compare_heights.png"), dpi=60)
print("ok")
