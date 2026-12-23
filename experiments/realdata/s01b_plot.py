import json,os,sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
hw=json.load(open(OSM_HWY,encoding="utf8"))
B=load_osm_buildings()
fig,ax=plt.subplots(figsize=(10,14))
for b in B:
    r=b["ring"]+[b["ring"][0]]
    xs,ys=zip(*r)
    if min(xs)>0 and min(xs)<260 and -450<min(ys)<420: ax.fill(xs,ys,fc="#ddd",ec="#888",lw=.4)
for e in hw["elements"]:
    if "geometry" not in e: continue
    p=[en(g["lat"],g["lon"]) for g in e["geometry"]]
    nm=e.get("tags",{}).get("name","")
    ax.plot(*zip(*p),color="r" if "Đinh Tiên" in nm else "#69c",lw=1.5 if "Đinh Tiên" in nm else .5)
    if nm and 0<p[0][0]<260 and -450<p[0][1]<420 and len(p)>2: ax.text(p[len(p)//2][0],p[len(p)//2][1],nm,fontsize=6,color="b")
ax.set_xlim(0,260);ax.set_ylim(-450,420);ax.set_aspect("equal");ax.grid(alpha=.3)
fig.savefig(os.path.join(OUT,"overview.png"),dpi=80)
