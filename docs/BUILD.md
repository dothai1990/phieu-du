# BUILD — dựng lại asset thành phố từ đầu (rebuild-grade)

Cập nhật: 2026-12-18. Phạm vi: `web/assets/{city.glb, trees.json, trees_models.glb, manifest.json}` (landmarks.glb / pigeon.glb do agent khác dựng, xem `docs/` của họ). Quyết định: [SPEC.md](SPEC.md). Mô tả file code: `pipeline/README.md`, `pipeline/_docs/`.

## 0. Điều kiện
- Windows, Python 3 hệ thống (3.10+, chỉ cần thư viện chuẩn cho các script tải), Blender 4.5.18 LTS portable do `python setup/install.py pipeline` tải và cài (đường dẫn in bằng `python setup/blender_path.py`; xem [INSTALL.md](INSTALL.md)) (Python 3.11 + numpy đi kèm; **không có PIL** nên mọi xử lý ảnh làm bằng `bpy`).
- Mạng công ty: dùng `urllib` + `ssl.create_default_context()` (kho chứng chỉ Windows). Không dùng curl trong bash. Proxy cắt file >50 MB → `pipeline/fetch_chunked.py <url> <dest>` (đã dùng tải Blender: `https://download.blender.org/release/Blender4.5/blender-4.5.18-windows-x64.zip`).
- Đặt biến môi trường `PYTHONUTF8=1` khi chạy Python hệ thống (JSON OSM có chữ Việt, mặc định Windows là cp1252).

## 1. Cài Blender + BlenderGIS (làm 1 lần)
```
python setup/install.py pipeline        # tải Blender 4.5.18 + BlenderGIS (ghim trong setup/tools.lock.json), cài vào <repo>/tools/ (đổi bằng --tools-dir hoặc HOGUOM_TOOLS)
BLENDER="$(python setup/blender_path.py)"
"$BLENDER" -b --python pipeline/bgis_check.py
```
Cài tay (nếu cần): giải nén zip BlenderGIS vào `<blender>/portable/scripts/addons/BlenderGIS` (thư mục `portable` → config nằm trong thư mục tool).
`bgis_check.py` bật add-on (`addon_utils.enable("BlenderGIS", default_set=True, persistent=True)`), import thử `BlenderGIS.core.proj.srs`, `core.basemaps`, `operators.io_import_osm`, `core.georaster` (đều OK 2026-12-17) rồi lưu userpref vào `portable/config/`. Lưu ý: lần bật đầu BlenderGIS tự tải `freeimage-3.18.0-win64.dll` vào `%LOCALAPPDATA%\imageio\` (ngoài thư mục tool).

### BlenderGIS làm gì / Python thuần làm gì (quyết định)
| Việc | Cách | Lý do |
|---|---|---|
| Cài + bật add-on, import module | BlenderGIS (headless OK) | Xác nhận dùng được |
| Tải OSM | Python thuần (`fetch_osm.py`, Overpass + mirror) | Toán tử OSM của BlenderGIS (`io_import_osm`) cần viewport/bbox từ View3D và tải 1 lần không retry/mirror; Overpass hôm nay quá tải nên cần retry |
| Phép chiếu | `pipeline/geo.py` (theo hợp đồng SPEC) | BlenderGIS dùng pyproj/EPSG, lệch gốc so với hợp đồng |
| Dựng hình | bpy/numpy (soup → mesh) | Kiểm soát UV mét, vertex color, gộp ô 100 m |
| Ảnh nền Esri | **không dùng ở v1** (xem BUILD §7) | Giới hạn thời gian; ảnh vệ tinh có bóng nhà dính sẵn, lệch với nhà dựng |

## 2. Dữ liệu OSM (cache `data/raw/osm/<vùng>/base_20261217/<lớp>.json` + `data/raw/osm/<vùng>/tiles/<tx>_<tz>.json.gz`, không tải lại nếu đã có)
```
PYTHONUTF8=1 python pipeline/fetch_osm.py                                  # khôi phục: 6 file nền ha-noi còn thiếu
PYTHONUTF8=1 python pipeline/fetch_osm.py --region ha-noi --tiles missing   # D18: tile của vùng chưa có dữ liệu (rect + viền 100 m)
PYTHONUTF8=1 python pipeline/fetch_osm.py --region ha-noi --tiles 4_0       # hoặc chọn tile tx_tz; --dry-run để xem trước
```
Tile nằm trong bbox v1 dùng ảnh chụp nền `base_20261217` và KHÔNG tải lại; sổ `data/raw/osm/<vùng>/ledger.json` ghi nguồn từng tile. Chi tiết: `pipeline/README.md` mục "Vùng + tải OSM theo tile".
POST tới `https://overpass-api.de/api/interpreter`, rồi `https://overpass.private.coffee/api/interpreter`, `https://maps.mail.ru/osm/tools/overpass/api/interpreter` (mirror này lỗi chuỗi chứng chỉ, bỏ qua); header `User-Agent` bắt buộc; thử lại 6 vòng, nghỉ 10·n giây. bbox `21.0215,105.8455,21.0355,105.8585`. Lớp (truy vấn nằm trong `fetch_osm.py`): `buildings` (way+relation `building`, `building:part`), `highways` (+railway), `water`, `green` (park/garden/pitch/grass/forest/wood/tường rào/embankment/pier/tree_row), `trees` (node `natural=tree`), `landmarks` (tourism/historic/place_of_worship/bridge/man_made). **Bắt buộc `out geom;`** (không phải `out geom tags;` — dạng này làm relation mất `members`) và `out;` cho node cây (không có `tags` thì mất lat/lon).

## 2b. Chiều cao nhà theo dữ liệu (D30) — Cập nhật: 2026-12-23
`data/raw/heights/<vùng>.json` đã có trong git → dựng KHÔNG cần bước này. Chỉ chạy khi đổi OSM/vùng/hiệu chỉnh:
```
python pipeline/heights_sidecar.py ha-noi           # Google 2.5D (ô 1,6 GB, tải theo đoạn, tiếp tục được) → GBA dự phòng → ghi sidecar
python pipeline/heights_sidecar.py ha-noi --check   # dry-run: tỉ lệ nguồn, tầng trước/sau, MAE bộ giữ riêng, kiểm bất thường
```
Cache `data/raw/heights/google/`, `gba/` chỉ trên máy (ô có sẵn ở `experiments/realdata/cache/gt_tile/` được hard link, không tải lại). Bật/tắt theo vùng: khóa `heightsSidecar` trong `pipeline/regions/<id>.json`. Chi tiết: `pipeline/_docs/heights_sidecar.py.md`.

## 3. Texture (cache `data/raw/textures/<alias>/{diff,nor}.jpg`)
```
PYTHONUTF8=1 python pipeline/fetch_textures.py
```
12 vật liệu ambientCG CC0 1K-JPG (`https://ambientcg.com/get?file=<ID>_1K-JPG.zip`), bảng ID ở `docs/research/textures.md`. (Poly Haven CDN 503 hôm đó.)

## 4. Dựng (một lệnh)
```
PYTHONUTF8=1 "$(python setup/blender_path.py)" -b -t 5 --python pipeline/build_city.py
```
Chạy lại cùng lệnh là làm tiếp (các bước đã có `data/work/<bước>.done` thì bỏ qua; bước `cells` bỏ qua từng ô đã có `.npz`; `export` luôn chạy lại). Ưu tiên BELOW_NORMAL tự đặt (ctypes). Thứ tự bước và đầu ra:

| Bước | Việc | Đầu ra |
|---|---|---|
| tex | thu nhỏ texture (1024 cho tường/đường/vỉa hè, 512 còn lại), nâng sáng + giảm bão hòa ảnh tường, vẽ thẻ lá `leaf.png` | `data/work/tex/` |
| ptex | `texgen.py`: ô tường cửa sổ `wallwin_a/b` (1024², 6,0×6,6 m), ô tường không cửa `wallbay`, mái `roofcl`/`rooftin2`, atlas sprite `detail_atlas.png` + `atlas.json` (biển chữ Việt chung chung vẽ từ font Inter OFL của Blender). Không tải gì từ mạng; ~15 s–2,5 phút | `data/work/tex/` |
| prep | đọc OSM, bỏ nhà trong hồ/đảo/công trình biểu tượng, tính chiều cao (D4), chọn nhà vùng chi tiết | `data/work/prep.pkl` |
| base | nền (có khoét hồ), đảo, nước `Water`, kè đá `Embankment` | `data/work/cells/{Ground_Base,Water,Embankment}.npz` |
| cells | mỗi ô 100 m: `Bldg_<ix>_<iz>` (nhà vùng xa do `pipeline/bldg.py`: chia lô theo mặt tiền, 5 kiểu nhà, tường/mái dốc thật; vật liệu `bfacade`/`broof` mang thuộc tính đỉnh `_ba`/`_bl` cho shader `web/src/buildingmat.js`; có va chạm), `Detail_<ix>_<iz>_NoCol` (chi tiết kit, không va chạm), `Ground_<ix>_<iz>` (đường, lề, cỏ) | `data/work/cells/*.npz` |
| wires | cột điện + dây võng + dây thả + xe máy đỗ (`Wire_<ô>.npz`, gộp vào Detail) và vỉa hè 12 cm (`Side_<ô>.npz`, gộp vào Ground) | `data/work/cells/*.npz` |
| trees | từ 2026-12-18 chạy riêng: `python pipeline/treegen_fetch.py && python pipeline/build_trees.py --lib` (Python thường, ~1,5 phút); bước `trees`/`export` của build_city bỏ qua cây nếu có `web/assets/trees/lib.json` | `web/assets/trees.json`, `trees_models.glb`, `trees/*` |
| export | ghép mesh + vật liệu trong Blender, xuất GLB Draco, ghi manifest | `web/assets/city.glb`, `trees_models.glb`, `manifest.json`, `data/work/city.blend` |
| preview | (không chạy mặc định) dựng ảnh Eevee | `data/preview/preview_*.png` |

Chỉ chạy vài bước: thêm `-- tex prep ...`; làm lại bước: `-- cells export --force cells`. Sau khi sửa code sinh hình phải `--force cells` (hoặc xóa `data/work/cells/Bldg_*.npz`); sửa vật liệu/xuất thì chỉ cần `-- export`. Xem ảnh: `... -- preview`.

Thời gian trên máy này (5 luồng): tex ~12 s, ptex ~15 s, prep ~5 s, base ~1 s, cells ~190 s, wires ~6 s, trees ~10 s, export ~25 s, preview ~4 phút.
Vòng 2 (D15): đổi texture/atlas → `-- ptex prep base cells wires trees export --force ptex` (~5 phút); chỉ đổi `kit.py`/`citygen.py` → `-- cells wires trees export --force cells`; chỉ đổi `wires.py` → `-- wires export --force wires`.

## 5. Sau khi agent landmarks/pigeon xong
Thứ tự: `build_city` → `build_landmarks` → `build_pigeon`. Cả 3 (export của city, landmarks, pigeon) tự gọi `write_manifest.main()` ở cuối nên manifest luôn khớp byte file trên đĩa; chỉ chạy tay `python pipeline/write_manifest.py` sau khi sửa file asset bằng cách khác (chỉ liệt kê file đang tồn tại trong `web/assets/`). `build_landmarks` cần `data/work/tex/leaf.png` (bước `tex` của build_city chạy trước).
`--force <bước>` của build_city xóa luôn marker/đầu ra của các bước sau nó.

## 6. Quy ước đầu ra (cho web)
- Chi tiết không va chạm: mesh `Detail_<ix>_<iz>_NoCol` (web bỏ mọi tên chứa `_NoCol` khỏi va chạm); vật liệu `M_atlas` (alphaMode MASK, doubleSided, vá sau export).
- Nhà: node `Bldg_<ix>_<iz>`, `ix=floor(x/100)`, `iz=floor(z/100)` (mét cảnh, có thể âm). Đường/nền/cỏ: `Ground_<ix>_<iz>`, `Ground_Base`. Nước hồ: mesh `Water` (y = −0.6). Kè: `Embankment`.
- Vertex color `COLOR_0` (nhân với texture) mang màu nhuộm tường/mái/biển hiệu; vật liệu `M_paint` chỉ có vertex color.
- Mọi UV tính theo mét thế giới (tường /3 m, đường /4 m, đất /3 m, nước /20 m).
- `trees.json`: `{"trees":[{x,z,y,h,r,s,v,yaw}], "info":...}`; `s` loài, `v` biến thể, scale = h / H (xem web/README.md "trees.json"). Cập nhật: 2026-12-18.

## 7. Chưa làm / ghi chú
- Ảnh Esri World Imagery (z17–18) chưa dùng: nếu thêm, URL `https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}` cache vào `data/raw/esri/`, ghi "Esri World Imagery".
- `colliders.glb` không tạo (web dùng mesh nhà + BVH).


## Landmarks & pigeon (công trình biểu tượng + bồ câu)
Cập nhật: 2026-12-18 (chữ cầu Thê Húc v9: sửa tỉ lệ glyph + chữ nét rõ ở 1,5 m, ảnh `data/preview/thehuc_text_close*.png`; `thehuc_preview.py` thêm view `textclose`/`plaqueclose`; landmarks.glb 7,37 MB; Tháp Rùa dựng theo ảnh thật: `thaprua.py` + texture thủ tục tự sinh khi dựng, cache `data/raw/textures/landmarks/thaprua/`, ảnh tham chiếu `data/raw/landmarks/refs/thaprua/`; cầu Thê Húc + Đắc Nguyệt Lâu: `thehuc.py`, texture cache `data/raw/textures/landmarks/thehuc/`, ảnh `refs/thehuc/`, kiểm riêng bằng `thehuc_preview.py` + `thehuc_cmp.py`; lệnh dựng không đổi). Mã: `pipeline/landmarks/`, `pipeline/pigeon/` (README + `_docs/` từng file). Nghiên cứu/nguồn/số `verify`: `docs/research/landmarks.md`. Ra: `web/assets/landmarks.glb` (~6,4 MB, Draco; node gốc `ThapRua`, `CauTheHuc`, `DenNgocSon`, `ThapBut`; mesh `CauTheHuc_DeckCollider` = sàn va chạm vô hình), `web/assets/pigeon.glb` (~1 MB, skinned, clip `Idle Walk Flap Glide Land`).
Chạy từ gốc repo (Python hệ thống chỉ dùng thư viện chuẩn; Blender như mục 0):
```
python pipeline/landmarks/fetch_osm.py                                  # data/raw/landmarks/osm.json
python pipeline/landmarks/fetch_textures.py                             # ambientCG (Poly Haven CDN 503 ở mạng này)
python pipeline/fetch_textures.py                                       # + xuất web/assets/ground/ (texture nền cỏ cho web, 2026-12-18)
sh pipeline/landmarks/blend.sh pipeline/landmarks/build_landmarks.py    # landmarks.glb (blend.sh dùng -t 4; 2026-12-18: không còn thẻ sậy, cỏ thật mọc ở web/src/grass.js)
sh pipeline/landmarks/blend.sh pipeline/pigeon/build_pigeon.py          # pigeon.glb (+ data/raw/pigeon/pigeon.blend)
sh pipeline/landmarks/blend.sh pipeline/landmarks/preview.py landmarks  # ảnh data/preview/landmarks_*.png
sh pipeline/landmarks/blend.sh pipeline/landmarks/preview.py pigeon     # ảnh data/preview/pigeon_*.png
python pipeline/landmarks/verify_glb.py web/assets/landmarks.glb web/assets/pigeon.glb
```
`blend.sh` = `blender -b -t 5 --python`; script tự hạ ưu tiên BELOW_NORMAL. Texture nhuộm/thu nhỏ được cache ở `data/raw/textures/landmarks/tinted/` (xóa thư mục đó để tạo lại).
Quy ước: tọa độ qua `geo.to_blender()`; xuất `export_yup=True` (+X Đông, −Z Bắc); bồ câu mặt Blender +Y = glTF −Z, gốc ở chân. Đảo (Tháp Rùa, Ngọc Sơn) dùng đường viền OSM, mặt đảo +0,3 m, viền đá xuống −1,5 m (mặt hồ −0,6 m). Tháp Bút dựng trên gò đất cao 1,3 m.


## Realism 1–4 (2026-12-18): AO, chi tiết gần, đồ mái, bất đều
Lệnh (đủ, ~12 phút ở `-t 3`, có thể chạy lại từng bước): `PYTHONUTF8=1 "$(python setup/blender_path.py)" -b -t 3 --python pipeline/build_city.py -- cells wires trees export near props --force cells`. Bước `cells` ghi thêm `data/work/hmap.npz` (raster độ cao cho AO), `Near_<ô>_NoCol.npz`, `RoofProps_<ô>.json`; `export` tính `_AO`; `near` → `web/assets/near_detail.glb`; `props` → `props.glb` + `roofprops.json`. Chỉ đổi props: `-- props --force props`. Ảnh kiểm: `blender -b -t 3 --python pipeline/preview_near.py` → `data/preview/near_*.png`. Hợp đồng với web: `pipeline/README.md` mục "Hợp đồng realism".

**D24 bước C (cửa thật gần camera, 2026-12-18)**: `near_detail.glb` có thêm vật liệu `M_facadeAtlas` (cửa sổ lõm thật, uv từ `web/assets/facade_atlas/meta.json`). Chỉ dựng lại phần này (không đụng nền/đường): `rm data/work/cells/{Bldg_,Near_,RoofProps_}* data/work/{cells,export,near}.done` rồi `PYTHONUTF8=1 "$(python setup/blender_path.py)" -b -t 3 --python pipeline/build_city.py -- cells export near` (~12 phút; `Ground_*` được giữ, `_AO` mặt đất tính lại lúc export với `ao.refine_ground`). Kiểm: `NODE=<node.exe> python pipeline/wl_check.py` (port cửa sổ + seed trên lưới), ảnh `blender -b -t 3 --python pipeline/preview_win.py` → `data/preview/c_near_*.png`. Đổi `facade_atlas/meta.json` (thêm ô) chỉ cần dựng lại `cells export near`. Chi tiết hợp đồng: `pipeline/README.md` mục "Hợp đồng cửa thật gần camera".

**D24 vòng 2 (cửa 3D thật, 2026-12-18)**: (1) atlas v2: `python -I pipeline/facade_atlas/pack_atlas.py` (đọc `data/work/facade_atlas/cells/*.png` từ `rectify.py`; ra `albedo{,_2k,_delit,_delit_2k}.jpg`, `normal.jpg`, `meta.json` v2 có `swatches`); (2) chỉ dựng lại Near_* + xuất: `NEAR_ONLY=1 NEAR_EXPORT=1 "$(python setup/blender_path.py)" -b -t 3 --python pipeline/build_city.py` (~6 phút, ghi `data/work/build_*.log`; ô con: `NEAR_ONLY="-2_-7,1_-7"`); log cuối có `window stats (style, lod): [số cửa, tam giác]`; (3) `python pipeline/write_manifest.py`, `python setup/make_data_manifest.py`, `python setup/install.py all --check --tools-dir <thư mục Blender>`; (4) xem trước: `blender -b -t 3 --python pipeline/preview_win.py` -> `data/preview/w3d_*.png`. Hợp đồng: pipeline/README.md mục "Hợp đồng cửa 3D THẬT".

**Khôi phục ảnh gốc atlas cửa + cây (Cập nhật: 2026-12-21)**: ảnh Wikimedia `data/raw/facade_refs/*.jpg` nằm ngoài git (chỉ `refs.json`). Muốn cắt lại atlas sau khi clone: `python -I pipeline/facade_atlas/restore_refs.py` (tải lại ảnh còn thiếu theo `url`, ≥2,2 s/yêu cầu, lùi khi 429, ghi nguyên tử, chạy lại được) rồi `rectify.py` -> `pack_atlas.py` (xem `pipeline/facade_atlas/README.md`). Chỉ chạy web/dựng lại near thì KHÔNG cần ảnh gốc (đã có `web/assets/facade_atlas/`). `meta.json["exclude"]` = ô có chữ (winunit.py đọc từ đó). Kiểm cây: `python pipeline/build_trees.py && python pipeline/check_trees.py` (cây chèn thêm cách mặt nhà >= 2,6 m, cách nhau >= 12 m; quét 3x3 ô nhà 20 m).

**D18 P3a: dựng theo tile (staging)**: `PYTHONHASHSEED=0 PYTHONUTF8=1 "$(python setup/blender_path.py)" -b -t 3 --python pipeline/build_city.py -- --region ha-noi --tiles missing|all|tx_tz,...` (ra `data/work/ha-noi/stage/`, KHÔNG ghi `web/assets/`; chạy lại cùng lệnh = làm tiếp, `--force` dựng lại). Kiểm: `python pipeline/seam_check.py --tiles <các tile>`, `python pipeline/check_tiles.py --stage data/work/ha-noi/stage`; ảnh: `blender -b -t 2 --python pipeline/preview_p3a.py -- --stage data/work/ha-noi/stage --tiles … --out data/preview/p3a_tiles.png`. Chi tiết: `pipeline/README.md` mục "D18 P3a".

## D29 resolver (tên địa điểm → vùng đề xuất) — Cập nhật: 2026-12-23
Không cần Blender; Python 3.10+ thư viện chuẩn; chạy từ gốc repo. Chi tiết: `pipeline/regionsetup/README.md`.
```
python -m pipeline.regionsetup "ho guom"                       # ứng viên đã xếp hạng + đề xuất vùng cho #1
python -m pipeline.regionsetup "tay ho" --pick 4 --json --out data/work/regionsetup/x.json
python -m unittest pipeline.regionsetup.tests.test_resolver     # offline từ cassette data/raw/geocode_cache/ (30 truy vấn)
```
- Chuỗi: Nominatim (chuỗi gốc + biệt danh/viết tắt/sửa chính tả/tên Hán-Việt) → nếu yếu: Wikipedia suggestion (vi/en; ja/zh khi chữ CJK) → bỏ dần từ cuối. Nominatim ≤ 1 req/s, cache mọi phản hồi, chỉ gọi khi bấm.
- Đề xuất = config `pipeline/regions/<id>.json` (kiểm bằng `region.RegionConfig`) + số tile + gợi ý phủ (Overpass `out count`, Google 2.5D theo nước, GBA toàn cầu, Mapillary cần token, cờ Trung Quốc GCJ-02). Không tự ghi vào `pipeline/regions/`.
- Thêm truy vấn thử: sửa `CASES` trong `pipeline/regionsetup/tests/test_resolver.py`, chạy `python -m pipeline.regionsetup.tests.test_resolver --record` (online) một lần.
