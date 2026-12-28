"""Write web/assets/manifest.json from the files present. Re-run (python pipeline/write_manifest.py) after landmarks.glb /
pigeon.glb appear: they are listed only if the files exist."""
import glob, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import geo, tiles as TL

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "web", "assets")
FILES = [("city", "city.glb", "nền, đường, vỉa hè, nước hồ (Water), nhà Bldg_<ix>_<iz>, chi tiết không va chạm Detail_<ix>_<iz>_NoCol"), ("trees", "trees.json", "vị trí cây"),
         ("treeModels", "trees_models.glb", "thư viện cây theo loài (nodes <loài>_v<k>; texture/lib.json ở trees/)"), ("landmarks", "landmarks.glb", "công trình biểu tượng"),
         ("pigeon", "pigeon.glb", "bồ câu"), ("colliders", "colliders.glb", "va chạm (tùy chọn)"),
         ("nearDetail", "near_detail.glb", "chi tiết 3D gần camera: Near_<ix>_<iz>_NoCol (ban công, chuồng cọp, mái che, tầng lấn, tầng tum)"),
         ("props", "props.glb", "đồ trên mái: node Prop_<loại> (tank, solar, antenna, dish, tarp, plant, laundry, ac, box; tank2/tarp2 = biến thể màu)"),
         ("bikes", "bikes.glb", "xe máy đỗ (D28): node Bike_<kiểu>_v<k> + các mảnh; vị trí trong tiles/<t>/bikes.json"),
         ("roofProps", "roofprops.json", "vị trí đồ trên mái: {props:[{t,x,y,z,ry,s}]} tọa độ cảnh")]
ATLAS = [("albedo", "albedo.jpg"), ("albedo2k", "albedo_2k.jpg"), ("albedoDelit", "albedo_delit.jpg"), ("albedoDelit2k", "albedo_delit_2k.jpg"), ("normal", "normal.jpg"), ("meta", "meta.json")]   # web/assets/facade_atlas/ (real door/window photos)
ATTR = ["© OpenStreetMap contributors (ODbL)", "Textures: ambientCG (CC0)", "Esri World Imagery (không dùng trong v1)" if False else None]


def height_credits():
    """D30: credit the satellite height sources only when a data/raw/heights/<region>.json sidecar (pipeline/heights_sidecar.py) used them."""
    used = set()
    for rp in sorted(glob.glob(os.path.join(HERE, "regions", "*.json"))):       # only sidecars a region config names (a stray/other file must not add a credit)
        with open(rp, encoding="utf8") as f:
            rel = json.load(f).get("heightsSidecar")
        p = os.path.join(ROOT, rel) if rel else None
        if p and os.path.exists(p):
            with open(p, encoding="utf8") as f:
                used |= {k for k, v in json.load(f).get("_meta", {}).get("counts", {}).items() if v}
    out = []
    if "google" in used:
        out.append("Chiều cao nhà: Google Open Buildings 2.5D Temporal (CC BY 4.0; Sirko và cs. 2023, arXiv:2310.11622; dữ liệu Copernicus Sentinel), ước lượng từ ảnh vệ tinh, có thể lệch 1–2 tầng")
    if "gba" in used:
        out.append("Chiều cao nhà (bổ sung): GlobalBuildingAtlas LoD1, TU München (CC BY-NC 4.0; Zhu và cs. 2025, ESSD 17, 6647), chỉ dùng phi thương mại")
    return out


def listing(sub):
    d = os.path.join(ASSETS, sub)
    return {"dir": sub + "/", "files": {f: os.path.getsize(os.path.join(d, f)) for f in sorted(os.listdir(d)) if os.path.isfile(os.path.join(d, f))}} if os.path.isdir(d) else None


def v2(m, files, cl):
    """D18 manifest v2 (docs/D18_PLAN.md 1.3) ON TOP of the v1 keys (`files`, `bbox`, `coordinates`, `cell`, `totalBytes` stay: the v1 game and install.py read them).
    Builds regions/<id>/region.json from the tile.json files first. Contract: pipeline/README.md 'Hợp đồng D18 tile'."""
    regions = []
    rdir = os.path.join(ASSETS, "regions")
    for rid in sorted(os.listdir(rdir)) if os.path.isdir(rdir) else []:
        if not os.path.isdir(os.path.join(rdir, rid, "tiles")):
            continue
        reg = TL.build_region(rid, attribution=m["attribution"] if rid == TL.REGION_ID else None)     # other regions: their config's attribution (same bytes as the stage build)
        rp = os.path.join(rdir, rid, "region.json")
        regions.append({"id": rid, "name": reg["name"], "file": "regions/%s/region.json" % rid, "bytes": os.path.getsize(rp),
                        "thumb": ("regions/%s/thumb.jpg" % rid) if os.path.exists(os.path.join(rdir, rid, "thumb.jpg")) else None,
                        "tiles": len(reg["tiles"]), "regionBytes": reg["totalBytes"]})
    shared = {k: files.get(k) for k in ("treeModels", "props", "bikes", "facadeAtlas")}
    mp = os.path.join(ASSETS, "materials.glb")
    if os.path.exists(mp):
        st = TL.glb_stats(mp)
        shared["materials"] = TL.file_row(mp, "materials.glb", materials=sorted(st["materials"]), nodes=sorted(st["nodes"]),
                                           desc="textures + material list shared by all tile glb (tile glb carry no images): node Mat_<material name> per material")
    for key, sub in (("env", "env"), ("ground", "ground"), ("groundHi", "ground_hi")):
        shared[key] = listing(sub)
    m["version"] = 2
    m["shared"] = shared
    m["characters"] = cl
    m["regions"] = regions
    m["defaultRegion"] = regions[0]["id"] if regions else None


def main():
    files, total = {}, 0
    for role, name, desc in FILES:
        p = os.path.join(ASSETS, name)
        if os.path.exists(p):
            sz = os.path.getsize(p); total += sz
            files[role] = {"file": name, "bytes": sz, "desc": desc}
        else:
            files[role] = None                      # explicit "absent": the web does not probe for it (no 404)
    fa = os.path.join(ASSETS, "facade_atlas")
    atlas_files = {}
    for key, name in ATLAS:
        p = os.path.join(fa, name)
        if os.path.exists(p):
            sz = os.path.getsize(p); total += sz
            atlas_files[key] = {"file": "facade_atlas/" + name, "bytes": sz}
    files["facadeAtlas"] = ({"file": "facade_atlas/meta.json", "bytes": atlas_files["meta"]["bytes"] if "meta" in atlas_files else 0, "files": atlas_files, "desc": "ảnh cửa/mặt tiền thật cắt từ Wikimedia Commons: albedo 4096 + 2K (ô cắt SÁT lỗ cửa) + albedo_delit 4096 + 2K (đã khử bóng nắng, dùng cho cửa 3D), normal 2048, meta.json (ô: id, type, u0 v0 u1 v1 gốc trên-trái, aspect, glass_rect; swatches: id, kind paint/louvre/iron/plaster/interior, u0 v0 u1 v1, m = số mét phủ bởi cả mảnh). Vật liệu M_facadeAtlas trong near_detail.glb (cửa 3D thật: khung, nan chớp, song sắt, kính) dùng ảnh này - uv lấy thẳng, gốc trên-trái"}
                            if atlas_files else None)
    cl, cbytes = {}, 0       # D19 characters: web/assets/characters/<id>.glb (built by pipeline/characters/) + the pigeon (bocau)
    for cid, cname, cfile in (("chimlac", "Chim Lạc", "characters/chimlac.glb"), ("hac", "Hạc", "characters/hac.glb"), ("co", "Cò trắng", "characters/co.glb"), ("bocau", "Bồ câu", "pigeon.glb")):
        p = os.path.join(ASSETS, cfile)
        if os.path.exists(p):
            sz = os.path.getsize(p); cl[cid] = {"file": cfile, "bytes": sz, "name": cname}
            if cid != "bocau":
                cbytes += sz; total += sz
    files["characters"] = ({"file": cl["chimlac"]["file"] if "chimlac" in cl else "characters/", "bytes": cl["chimlac"]["bytes"] if "chimlac" in cl else 0, "total": cbytes, "list": cl, "desc": "nhân vật chọn được (D19): id -> glb có skin + 5 hoạt ảnh Idle/Walk/Flap/Glide/Land, gốc ở chân, mặt -Z, mét; bocau dùng pigeon.glb"} if cl else None)
    td = os.path.join(ASSETS, "trees")
    for f in (sorted(os.listdir(td)) if os.path.isdir(td) else []):
        sz = os.path.getsize(os.path.join(td, f)); total += sz
        files["tree_" + f] = {"file": "trees/" + f, "bytes": sz, "desc": "tree library asset"}
    m = {"version": 1, "built": "2026-12-18", "coordinates": {"origin": {"lat": geo.ORIGIN_LAT, "lon": geo.ORIGIN_LON},
         "axes": "+X east, +Y up, -Z north (metres)", "waterY": geo.WATER_Y},
         "bbox": {"south": geo.BBOX[0], "west": geo.BBOX[1], "north": geo.BBOX[2], "east": geo.BBOX[3]},
         "cell": {"size": 100, "name": "Bldg_<ix>_<iz>, ix=floor(x/100), iz=floor(z/100) in scene metres"},
         "files": files, "totalBytes": total,
         "attribution": ["© OpenStreetMap contributors (ODbL)", "Textures, vỏ cây, ảnh lá: ambientCG.com (CC0)", "Ảnh tham chiếu cây: Wikimedia Commons (xem data/raw/trees/refs/refs.json)", "Chữ trên biển hiệu: font Inter (SIL OFL 1.1), đã vẽ sẵn vào texture"]}
    mp = os.path.join(fa, "meta.json")
    if atlas_files and os.path.exists(mp):       # credit line must say "cửa"/"facade": the web hides its own duplicate credit when it sees that
        meta = json.load(open(mp, encoding="utf8"))
        seen, parts = set(), []
        for a in meta.get("attribution", []):
            k = (a.get("author"), a.get("licence"))
            if k not in seen:
                seen.add(k); parts.append("%s (%s)" % k)
        m["attribution"].append("Ảnh cửa và mặt tiền (Wikimedia Commons, bản phái sinh CC BY-SA 4.0): " + "; ".join(parts) + ". Chi tiết từng ảnh: web/assets/facade_atlas/meta.json")
    m["attribution"] += height_credits()
    v2(m, files, cl)
    tmp = os.path.join(ASSETS, "manifest.json.tmp")
    json.dump(m, open(tmp, "w", encoding="utf8", newline="\n"), ensure_ascii=False, indent=1)  # LF like the repo
    os.replace(tmp, os.path.join(ASSETS, "manifest.json"))
    print("manifest:", {k: v.get("bytes") for k, v in files.items() if v})


if __name__ == "__main__":
    main()
