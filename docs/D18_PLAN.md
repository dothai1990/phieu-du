# D18 — Nhiều vùng, lưới ô, tải theo ô (KẾ HOẠCH, chưa làm)

> Đã duyệt (anh, 2026-12-21): tile 200 m (2×2 ô 100 m) cho file + tải/gỡ (Q1).

Cập nhật: 2026-12-21 · Trạng thái: thiết kế (Opus), chờ anh duyệt mục 0 · Đọc kèm: `docs/SPEC.md` (D3, D11, D18, D21–D27, "Hợp đồng"), `pipeline/README.md` (hợp đồng realism / cửa thật / cửa 3D / phủ cửa), `web/README.md`, HANDOFF (quy tắc thường trực đầu file).

Hiện tại: 1 vùng nạp một lần — `city.glb` 18,4 MB (ô 100 m `Bldg_/Ground_/Detail_<ix>_<iz>`, web gộp tile 300 m, va chạm = BVH từng ô), `near_detail.glb` 29,7 MB (234 `Near_<ix>_<iz>_NoCol`, bảng tra R8 tắt cửa vẽ), `landmarks.glb`, `trees.json` + thư viện cây, `props.glb` + `roofprops.json`, atlas cửa, manifest v1 (bbox → biên D27). Mục tiêu: thế giới = vùng (gốc + phép chiếu riêng) gồm các ô, web tải/gỡ theo khoảng cách, mở rộng phụ cận mà ô cũ giữ nguyên từng byte, chọn vùng ở màn hình bắt đầu, sẵn cho Android (D21).

## 0. Quyết định chính (cần anh duyệt)

| # | Quyết định | Lý do |
|---|---|---|
| Q1 | **Ô logic (cell) = 100 m** giữ nguyên: chủ sở hữu, tên node `Bldg_/Ground_/Detail_/Near_<ix>_<iz>`, bảng tra cửa vẽ, ghim seed. **Ô tải (tile) = 200 m = 2×2 cell**: đơn vị file và đơn vị tải/gỡ. `tx = floor(x/200)`, `tz = floor(z/200)` (mét cảnh, có thể âm); cell của tile: `ix ∈ {2tx, 2tx+1}`. D18 ghi "ô 100 m" → sửa chữ D18 thành "cell 100 m, file theo tile 200 m". | 100 m: vùng hiện tại ≈ 240 tile × 4 file ≈ 1.000 file, gấp 4 lần yêu cầu HTTP/giải mã Draco/draw call. 300 m: file near 9 cell (≈1,1 MB) bị tải xa hơn hẳn tầm near 90–230 m, gỡ thô → tốn bộ nhớ Android. 200 m: tầm near ≤ 230 m ≈ vòng 1 tile; trùng chunk 200 m sẵn có của `props.js`/`trees.js`; ~6 vật liệu × ~50 tile ≈ 300 draw = ngang mức gộp 300 m hiện tại (đã đạt fps). |
| Q2 | **Vùng (region)** = id + gốc lat/lon + mặt phẳng tiếp tuyến riêng (công thức `geo.py`). Mỗi lúc chỉ 1 vùng hoạt động; đổi vùng = gỡ hết, nạp vùng mới. Vùng `ha-noi` giữ gốc tâm hồ `21.0288, 105.8525` → mọi toạ độ hiện tại không đổi. Bán kính vùng ≤ ~8 km (méo tỉ lệ tiếp tuyến ≈ 0,25 m ở 2 km, ~1,5 m ở 5 km, vẫn liền mạch trong vùng vì cùng công thức; float32 ~1 mm ở 8 km); xa hơn hoặc thành phố khác = vùng mới. | D18. |
| Q3 | **Chủ sở hữu theo tâm**: nhà OSM thuộc tile chứa tâm đa giác nhà; mọi lô của nhà đó vào tile chủ (cell của lô = cell chứa tâm lô, kẹp vào 4 cell của tile chủ). Đường/cỏ/nền **cắt đúng mép tile** (không theo tâm) để mép khít. Bảng đủ ở 2.3. | Không trùng/không mất nhà; lô cắt ngang mép không phải dựng 2 nơi. |
| Q4 | **Ô cũ bất biến**: khi mở rộng chỉ dựng tile còn thiếu; tile cũ không bao giờ ghi lại nếu không có `--rebuild`. Bảo đảm bằng: ảnh chụp OSM theo tile (có viền), sổ chủ sở hữu (ledger), seed theo OSM id/lô, mã `gen` mỗi tile, kiểm `tile_repro_check`. Mốc bắt đầu bảo đảm = lần dựng theo tile đầu tiên (bước S4), không phải `city.glb` v1. | D18 "ô cũ giữ nguyên". |
| Q5 | **LOD**: L0 = near (hình thật gần), L1 = city (nhà/đất/chi tiết + va chạm), L2 = khối xa 800 m (làm sau, bắt buộc trước Android). | Bảng 1.2. |

## 1. Dữ liệu trên đĩa

### 1.1 Cây thư mục
```
web/assets/
  manifest.json                 v2 toàn cục: file dùng chung + danh sách vùng + characters (D19)
  facade_atlas/ trees/ trees_models.glb props.glb env/ ground/ ground_hi/ characters/   dùng chung (đường dẫn KHÔNG đổi)
  regions/<id>/region.json      chỉ mục vùng (1.3)
  regions/<id>/thumb.jpg        ảnh nhỏ cho màn chọn vùng
  regions/<id>/features/water.glb      mặt nước (Water_<n>) + kè (Embankment_<n>) của vùng — luôn nạp
  regions/<id>/features/landmarks.glb  công trình biểu tượng của vùng (ha-noi: landmarks.glb hiện tại, chuyển chỗ)
  regions/<id>/tiles/<tx>_<tz>/city.glb    Bldg_/Ground_/Detail_<ix>_<iz>[_NoCol] của 4 cell (cùng tên, vật liệu, thuộc tính đỉnh như nay)
  regions/<id>/tiles/<tx>_<tz>/near.glb    Near_<ix>_<iz>_NoCol của 4 cell (không có nếu tile không có near)
  regions/<id>/tiles/<tx>_<tz>/props.json  {props:[{t,x,y,z,ry,s}]} (định dạng roofprops.json)
  regions/<id>/tiles/<tx>_<tz>/trees.json  {trees:[{x,z,y,h,r,s,v,yaw}]} (định dạng trees.json)
  regions/<id>/far/<bx>_<bz>.glb     L2, khối 800 m (4×4 tile), bx = floor(x/800) — làm sau
pipeline/regions/<id>.json      cấu hình nguồn của vùng (2.1)
pipeline/regions/<id>/ledger/<tx>_<tz>.json   sổ chủ sở hữu tile (OSM id nhà/cây; commit git)
pipeline/styles/<kit>.py        bộ phong cách (ha-noi = hằng số hiện trong bldg/kit/texgen/trees chuyển sang)
data/raw/osm/<id>/tiles/<tx>_<tz>.json.gz   ảnh chụp OSM của tile + viền 100 m (mọi lớp, kèm ngày tải)
data/raw/osm/<id>/base_20261217/*.json       ảnh chụp toàn bbox hiện tại (chuyển từ data/raw/osm/), dùng cho mọi tile trong bbox cũ
data/work/<id>/tiles/<tx>_<tz>/{prep.pkl, cells/*.npz, <bước>.done, tile.json}   (git-ignore)
```

### 1.2 LOD theo tile
| Mức | Nội dung | File | Tầm hiện (Thấp/Cao/Tối đa/Điện thoại) | Va chạm |
|---|---|---|---|---|
| L0 | ban công, chuồng cọp, cửa 3D thật… | `near.glb` | như nay 112/175/230/80 m (tâm cell) + tải trước 60 m | không |
| L1 | nhà + đất + đường + `Detail_*_NoCol` + đồ mái + cây | `city.glb`, `props.json`, `trees.json` | 700/1000/1400/450 m (cạnh tile) | BVH cho tile trong 250 m quanh chim |
| L2 | khối nhà đơn giản (mái + 4 tường, `M_bfacade` cùng `_BA` để shader vẫn tô màu/cửa xa, không vát/gờ/AO), đất phẳng màu đỉnh; ~10–15 % tam giác L1 | `far/<bx>_<bz>.glb` | từ hết L1 tới cuối sương (~2,5 km) | không |

Ước lượng vùng hiện tại ≈ 60 tile: city trung bình ~0,3 MB, near ~0,5 MB (tile dày ~1,5 MB). Tổng ≈ như v1 (≈48 MB) + L2 ~3 MB.

### 1.3 Manifest v2
`web/assets/manifest.json` (toàn cục): `{"version":2, "shared":{treeModels, props, facadeAtlas{files…}, env…}, "characters":{…D19…}, "regions":[{"id":"ha-noi","name":"Hà Nội · Hồ Gươm","file":"regions/ha-noi/region.json","thumb":"regions/ha-noi/thumb.jpg"}], "defaultRegion":"ha-noi", "attribution":[…dùng chung…]}`. Trong lúc chuyển (S1–S5) vẫn giữ các khóa v1 (`files`, `bbox`, `coordinates`) để web cũ chạy.

`regions/<id>/region.json`:
```json
{"version":2, "id":"ha-noi", "name":"Hà Nội · Hồ Gươm",
 "origin":{"lat":21.0288,"lon":105.8525}, "projection":"tangent-v1", "axes":"+X east,+Y up,-Z north", "waterY":-0.6,
 "cell":100, "tile":200, "block":800, "cellRange":[ix0,iz0,ix1,iz1],
 "bbox":{"south":…,"west":…,"north":…,"east":…}, "style":"hanoi",
 "tiles":[{"t":[tx,tz], "rect":[x0,z0,x1,z1], "aabb":[x0,y0,z0,x1,y1,z1], "gen":"<sha8 mã dựng>", "osm":"<sha8 ảnh chụp>",
           "files":{"city":{"file":"tiles/3_-2/city.glb","bytes":…,"sha256":"…","tris":…,"gpu":…},
                    "near":{…}, "props":{…,"n":…}, "trees":{…,"n":…}}}],
 "far":[{"b":[bx,bz], "file":"far/0_-1.glb", "bytes":…, "sha256":"…", "tiles":[[tx,tz],…]}],
 "features":{"water":{"file":"features/water.glb",…}, "landmarks":{"file":"features/landmarks.glb",…, "nodes":["ThapRua","CauTheHuc","DenNgocSon","ThapBut"]}},
 "spawns":[{"id":"ho-guom","name":"Hồ Gươm","x":0,"y":28,"z":330,"yaw":0}],
 "attribution":["© OpenStreetMap contributors (ODbL)", "…"]}
```
`gpu` = byte ước lượng sau giải mã (tổng attribute + index, pipeline tính) cho ngân sách bộ nhớ. `rect` = ô lưới (chủ sở hữu, biên), `aabb` = hình thật (nhà lấn mép) cho cắt tầm nhìn/ưu tiên.

## 2. Pipeline

### 2.1 Cấu hình vùng + phép chiếu
- `pipeline/regions/ha-noi.json`: `id, name, origin, cell, tile, block, areas` (danh sách bbox lat/lon hoặc tile cần dựng), `osm` (ánh xạ tile → ảnh chụp: tile trong bbox cũ → `base_20261217`), `style` ("hanoi"), `detailZones` (vùng nhà kit mặt hồ — thay luật cứng trong `zone.classify`), `landmarks` (module `pipeline/landmarks/*.py` cần dựng), `spawns`, `attribution`.
- `geo.py`: thêm `class Region(origin)` có `to_scene/to_blender/from_scene/east_north`; hàm cấp module giữ nguyên = vùng ha-noi (landmarks/pigeon/characters không phải sửa). Mọi script tile nhận `--region <id>` và dùng `Region`.

### 2.2 Tải OSM theo tile
`fetch_osm.py --region <id> --tiles missing|tx_tz,…`: truy vấn hiện tại (6 lớp, `out geom;`) với bbox = rect tile + **viền 100 m**; ghi `.json.gz` nguyên tử (`.part` → `os.replace`), có rồi thì bỏ qua (D13). Overpass trả nguyên hình nhà/đường cắt qua bbox nên nhà dài vẫn đủ hình. Tile trong bbox cũ KHÔNG tải lại: dùng `base_20261217` (giữ đúng dữ liệu đã dựng).

### 2.3 Luật chủ sở hữu và mép (seam)
| Thứ | Thuộc tile nào | Ghi chú |
|---|---|---|
| Nhà OSM (và mọi lô, near unit, đồ mái, nhà kit `whole`) | tile chứa tâm đa giác nhà | ghi vào ledger lần dựng đầu; tile sau gặp id đã có chủ → chỉ dùng làm ngữ cảnh |
| Cell của lô | cell chứa tâm lô, kẹp vào 4 cell tile chủ | tránh 2 tile cùng ghi `Near_<ix>_<iz>` |
| Đường, lề, vỉa hè (`Side_`) | cắt polyline đúng rect tile rồi mới resample 4 m | hai bên mép kết thúc cùng đường cắt → khít; lề (kerb) tra lưới đường trong viền |
| Cỏ/công viên | đa giác ∩ rect tile rồi tam giác hóa | thay cách gom tam giác theo tâm (mép răng cưa) |
| `Ground_Base` | rect tile − mặt nước | hết tấm nền 1 khối cả bbox |
| Mặt nước, kè | đặc trưng vùng (`features/water.glb`) | hồ lớn hơn tile; thêm hồ khi mở rộng → dựng lại file này (nhỏ, không thuộc bảo đảm bất biến) |
| Cột điện / dây | cột: vị trí; nhịp dây: cột đầu | vị trí cột tính trên cả polyline (seed `road id`) rồi lọc |
| Cây | vị trí gốc | xem 2.5 |
| Công trình biểu tượng | đặc trưng vùng | `zone.prepare` vẫn bỏ nhà trùng landmark |

Phiên bản OSM khác nhau giữa 2 ảnh chụp: thứ có chủ dùng ảnh chụp của tile chủ; ngữ cảnh lấy từ ảnh chụp của tile chủ nếu đã dựng, không thì ảnh mới nhất.

### 2.4 Dựng theo tile + làm tiếp
- `build_city.py --region ha-noi --tiles missing|all|tx_tz,…` (mặc định `missing`). Một tiến trình Blender lặp các tile (`-t 3`, BELOW_NORMAL, ≤5 luồng tổng — D13), `PYTHONHASHSEED=0`, mọi vòng lặp duyệt theo thứ tự đã sắp.
- Mỗi tile: `prep` (nhà sở hữu + nhà ngữ cảnh trong viền **64 m**: AO dò tới 48 m, tìm mặt phố 18 m, chỗ trống tường hông 3 m) → `cells` (`make_lots`/`LotGrid`/`hmap` dựng trên tile + viền, chỉ ghi lô sở hữu; `pin_range` từng cell như nay) → `wires` → `export` (`city.glb` của tile) → `near` → `props` → `trees` → `tile.json` (bytes, sha256, tris, gpu, aabb, gen). Marker `data/work/<id>/tiles/<t>/<bước>.done`; file đích ghi `.tmp` rồi `os.replace`; tile xong khi có `tile.done`. Chạy lại cùng lệnh = làm tiếp.
- `write_manifest.py` v2 dựng `region.json` từ các `tile.json` (hàng của tile cũ chép nguyên), + manifest toàn cục; giữ khóa v1 tới S6.

### 2.5 Tất định, bất biến, cây
- `gen` = sha8 của các file pipeline dùng để dựng tile + phiên bản style kit + Blender 4.5.18. Mở rộng không chạm tile có `tile.done`. Đổi mã sinh hình → tile mới khác phong cách tile cũ; muốn đồng bộ thì `--rebuild all` chủ động (một lần, ghi HANDOFF).
- `pipeline/tile_repro_check.py <region> <t>`: dựng lại 1 tile vào thư mục tạm, so sha256 với file đang có (kỳ vọng bằng khi `gen` không đổi).
- `trees.py`: bỏ `random.Random(20261218)` dùng tuần tự và kiểm khoảng cách theo thứ tự → seed theo OSM id / hash toạ độ, giãn cách bằng "ưu tiên hash": ứng viên giữ lại nếu không có ứng viên hash cao hơn trong bán kính r (tính được cục bộ với viền, không phụ thuộc thứ tự). Cây của tile đã dựng là "đã chiếm" khi dựng tile mới. Vẫn giữ luật chừa cổng/trục cầu/Tháp Rùa. Bố cục cây vùng cũ đổi nhẹ một lần ở S4.
- `wires.py`: đã seed theo road id; chỉ cần lọc theo chủ sở hữu (2.3).

### 2.6 Phong cách theo vùng, L2
- `pipeline/styles/hanoi.py`: bảng kiểu nhà/tầng/màu/mái (`bldg.py`), luật loài cây theo phố (`trees.py`), biển/atlas (`texgen.py`, `kit.py`). Vùng mới chọn kit có sẵn hoặc thêm kit; landmarks theo danh sách trong cấu hình vùng.
- L2 (`far`): bước `far` đọc lô từ `prep.pkl` của 16 tile trong khối → hộp mái/tường + đất thô; khối dựng lại khi thêm tile vào khối (không thuộc bảo đảm bất biến, file nhỏ).

## 3. Web

### 3.1 Module
Mới: `src/stream.js` (bộ tải ô), `src/materials.js` (kho vật liệu dùng chung). Sửa: `assets.js` (`loadShared`, `loadRegion`, `loadTileLayer`, `mergeTiles` theo từng file tile), `world.js` (`addTile(key, meshes)`, `removeTile(key)`), `neardetail.js`, `props.js`, `trees.js`, `grass.js`, `water.js`, `groundmat.js` (dải ẩm theo `features/water`), `player.js` (`_bound`), `stage.js` (sương rìa), `config.js` (`CFG.stream`), `ui.js` + `index.html` (chọn vùng), `main.js`, `selftest.js`. Cờ `?stream=0|1`, `?region=<id>`, `?spawn=<id>`.

### 3.2 Bộ tải ô (`stream.js`)
- Trạng thái mỗi (tile, lớp): `none → fetching → decoded → attached (→ collision) → none`. Lớp: `city`, `near`, `props`, `trees`, `far`.
- Ưu tiên (nhỏ = trước): `d = khoảng cách camera tới aabb tile (xz)`; `score = d · (1 − 0.35·max(0, dot(hướng nhìn, hướng tới tile)))`, tile dưới chân/trong 1 tile luôn trước; điểm tải trước = vị trí + vận tốc × 3 s. Tile cần va chạm (≤ 250 m quanh chim) xếp trước tile chỉ cần vẽ.
- Đồng thời: tối đa 3 tải+giải mã (Điện thoại: 2; DRACOLoader dùng worker), **gắn vào cảnh tối đa 1 tile/khung và ≤ 4 ms** (gộp vật liệu, đăng ký) — phần thừa dời sang khung sau. Dựng BVH chia nhỏ như `world.register` (≤ 3 ms/khung).
- Gỡ: trễ (hysteresis) gỡ ở 1,25 × tầm hiện; hết ngân sách thì gỡ tile xa nhất/sau lưng trước (LRU theo `score`). Ngân sách (byte `gpu` trong region.json): Điện thoại 250 MB, Thấp 400, Cao 600, Tối đa 900 (đo lại ở W1). Gỡ = `removeFromParent`, `geometry.disposeBoundsTree()` + `geometry.dispose()` (mesh gộp + mesh ô), `InstancedMesh.dispose()`, xóa khỏi lưới `world`, KHÔNG dispose vật liệu dùng chung.
- Bản đồ chờ: lần đầu (và sau đổi vùng) chặn ở thanh tải tới khi có: city + va chạm các tile trong 300 m quanh điểm xuất phát, near trong tầm, `features/*`.

### 3.3 Va chạm theo tile
`world.addTile` nhận mesh `Bldg_/Ground_` (trừ `_NoCol`) của tile, mỗi item ghi `tileKey`; lưới 64 m giữ nguyên, `removeTile` xóa item khỏi mọi ô lưới. Landmarks + water là "tile vùng" luôn có. Chim vào tile chưa có va chạm (bay nhanh, máy chậm): coi như biên mềm tạm (giảm tốc ra phía đó, không dòng chữ) tới khi BVH xong. Về sau (tối ưu): pipeline xuất sẵn mesh gộp theo vật liệu cho mỗi tile và dựng BVH trên chính mesh vẽ → bỏ `mergeGeometries` lúc chạy và bản sao vị trí cho va chạm (đỡ ~40 % bộ nhớ hình city, quan trọng cho Android); BVH trong worker chỉ khi vendor có worker (hiện `three-mesh-bvh` chỉ có `index.module.js`).

### 3.4 Near + bảng tra cửa vẽ
`NearDetail` không còn dựng từ 1 glb: `addTile(key, gltf)` / `removeTile(key)` thêm/bớt cell. Lưới R8 cấp phát 1 lần theo `region.cellRange` (vùng 8 km ≈ 160×160 = 25 KB), `uNearG` = (ix0, iz0, nx, nz) của vùng; cell gỡ → ghi 0. Luật bật/tắt + bóng theo khoảng cách giữ nguyên. `facadeatlas.useAtlasOnNear` gọi qua kho vật liệu (3.7) nên chỉ gắn 1 lần.

### 3.5 Cây, đồ mái, cỏ, nước
- `trees.js`: `addTrees(key, list)` / `removeTrees(key)` trên danh sách chung; buffer instance mỗi biến thể cấp phát theo sức chứa, tăng gấp đôi khi thiếu; impostor bake 1 lần cho thư viện (không đổi).
- `props.js`: chunk 200 m = tile → `addTile(key, json)` tạo InstancedMesh của tile, `removeTile` dispose.
- `grass.js`: điểm rải lấy từ tam giác cỏ của tile vừa gắn; gỡ tile → bỏ chunk cỏ thuộc rect đó.
- `water.js`: gương bỏ tile đất/tile xa theo `aabb` tới mặt nước thay cho tên cố định. `world.setWater` nhận nhiều mặt nước.

### 3.6 Biên vùng bay (thay D27 bbox)
Biên = hợp các `rect` tile đã DỰNG trong region.json (không phải tile đang nạp, để biên không chạy theo việc tải). Khoảng cách tới biên = khoảng cách tới tile chưa dựng gần nhất (dò 3×3 tile quanh chim, đủ vì thụt 60 m + dải 40 m < 200 m); đẩy theo hướng ngược lại; `stage.setEdgeFog` dùng cùng khoảng cách; dòng "Hết khu vực" giữ nguyên. Vùng chữ L/lõm vẫn đúng.

### 3.7 Làm nóng shader khi tải theo ô
- `materials.js`: khi gắn tile, thay vật liệu mỗi mesh bằng bản dùng chung theo tên (`M_bfacade`, `M_broof`, `M_facadeAtlas`, `M_paint`, `M_grass`…), đã vá (`buildingmat`, `groundmat`, `tameMaterial`, `polygonOffset` lớp đất) một lần. Biến thể do GLTFLoader sinh (`vertexColors`, `flatShading` khi thiếu NORMAL) nằm trong khóa: kho giữ theo `tên + cờ`. Tile mới → không biên dịch chương trình mới.
- Làm nóng trước menu như nay, trên vòng tile xuất phát + một mesh mồi ẩn cho mỗi vật liệu trong kho (kể cả bóng/độ sâu) để mọi chương trình có sẵn dù tile xuất phát thiếu loại nhà nào. Upload hình học vẫn xảy ra ở khung đầu → đã rải bằng luật "1 tile/khung".
- Kiểm: `renderer.info.programs.length` không tăng khi bay qua 5 tile (selftest).

### 3.8 Chọn vùng + điểm xuất phát
Màn bắt đầu: danh sách vùng từ manifest (tên + ảnh nhỏ; 1 vùng thì chỉ hiện tên như nay), mỗi vùng có các điểm xuất phát (`spawns`). Nhớ lựa chọn trong `localStorage` (`phieudu.region`, bọc try/catch). Đổi vùng giữa chừng: về menu, gỡ hết tile + features, nạp vùng mới. Chữ giao diện: agent làm UI phải nạp skill `tu-ngu-giao-dien` trước khi viết chữ.

## 4. Chuyển đổi từng bước (game luôn chơi được)

| Bước | Việc | Trạng thái game | Kiểm |
|---|---|---|---|
| S0 | Anh duyệt mục 0; sửa chữ SPEC D18 (cell 100 m / tile 200 m) | không đổi | — |
| S1 | **Xuất theo tile từ `data/work/cells/*.npz` sẵn có** (không sinh lại): city/near/props/trees theo tile, `features/water.glb` (Water, Embankment, Ground_Base tạm), chép landmarks; `region.json` + manifest v2 (giữ khóa v1) | web vẫn đọc v1 | tổng tam giác theo cell = v1; `wl_check` trên 1 tile (seed trên lưới sau Draco); `install.py all --check` |
| S2 | Web `?stream=1` đọc v2 (3.1–3.5, 3.7), mặc định vẫn v1 | v1 mặc định | selftest Thấp+Cao cả 2 chế độ; fps 8 góc ở `stream=1` ≥ v1 − 5 % |
| S3 | Biên theo mặt nạ tile, chọn vùng + spawn, ngân sách/LRU, nhóm selftest tải ô; bật `stream=1` mặc định khi có region.json (v1 dự phòng) | v2 mặc định | selftest mới (dưới) |
| S4 | Pipeline sinh theo tile (2.1–2.5) cho vùng hiện tại từ `base_20261217` → **mốc v2.0** (mọi tile có `gen`, ledger) | v2, dữ liệu mới | so với tile S1: chỉ khác nền/mép/cây; ảnh 8 góc; `seam_check`, `ledger_check` |
| S5 | Thử mở rộng: thêm 1 vòng tile (vd 4–6 tile phía đông/bắc) bằng OSM mới | vùng lớn hơn | sha256 mọi tile cũ không đổi; `tile_repro_check` 2 tile; biên mới; mép khít |
| S6 | Dọn: xóa `city.glb`, `near_detail.glb`, `trees.json`, `roofprops.json`, `landmarks.glb` ở gốc assets và nhánh v1 trong web; bỏ khóa v1 trong manifest; cập nhật installer, docs, SPEC "Hợp đồng" | chỉ v2 | `fresh_clone_test --selftest` |
| S7 | L2 khối xa (pipeline `far` + web lớp `far`) — trước D21 | v2 + tầm xa | fps 8 góc; ảnh overview |

Mỗi bước kết thúc: `write_manifest` + `make_data_manifest` + `install.py all --check --tools-dir …` (quy tắc HANDOFF), selftest, cập nhật HANDOFF + `_docs`, 1 lượt review Opus.

Selftest thêm (`?selftest=1&stream=1`): `stream-spawn-ready` (tile quanh spawn đủ city + va chạm + near); `stream-teleport` (dịch 600 m, sau ≤ 5 s có đất dưới chân; tile cũ đã gỡ); `stream-no-leak` (3 vòng đi–về, `renderer.info.memory.geometries` về mức gốc ±5 %); `stream-no-new-programs`; `near-lookup` (cell near hiện = 255, sau gỡ = 0); `bound-mask` (đẩy vào ở góc lõm của mặt nạ tile); `budget` (byte ước lượng ≤ ngân sách Thấp); `region-picker` (danh sách đúng manifest). Các bài cũ dò `Bldg_` phải chờ tile tại điểm dò đã gắn (`stream.whenReady(x, z)`).
Kiểm pipeline: `tile_repro_check.py`, `seam_check.py` (mỗi 1 m dọc mép tile: hai bên có mặt đất `Ground_*`, không hở/không chồng), `ledger_check.py` (không OSM id nào có 2 chủ; mọi nhà trong vùng có chủ), `manifest_check` trong `install.py` (bytes + sha256 khớp file).

## 5. Bộ cài, LFS
- `.gitattributes`: `web/assets/**/*.glb` đã bắt `regions/**`; thêm `data/raw/**/*.gz` (ảnh chụp OSM theo tile, ~3× diện tích do viền). JSON tile (props/trees, ~15 KB) để git thường.
- LFS khử trùng theo nội dung: tile cũ giữ nguyên byte → mở rộng chỉ đẩy tile mới; S1/S4/S6 làm kho tăng một lần (~50 MB mỗi lần dựng lại toàn vùng). Lưu ý hạn băng thông LFS miễn phí của GitHub khi đổi toàn bộ tile nhiều lần.
- `install.py play --check`: đọc manifest v2 → mọi `region.json` → kiểm tồn tại + bytes từng file tile (thêm `--deep` để so sha256); vẫn nhận manifest v1 tới S6. `make_data_manifest.py` không đổi (đã quét `data/raw`, gồm `osm/<id>/tiles/*.gz`). `fresh_clone_test.py`: kiểm mọi file trong region.json qua HTTP (hoặc mẫu 20 tile + tile spawn), chạy selftest với `stream=1`. INSTALL.md/BUILD.md: lệnh dựng theo vùng/tile.
- Android/PWA (D21): service worker cache theo `sha256` trong region.json (URL `…/city.glb?h=<sha8>`), chỉ tải tile gần.

## 6. Chia việc (agent ~45 lượt), song song, sở hữu file

| Gói | Nội dung | Sở hữu file | Sau | Song song với | Model |
|---|---|---|---|---|---|
| P1 | S1: xuất theo tile từ npz, `region.json`/manifest v2 (giữ v1), `tile.json` | `pipeline/tiles.py` (mới), `build_city.py` (bước `export_tiles`/`near_tiles`), `write_manifest.py` | S0 | W1a | sonnet high |
| W1a | `stream.js`, `materials.js`, `assets.js`, `world.js` add/removeTile, nhánh `?stream=1` trong `main.js`, `CFG.stream` | các file đó | S0 (dùng hợp đồng 1.3; dữ liệu thật khi P1 xong) | P1 | sonnet high |
| W1b | near/props/trees/grass/water/groundmat theo tile, `uNearG` theo vùng | `neardetail.js`, `props.js`, `trees.js`, `grass.js`, `water.js`, `groundmat.js`, `buildingmat.js` (chỉ uniform) | W1a | P2 | sonnet high |
| W2 | S3: biên mặt nạ, chọn vùng/spawn, ngân sách/LRU, làm nóng, selftest tải ô | `player.js`, `stage.js`, `ui.js`, `index.html`, `style.css`, `selftest.js`, `main.js` | W1b + agent D19 nhả player/ui/config | P3 | sonnet high |
| P2 | `geo.Region`, `pipeline/regions/ha-noi.json`, `fetch_osm --region --tiles`, ledger, chuyển `data/raw/osm` → `osm/ha-noi/base_20261217` | `geo.py`, `fetch_osm.py`, `pipeline/region.py` (mới), `pipeline/regions/` | P1 | W1b | sonnet high |
| P3a | Vòng lặp tile + prep có viền, cắt đường/cỏ theo rect, `Ground_Base` theo tile, features/water | `build_city.py`, `groundgen.py`, `zone.py`, `osmdata.py` | P2 | W2 | sonnet high |
| P3b | `make_lots`/`LotGrid`/`hmap` tile + viền, cây không phụ thuộc thứ tự, dây lọc chủ, kẹp cell lô, `styles/hanoi.py` | `bldg.py`, `ao.py`, `trees.py`, `wires.py`, `rooftop.py`, `neardetail.py` (chỉ kẹp cell), `pipeline/styles/` | P3a + agent biển/cây nhả `kit/neardetail/trees` | W2 | sonnet high |
| P4 | S4+S5: dựng lại vùng, kiểm repro/seam/ledger, mở rộng thử, ảnh | `pipeline/{tile_repro_check,seam_check,ledger_check}.py`, dữ liệu | P3b, W2 | I1 | sonnet high |
| I1 | Bộ cài + fresh_clone + LFS + INSTALL/BUILD; S6 dọn v1 | `setup/*`, `.gitattributes`, `INSTALL.md`, `docs/BUILD.md` | P1 (phần v2), S6 sau P4 | P4 | sonnet medium |
| P5/W3 | S7: L2 khối xa (pipeline + web) | `pipeline/far.py`; `stream.js` lớp far | S6 | — | sonnet high |
| R1, R2 | Review diff: R1 sau W2 (web), R2 sau P4 (pipeline) | — | — | — | opus high |

Đợt: (1) P1 ∥ W1a → (2) W1b ∥ P2 → (3) W2 ∥ P3a → P3b → (4) P4 ∥ I1 → R2 → S6 → (5) P5/W3. Ước lượng ≈ 11 gói × ~45 lượt + 2 review; mỗi gói tự chạy selftest/kiểm của mình, chỉ 1 agent chụp/đo fps một lúc (máy dùng chung iGPU), Blender ≤ 3 luồng.

## 7. Rủi ro

| Rủi ro | Mức | Giảm |
|---|---|---|
| Tile cũ không còn giống từng byte (exporter Blender, thứ tự set/dict, `PYTHONHASHSEED`, mã sinh đổi, OSM đổi phiên bản) | cao | ảnh chụp OSM theo tile + ledger + `gen`; không bao giờ tự dựng lại tile cũ; `tile_repro_check` trong mỗi đợt; nếu không đạt từng byte thì vẫn giữ file cũ (không ghi đè) — bất biến là do quy trình, không do may |
| Giật khi tải ô trên iGPU/Android (giải mã, `mergeGeometries`, BVH, upload GPU, biên dịch shader) | cao | 1 tile/khung ≤ 4 ms, BVH chia nhỏ, kho vật liệu (không biên dịch mới), mesh gộp sẵn từ pipeline (3.3), đo `perfRead().spikes` khi bay xuyên 5 tile |
| Mép sai: tường chung/AO/lề/chỗ trống tường hông cần nhà bên kia mép; tile ở rìa bbox cũ dựng khi chưa có hàng xóm; nền hở ở mép | trung bình | viền OSM 100 m + ngữ cảnh 64 m cho mọi tile (kể cả tile rìa ở S4, nên tile cũ ở rìa cũng đã "thấy" nhà ngoài vùng); cắt đường/cỏ/nền đúng rect; `seam_check` |
| Rò bộ nhớ khi gỡ (BVH, geometry, instance, texture lưới) | trung bình | danh sách dispose 3.2, selftest `stream-no-leak` |
| Selftest/probe cũ giả định cả thành phố đã nạp | thấp | `stream.whenReady(x, z)` trước mỗi bài dò |
| Xung đột file với agent đang chạy (D19 web; biển/cây pipeline; atlas) | trung bình | W2 sau D19; P3b sau agent biển/cây; P1/P2/P3a không đụng file của họ |
