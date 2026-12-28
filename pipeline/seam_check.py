"""D18 / P3a: seam + ledger check of per-tile builds.   python pipeline/seam_check.py [--region ha-noi] [--tiles 2_3,2_4,3_3,3_4 | all-built] [--ledger-only]
Pure Python + numpy (no Blender), reads the per-tile cell soups data/work/<region>/tiles/<t>/cells/*.npz (pre-Draco, exact floats):
  1. Ground_Base_<t> never leaves its rect (no overlap with the neighbour) and, every 1 m along each edge shared by two selected tiles,
     the base covers exactly (rect - lake) on BOTH sides: covered on both sides outside the lake, uncovered on both sides inside it,
     and a sample is covered by exactly one base triangle (union of both tiles).
  2. Roads / kerbs / grass (Ground_<cell>): union of both tiles has the same coverage just left and right of the edge (road cut at the rect =
     both sides end on the same cut, no gap); only runs of >= 2 mismatching samples count (a border crossing the edge line flips 1 sample).
  3. Ledger (pipeline/regions/<id>/ledger/*.json): no OSM building id has 2 owners; every owned id of a built tile is in its ledger.
  4. (D18 P3b) Cells: every Bldg_/Detail_/Near_/Wire_/Side_/Ground_/RoofProps_<ix>_<iz> file of a tile lies in the tile's 4 cells and no (kind, cell) exists in 2 tiles
     (so no `Near_<ix>_<iz>` twice); lots_debug.json of a tile: only buildings of its own ledger got lots, none of them written by another tile.
  5. (D18 P3b) Wires: wires_debug.json spans = (road id, pole sample index, start, end): each start pole inside its tile rect, no span in 2 tiles; for ha-noi the spans of every built tile
     equal the spans a whole-region run gives for that rect (nothing missing, nothing extra); the whole-region prep is built in memory from the v1 RAW OSM with the
     current zone rules (ref_prep), never read from data/work/prep.pkl (stale after a zone.py change).
     D31 clutter: the reference is built without near_out, so D31 lane spans (roads absent from the reference) are left out of the comparison; Near_<c>_Clut / _ClutW cell files
     (clutter-only cells have no Near_<c>_NoCol) count as normal near cell files in 4.
Exit 1 on any failure."""
import json, os, re, sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import citygen as C, osmdata as O, tiles as TL, tilebuild as TB, region as R  # noqa: E402

EPS = 0.05            # m: sample distance to the edge line on each side (base)
EPS_G = 0.004         # m: same for roads/grass (their slanted borders make a larger offset flag false gaps)
TOP_MATS = ("asphalt", "pavement", "grass")


def log(*a):
    print(*a, flush=True)


def tris_of(path, mats=None):
    z = np.load(path)
    P = z["pos"].reshape(-1, 3, 3)[:, :, :2].astype(np.float64)
    if mats is not None:
        keep = np.isin(z["mat"], [C.MI[m] for m in mats])
        P = P[keep]
    a = np.abs((P[:, 1, 0] - P[:, 0, 0]) * (P[:, 2, 1] - P[:, 0, 1]) - (P[:, 1, 1] - P[:, 0, 1]) * (P[:, 2, 0] - P[:, 0, 0]))
    return P[a > 1e-6]


def tile_layers(rid, t):
    wd = TL.work_dir(t, rid)
    cd = os.path.join(wd, "cells")
    base, ground = [], []
    for f in sorted(os.listdir(cd)) if os.path.isdir(cd) else []:
        if f.endswith(".tmp.npz") or not f.endswith(".npz"):
            continue
        if f.startswith("Ground_Base_"):
            base.append(tris_of(os.path.join(cd, f), ("pavement", "stone")))
        elif f.startswith("Ground_"):
            ground.append(tris_of(os.path.join(cd, f), TOP_MATS))
    cat = lambda L: np.concatenate(L) if L else np.zeros((0, 3, 2))
    return cat(base), cat(ground)


def cover_count(T, pts):
    """number of triangles of T (N,3,2) containing each point (M,2) (boundary-inclusive, 1e-9 slack)."""
    out = np.zeros(len(pts), np.int32)
    if len(T) == 0:
        return out
    for i in range(0, len(pts), 256):
        p = pts[i:i + 256]
        a, b, c = T[:, 0][None], T[:, 1][None], T[:, 2][None]
        d = p[:, None, :]
        def cross(u, v, w):
            return (v[..., 0] - u[..., 0]) * (w[..., 1] - u[..., 1]) - (v[..., 1] - u[..., 1]) * (w[..., 0] - u[..., 0])
        s1, s2, s3 = cross(a, b, d), cross(b, c, d), cross(c, a, d)
        neg = (s1 < -1e-9) | (s2 < -1e-9) | (s3 < -1e-9)
        pos = (s1 > 1e-9) | (s2 > 1e-9) | (s3 > 1e-9)
        out[i:i + 256] = (~(neg & pos)).sum(axis=1)
    return out


def in_lake(lake, pts):
    return np.array([O.pip((float(x), float(y)), lake[0]) and not any(O.pip((float(x), float(y)), i) for i in lake[1]) for x, y in pts], bool) if lake[0] else np.zeros(len(pts), bool)


def check_seams(rc, tiles):
    errs, n_edges, n_samples = [], 0, 0
    O.use_source("snapshot", rc.base_osm_dir()); O.use_view(None)
    lake = O.load_lake() or O.NOLAKE
    L = {t: tile_layers(rc.id, t) for t in tiles}
    for t, (base, _) in L.items():           # 1a. base never leaves its rect
        x0, y0, x1, y1 = TB.rect_b(t)
        if len(base) and (base[..., 0].min() < x0 - 1e-3 or base[..., 0].max() > x1 + 1e-3 or base[..., 1].min() < y0 - 1e-3 or base[..., 1].max() > y1 + 1e-3):
            errs.append("Ground_Base of %s leaves its rect" % TL.tkey(t))
    for t in tiles:
        for dt, kind in (((1, 0), "E"), ((0, 1), "S")):
            u = (t[0] + dt[0], t[1] + dt[1])
            if u not in L:
                continue
            n_edges += 1
            x0, y0, x1, y1 = TB.rect_b(t)
            if kind == "E":       # shared edge x = x1, scene z (= -y) runs along it
                ys = y0 + 0.5137 + np.arange(int(round(y1 - y0)))
                left = np.stack([np.full_like(ys, x1 - EPS), ys], 1); right = np.stack([np.full_like(ys, x1 + EPS), ys], 1)
            else:                 # tile u is south of t: scene z grows south = blender y shrinks; shared edge y = y0
                xs = x0 + 0.5137 + np.arange(int(round(x1 - x0)))
                left = np.stack([xs, np.full_like(xs, y0 + EPS)], 1); right = np.stack([xs, np.full_like(xs, y0 - EPS)], 1)
            n_samples += len(left)
            bt = np.concatenate([L[t][0], L[u][0]])
            cl, cr = cover_count(bt, left), cover_count(bt, right)
            wl, wr = in_lake(lake, left), in_lake(lake, right)
            bad = [i for i in range(len(left)) if cl[i] != (0 if wl[i] else 1) or cr[i] != (0 if wr[i] else 1)]
            if bad:
                errs.append("base %s|%s %s edge: %d/%d samples wrong (first at %s, cover %d/%d, lake %s/%s)" % (
                    TL.tkey(t), TL.tkey(u), kind, len(bad), len(left), left[bad[0]].round(1).tolist(), cl[bad[0]], cr[bad[0]], wl[bad[0]], wr[bad[0]]))
            gt = np.concatenate([L[t][1], L[u][1]])
            sh = (right - left) * (EPS_G / EPS)                      # slanted road borders cross the edge line: compare at a much smaller offset
            mid = (left + right) / 2
            gl, gr = cover_count(gt, mid - sh / 2) > 0, cover_count(gt, mid + sh / 2) > 0
            diff = gl != gr
            # a ribbon border that crosses the edge line at a shallow angle flips ONE sample; a missing/misaligned cut flips a run (road width >= 2 m)
            badg = np.nonzero(diff[:-1] & diff[1:])[0]
            if len(badg) > 0:
                errs.append("ground %s|%s %s edge: %d/%d samples differ across the edge (first at %s)" % (
                    TL.tkey(t), TL.tkey(u), kind, len(badg), len(left), left[badg[0]].round(1).tolist()))
    return errs, n_edges, n_samples


def check_ledger(rid, tiles):
    errs, seen = [], {}
    d = TB.ledger_dir(rid)
    files = sorted(f for f in os.listdir(d) if f.endswith(".json")) if os.path.isdir(d) else []
    for f in files:
        for i in json.load(open(os.path.join(d, f), encoding="utf8"))["buildings"]:
            if i in seen and seen[i] != f:
                errs.append("OSM id %s has 2 owners: %s and %s" % (i, seen[i], f))
            seen.setdefault(i, f)
    for t in tiles:
        wd = TL.work_dir(t, rid)
        if os.path.exists(os.path.join(wd, "prep.pkl")):
            import pickle
            own = sorted(b["id"] for b in pickle.load(open(os.path.join(wd, "prep.pkl"), "rb"))["buildings"] if b.get("own"))
            led = json.load(open(TB.ledger_path(rid, t), encoding="utf8"))["buildings"]
            if own != led:
                errs.append("tile %s: owned ids differ from its ledger" % TL.tkey(t))
    return errs, len(files), len(seen)


# D31 clutter: Near_<c>_NoCol (lot detail), Near_<c>_Clut (facade clutter), Near_<c>_ClutW (pole tangles, lane poles/spans, extra cables) are 3 files of the same near layer
# (merged into the node Near_<c>_NoCol at export). A cell can have only Clut/ClutW (no NoCol): valid. Legacy names Clut_<c> / ClutW_<c> (first D31 test build) count like them.
CELL_RE = re.compile(r"^(Bldg|Detail|Near|Wire|Side|Ground|RoofProps|Clut|ClutW)_(-?\d+)_(-?\d+)(_NoCol|_Clut|_ClutW)?\.(npz|json)$")


def check_cells(rid, tiles):
    """4. cells inside the tile + no (kind, cell) in 2 tiles; only owned lots written."""
    errs, seen, n = [], {}, 0
    ledgers = {}
    for t in tiles:
        wd = TL.work_dir(t, rid)
        cd = os.path.join(wd, "cells")
        mine = TB.tile_cells(t)
        for f in sorted(os.listdir(cd)) if os.path.isdir(cd) else []:
            m = CELL_RE.match(f)
            if not m or f.endswith(".tmp.npz"):
                continue
            c = (int(m.group(2)), int(m.group(3)))
            n += 1
            if c not in mine:
                errs.append("tile %s writes %s: cell %s is outside the tile" % (TL.tkey(t), f, c))
            key = (m.group(1), c, m.group(4) or "")
            if key in seen and seen[key] != t:
                errs.append("%s %s%s is written by 2 tiles: %s and %s" % (m.group(1), c, m.group(4) or "", TL.tkey(seen[key]), TL.tkey(t)))
            seen.setdefault(key, t)
        lp, ld = TB.ledger_path(rid, t), os.path.join(wd, "lots_debug.json")
        if os.path.exists(lp) and os.path.exists(ld):
            ledgers[t] = set(json.load(open(lp, encoding="utf8"))["buildings"])
            ids = set(json.load(open(ld, encoding="utf8"))["buildings"])
            if ids - ledgers[t]:
                errs.append("tile %s wrote lots of %d buildings it does not own (e.g. %s)" % (TL.tkey(t), len(ids - ledgers[t]), sorted(ids - ledgers[t])[:3]))
            for u, ids_u in ((u, set(json.load(open(os.path.join(TL.work_dir(u, rid), "lots_debug.json"), encoding="utf8"))["buildings"])) for u in ledgers if u != t and os.path.exists(os.path.join(TL.work_dir(u, rid), "lots_debug.json"))):
                if ids & ids_u:
                    errs.append("tiles %s and %s both wrote lots of building %s" % (TL.tkey(t), TL.tkey(u), sorted(ids & ids_u)[:3]))
    return errs, n


def check_wires(rc, tiles):
    """5. spans: no duplicates, start pole in the rect, equal to a whole-region reference (v1 prep) when available."""
    errs, owner, n = [], {}, 0
    got = {}
    for t in tiles:
        wp = os.path.join(TL.work_dir(t, rc.id), "wires_debug.json")
        if not os.path.exists(wp):
            continue
        x0, z0, x1, z1 = TL.rect_of(t)
        got[t] = json.load(open(wp, encoding="utf8"))
        for rid_, k, ax, ay, bx, by in got[t]:
            n += 1
            if not (x0 <= ax < x1 and z0 <= -ay < z1):
                errs.append("tile %s: span %s/%s starts at (%.1f, %.1f) outside its rect" % (TL.tkey(t), rid_, k, ax, -ay))
            if (rid_, k) in owner and owner[(rid_, k)] != t:
                errs.append("span road %s #%s is written by 2 tiles: %s and %s" % (rid_, k, TL.tkey(owner[(rid_, k)]), TL.tkey(t)))
            owner.setdefault((rid_, k), t)
    nref, nmiss = None, 0
    if got and rc.id == TL.REGION_ID and os.path.isdir(rc.base_osm_dir()):   # whole-region reference: ha-noi only (v1 bbox; other regions have none)
        import geo, wires as W
        P = ref_prep(rc)
        x0, y0 = geo.to_blender(geo.BBOX[0], geo.BBOX[1])[:2]; x1, y1 = geo.to_blender(geo.BBOX[2], geo.BBOX[3])[:2]
        ref = []
        W.build(P["roads"], P["buildings"], (x0 - 1, y0 - 1, x1 + 1, y1 + 1), P["lake"], spans_out=ref)
        ref_roads = {a for a, *_ in ref}
        for t, sp in got.items():
            r = TL.rect_of(t)
            want = {(a, k) for a, k, ax, ay, bx, by in ref if r[0] <= ax < r[2] and r[1] <= -ay < r[3]}
            have = {(a, k) for a, k, *_ in sp}
            # D31: the reference W.build has no near_out, so it has no lane (ordinary street) spans; a tile file written by an older tilebuild may list them
            # (current wires.py keeps them out of spans_out). A span on a road that has no span at all in the reference is such a lane span: compare like with like.
            lane = {(a, k) for a, k in have - want if a not in ref_roads}
            have -= lane
            if want != have:
                nmiss += len(want - have) + len(have - want)
                errs.append("tile %s: spans differ from the whole-region reference (missing %d, extra %d): %s" % (
                    TL.tkey(t), len(want - have), len(have - want), ", ".join("road %s #%s %s" % (a, k, "missing" if (a, k) in want else "extra") for a, k in sorted(want ^ have))))
        nref = len(ref)
    return errs, n, nref, nmiss


def ref_prep(rc):
    """Whole-region v1 prep built in memory with the CURRENT zone rules (= build_city.step_prep, no Blender). Not data/work/prep.pkl: that file is only
    rewritten by a v1 'prep' run, so after a zone.py change (e.g. the landmark inventory drop) it went stale and the reference kept poles that lean on
    landmark facades the tiles no longer have (2026-12-25: 5 'missing' Le Thai To / Dinh Tien Hoang spans)."""
    import zone as Z
    O.use_source(None); O.use_view(None)                                # v1 RAW, no view box (same as build_city.step_prep)
    Z.configure(rc)
    lake, B, Rd = O.load_lake(), O.load_buildings(), O.load_roads()
    K = Z.prepare(B, lake)
    Z.classify(K, lake, Rd)
    return {"lake": lake, "roads": Rd, "buildings": K}


def main():
    a = sys.argv[1:]
    rid = a[a.index("--region") + 1] if "--region" in a else "ha-noi"
    if "--work" in a:                                               # isolated work dir (build_city.py --work)
        TL.WORK = os.path.abspath(a[a.index("--work") + 1])
    rc = R.load(rid)
    if "--tiles" in a and a[a.index("--tiles") + 1] != "all-built":
        tiles = sorted({rc.parse_tkey(k) for k in a[a.index("--tiles") + 1].split(",") if k})
    else:
        tiles = [t for t in rc.area_tiles() if TB.is_done(TL.work_dir(t, rid), "tile")]
    errs = []
    if "--ledger-only" not in a:
        e, ne, ns = check_seams(rc, tiles)
        errs += e
        log("seams: %d tiles, %d shared edges, %d samples (every 1 m, +/-%.2f m)" % (len(tiles), ne, ns, EPS))
    e, nf, ni = check_ledger(rid, tiles)
    errs += e
    log("ledger: %d files, %d distinct building ids" % (nf, ni))
    if "--ledger-only" not in a:
        e, nc = check_cells(rid, tiles)
        errs += e
        log("cells: %d files of %d tiles, each inside its tile, none in 2 tiles" % (nc, len(tiles)))
        e, nw, nref, nmiss = check_wires(rc, tiles)
        errs += e
        log("wires: %d spans of %d tiles; %s" % (nw, len(tiles), "no whole-region reference" if nref is None else
            "whole-region reference %d spans, %d differ" % (nref, nmiss)))
    for m in errs[:30]:
        log("FAIL:", m)
    log("seam_check:", "PASS" if not errs else "FAIL (%d)" % len(errs))
    sys.exit(1 if errs else 0)


if __name__ == "__main__":
    main()
