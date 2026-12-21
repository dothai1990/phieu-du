"""Coverage helper: pick an ochre French front + an alley-facing side wall that now have window units -> data/work/cov_targets.json (for preview_cov.py). Pure python: python pipeline/cov_targets.py"""
import sys, pickle, json, math
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
import bldg as BG, citygen as C, neardetail as ND, groundgen as G, signage as SG
C.Soup.tess = staticmethod(lambda ring, holes=(): (list(ring), [(0,i,i+1) for i in range(1,len(ring)-1)]))
P = pickle.load(open(__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.dirname(__import__("os").path.abspath(__file__))), "data", "work", "prep.pkl"), "rb"))
SG.set_roads(P["roads"]); rg = BG.road_grid(P["roads"]); lots = BG.make_lots(P["buildings"], rg); grid = BG.LotGrid(lots)
fr, al = [], []
for l in lots:
    if l["whole"] or l["typ"] not in (0, 1, 2, 4): continue
    S = C.Soup(); NS = C.Soup()
    BG.gen_lot(S, l, grid, rg); ND.lot_detail(NS, l, grid, rg)
    c = l["col"]
    for e in l["edges"]:
        w = [x for x in e.get("_w", []) if x.get("_built")]
        if len(w) < 3 or l["H"] < 9: continue
        mid = (e["a"][0] + e["t"][0] * e["L"] / 2, e["a"][1] + e["t"][1] * e["L"] / 2)
        rec = dict(typ=l["typ"], kind=e["kind"], L=e["L"], mid=mid, nrm=e["nrm"], col=c, n=len(w), H=l["H"])
        if l["typ"] == 2 and e["kind"] == 0 and c[0] - c[2] > 40 and c[0] > 170: fr.append(rec)
        if e["kind"] == 1:
            p5 = (mid[0] + e["nrm"][0] * 5.5, mid[1] + e["nrm"][1] * 5.5); p3 = (mid[0] + e["nrm"][0] * 3.0, mid[1] + e["nrm"][1] * 3.0)
            if grid.at(p3, l) is None and grid.at(p5, l) is not None: al.append(rec)
print(len(fr), len(al))
json.dump(dict(fr=fr[:200], al=al[:200]), open(__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.dirname(__import__("os").path.abspath(__file__))), "data", "work", "cov_targets.json"), "w"))
for r in fr[:5]: print("FR", r)
for r in al[:5]: print("AL", r)
