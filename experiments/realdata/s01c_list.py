import json,os,sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
hw=json.load(open(OSM_HWY,encoding="utf8"))
segs=[]
for e in hw["elements"]:
    if "Đinh Tiên Hoàng" in e.get("tags",{}).get("name","") and "geometry" in e:
        l=[en(g["lat"],g["lon"]) for g in e["geometry"]]
        segs+= [(l[i],l[i+1]) for i in range(len(l)-1)]
B=load_osm_buildings()
rows=[]
for b in B:
    c=centroid(b["ring"])
    dv=min(min(seg_dist(p,a,bb) for a,bb in segs) for p in b["ring"])
    if dv<=25 and -420<c[1]<340 and c[0]>0:
        t=b["tags"]
        rows.append((round(c[1]),b["id"],round(dv),round(abs(area(b["ring"]))),t.get("building"),t.get("building:levels"),t.get("height"),t.get("name"),t.get("addr:housenumber")))
rows.sort(reverse=True)
for r in rows: print(r)
print(len(rows))
