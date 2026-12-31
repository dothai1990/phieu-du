# build_city.py

Cập nhật: 2026-12-31

`--force <bước>` cũng vô hiệu hóa marker/đầu ra của mọi bước SAU nó (cells: xóa Bldg_/Ground_/Detail_/Wire_/Side_*.npz; trees: xóa TreeModel_*.npz), để lần chạy sau không dùng dữ liệu cũ. Thứ tự bước: tex → **ptex** → prep → base → cells → **wires** → trees → export (+ preview).

**Mục đích**: Điều phối trong Blender: các bước, marker .done, ghi nguyên tử, BELOW_NORMAL; ghép .npz → mesh bpy + vật liệu → xuất GLB Draco. Vòng 2: `step_ptex` (texgen), `step_cells` lưu thêm `Detail_<ô>_NoCol.npz` (chi tiết không va chạm của nhà), `step_wires` (wires.build → `Wire_<ô>.npz` dây/cột/xe máy, `Side_<ô>.npz` vỉa hè), `step_export` gộp `Detail_` + `Wire_` thành mesh `Detail_<ix>_<iz>_NoCol` và `Ground_` + `Side_` thành `Ground_<ix>_<iz>`; vật liệu mới `wallwin_a/b`, `wallbay`, `roofcl` (diff+normal), `roof_tin` (rooftin2), `atlas` (PNG alpha) và vá `M_atlas` → alphaMode MASK + doubleSided bằng glb_patch.

## Bản đồ
`step_*`, `tess` (mathutils), `make_mat/build_materials`, `soup_to_object(name, paths)` (nhiều .npz → 1 mesh), `export_glb`, `main`

## Liên quan
geo, osmdata, zone, citygen, kit (qua citygen), wires, texgen, groundgen, trees, glb_patch, write_manifest, preview

## Được dùng bởi
lệnh `blender -b -t 5 --python pipeline/build_city.py`

**2026-12-18 (D23)**: `step_cells` gọi `bldg.road_grid/make_lots/LotGrid/gen_lot` cho nhà vùng xa (chia lô, kiểu nhà); `soup_to_object` tạo attribute `_ba` (3 float) + `_bl` (1 float) từ `ex`; `export_glb` bật `export_attributes` (tên GLB `_BA`/`_BL`) và Draco generic 14 bit. Chỉ đổi shader: không cần dựng lại; đổi bldg.py: `-- cells wires trees export --force cells` (~20-30 phút khi máy tải, Blender -t 3). Bản trước D23: `data/work/city_before_bldg.glb`.

**2026-12-18 (realism 1–4)**: `step_cells` ghi thêm `data/work/hmap.npz` (raster độ cao cho AO), `Near_<ô>_NoCol.npz` (neardetail.py) và `RoofProps_<ô>.json` (rooftop.py) TRƯỚC `Bldg_<ô>.npz` (file này đánh dấu ô xong). `soup_to_object(..., ao_hm)` thêm thuộc tính `_ao` cho mesh `Bldg_*`/`Ground_*` (xuất `_AO`). Bước mới `near` (→ `near_detail.glb`) và `props` (→ `props.glb` + `roofprops.json`) sau `export`; `--force cells` xóa luôn Near_/RoofProps_ và mốc near/props. Vật liệu mới `iron`, `cloth` (2 mặt). Lệnh: `-- cells wires trees export near props --force cells` (~15 phút ở -t 3).

**2026-12-18 (D24 bước C)**: vật liệu mới `M_facadeAtlas` (`citygen.MATS` thêm `facadeAtlas` ở CUỐI để chỉ số cũ không đổi); `pin_range` sau mỗi ô Bldg; `soup_to_object` gọi `AO.refine_ground` cho `Ground_*` (trừ `Ground_Base`). Dựng lại phần cần: xóa `data/work/cells/{Bldg_,Near_,RoofProps_}*` + `cells.done export.done near.done` rồi `-- cells export near`.

**2026-12-19 (giảm near_detail 39,7 → ~26 MB)**: `export_glb(..., **extra)` nhận thêm tùy chọn exporter; `step_near` xuất KHÔNG có NORMAL (`export_normals=False`; mọi mặt near-detail đều phẳng, GLTFLoader tự nhân đôi vật liệu với `flatShading` và tô phẳng theo hình học; đặt `NEAR_NORMALS=1` để ghi lại). Lượng tử Draco `color` không có tác dụng (COLOR_0 là u8) — giảm entropy màu bằng cách làm tròn trong winunit.

**2026-12-19**: không đổi code; bước `near`/`NEAR_ONLY` nay ra 234 mesh `Near_*_NoCol` (có cửa tường hông, nhà hiện đại); xem README mục 18–20. Cập nhật: 2026-12-19


## Ghi chú 2026-12-19
- `step_nearcells`: ô không còn tam giác near nào thì xóa `Near_<ô>_NoCol.npz` cũ để export không mang dữ liệu cũ.

**2026-12-21 (D28)**: `step_cells`/`step_nearcells` gọi `signage.set_roads(P["roads"])` trước khi sinh near detail (bề rộng vỉa hè cho chậu cây). Dựng lại chỉ near: `NEAR_ONLY=1 NEAR_EXPORT=1 blender -b -t 2 --python pipeline/build_city.py`. Cập nhật: 2026-12-21

**2026-12-21**: dựng lại near (NEAR_ONLY=1 NEAR_EXPORT=1, -t 3) cho atlas 99 ô + biển tương phản: near_detail.glb 30,09 MB / 3,14M tam giác (ngân sách tạm 32 MB, D18 sẽ chia theo tile). Cập nhật: 2026-12-21

**2026-12-21 (D18 S1 / P1)**: bước mới `tiles` (cuối `STEPS`; cũng chạy sau `NEAR_ONLY=1 NEAR_EXPORT=1`): `step_tiles` cắt `data/work/cells` thành `web/assets/regions/ha-noi/` (tile 200 m: `city.glb`, `near.glb`, `props.json`, `trees.json`, `tile.json`; `features/water.glb` = Ground_Base+Water+Embankment; bản sao `features/landmarks.glb`) + `web/assets/materials.glb` + `region.json` + manifest v2. Dùng đúng `soup_to_object`/`export_glb`/lượng tử hóa v1 (city: mặc định; near: quant 14/8/12/8, không NORMAL). KHÁC v1: cờ `NO_TEX` (trong `build_materials` chỉ khi xuất tile) → file tile không nhúng ảnh; texture nằm 1 lần ở `materials.glb` (node `Mat_<tên>`). `step_export` lấy danh sách node từ `tiles.export_names/city_paths` (cùng tập node như trước). Làm tiếp: marker `data/work/ha-noi/tiles/<t>/{city,near}.done` = dấu vân tay đầu vào; `-- tiles --force tiles` hoặc `--force` bước trước = dựng lại hết. Chạy lại không đổi = 0 export (8 s); xuất lại 1 tile cho ra byte y hệt. Dựng đầy đủ 143 glb + features + materials: 221 s (`-t 3`). Xem README "Hợp đồng D18 tile". Cập nhật: 2026-12-21

**2026-12-21 (D18 P3a)**: chế độ theo tile: `-- --region <id> --tiles missing|all|tx_tz,… [--stage DIR] [--force]` (cần `PYTHONHASHSEED=0`) → `tile_main` (vòng tile trong 1 tiến trình, marker từng bước qua `tilebuild`, `tile.done` cuối), `tile_features` (features/water.glb + chép landmarks/materials vào staging), `tile_export` (city/near/props/trees/tile.json của 1 tile từ `data/work/<id>/tiles/<t>/cells/`), `_gen_id` + `GEN_FILES`. `_export_nodes(..., cells=)` nhận thư mục ô riêng; `soup_to_object` coi mọi tên bắt đầu `Ground_Base` là nền (không refine, `_AO`=1). Chế độ v1 (các bước tex…tiles) KHÔNG đổi, không ghi web/assets khi chạy theo tile. Xem pipeline/README.md "D18 P3a".

## D18 P3b (2026-12-21)
`tile_main`: `--work DIR` (thư mục làm việc riêng, thử độc lập thứ tự; mặc định data/work); bước `trees` gọi `TB.step_trees(rc, t, wd)` và ghi `gen` vào `trees.done`; `GEN_FILES` thêm `trees.py`, `styles/__init__.py`, `styles/hanoi.py`. v1 `step_prep` gọi `Z.configure(region.load("ha-noi"))` (nhà biểu tượng cắt lấy từ JSON).


## BH5 (2026-12-22)
`Soup.save(..., warp=True)` cho Bldg/Near/Detail (`bh5.warp`), đồ mái qua `bh5.warp_props`.

**2026-12-23**: `GEN_FILES` thêm `poi_facade.py`; `_gen_id` băm thêm nội dung `heightsSidecar` (data/raw/heights/<id>.json) và `data/raw/poi/<id>.json` nếu có → đổi dữ liệu chiều cao/lớp POI thì tile tự dựng lại.

**2026-12-23 (D31 ánh sáng nướng sẵn)**: `soup_to_object` gọi `gi.bake` → thêm thuộc tính `_gi` (cột áp chót, `_ao` vẫn cột cuối) cho `Bldg_*`/`Ground_*` (Ground_Base: `_ao`=1, `_gi`=0) và MỚI cho `Near_*`/`Detail_*` (`_ao` + `_gi`, kiểu mặt tiền). `_export_nodes` truyền hmap cả cho near; near lượng tử generic 10 bit. `GEN_FILES` + `gi.py`; `_gen_id` và dấu vân tay city/near của step_tiles băm nắng (`gi.baked_sun()`); near thêm `hm_fp`. Công tắc `BAKE_GI=0` = hợp đồng cũ (chỉ `_AO` trên Bldg_/Ground_) để so trước/sau.

## props.glb mô hình thật (2026-12-23)
`step_props`: xuất `Prop_<t>` (rooftop.LIB, hàn đỉnh 0,5 mm + làm mượt dưới 40°) và `PropLod_<t>` (mô hình cũ, phẳng). `PROPS_OUT=<file>` = chỉ xuất glb ra chỗ thử rồi dừng (không ghi roofprops.json/manifest) — dùng bởi `preview_props.py --glb`.

## Nhìn gần không giả (D31, 2026-12-23) — móc clutter
- `import clutter as CL`; `_export_nodes(near=True)` lấy đường dẫn bằng `CL.near_paths` (Near_ + Clut_ + ClutW_ cùng ô); `tile_export` lấy danh sách node near + `cells.near` bằng `CL.near_nodes` (ô chỉ có clutter vẫn có node `Near_`). `GEN_FILES` thêm `clutter.py`. v1 (`step_near`, `step_tiles`) không đổi (thư mục v1 không có file Clut).


## D31/D29 hook (2026-12-24)
Hook D29 số 1+2: `tile_main` gọi `TL.build_region(rid, attribution=rc.attribution, rc=rc)`. `tile_features`: vùng không có hồ (`O.load_lake()` None) không làm `water.glb` (xóa bản cũ) nên `region.json` không có `water`; `landmarks.glb` chỉ chép khi `rc.landmarks.nodes` có (không thì xóa bản cũ).

## Đường v1 có clutter (2026-12-24)
- `step_cells` (v1) gọi `CL.lot_clutter` như `tilebuild.step_cells` → `data/work/cells/Near_<ô>_Clut.npz` (ghi trước `Bldg_`, vì `Bldg_` là dấu ô xong).
- `step_wires` (v1) gọi `W.build(..., near_out=nw)` → `Near_<ô>_ClutW.npz` (rối dây, cột/dây phố thường, dây viễn thông thêm); xóa ClutW cũ trước khi ghi.
- `step_tiles`: danh sách near theo tile lấy từ `CL.near_nodes(CELLS)` (ô chỉ có clutter cũng có node), dấu vân tay near gồm cả file Clut/ClutW (`CL.near_paths`).
- `step_near` (near_detail.glb v1) vẫn chỉ đọc `Near_*_NoCol.npz`: v1 KHÔNG có clutter, cố ý (ngân sách ≤ 32 MB).
- Lần dựng 2026-12-24 dùng v1 cho city.glb/near_detail.glb/props, còn tile thì dựng theo tile (makeregion); xem pipeline/README.md mục "Dựng lại cả vùng 2026-12-24".

**2026-12-24 (xe máy + kính + cây ship): **`tile_export` gọi `bikes_place.write_tile(rc, t, wd, td)` ngay sau props/trees.json (ghi `bikes.json` của ô, `BIKES=0` tắt; log "bikes <ô> <số xe>"), trước `tile.json` nên `tile_row` thấy file. `GEN_FILES` thêm `bikes.py`, `bikes_place.py`, `modernfacade.py`, `massing2.py` (trước đó massing2 chưa có trong khoá bộ nhớ ô). Lưu ý: xe lấy cây/cột của 8 ô quanh từ thư mục work; ô láng giềng chưa dựng thì bỏ qua (gần mép ô có thể lệch nhẹ tuỳ thứ tự dựng).

## 2026-12-28 [shopfront]
`C.gen_building(S, l["b"], D, l)` (lô `whole` mang `dcol` + spec); `GEN_FILES` thêm `shopgoods.py`.

- 2026-12-28: GEN_FILES thêm `frenchdepth.py`.

- 2026-12-29 (main): GEN_FILES += treelow.py, tree_lowfoliage.json (crown fit of trees.py reads them; a change there alone must make tiles stale).
- 2026-12-30: `GEN_FILES` thêm `lamps.py`.

## Mái thật (2026-12-31)
`GEN_FILES` có `roofobs.py`; `_gen_id` băm thêm sidecar khi `ROOFCOL` bật.

## ROOFCOL: chặn ship + dựng lại (2026-12-31, hàm trong roofobs.py)
- `tile_main`: `guard(rid, stage)` trước khi tạo thư mục; `roofs_changed(t)` (dấu `roofcol.json` của work dir hoặc stage ≠ cờ hiện tại) → `unmark` mọi bước của ô và dựng lại, kể cả khi có `tile.done`; tắt cờ + ô chưa đánh dấu = bỏ qua như cũ (đã thử ô 0_-1: tắt→skip→bật (dựng)→skip→tắt (dựng)→skip).
- v1: `roof_guard()` đầu `step_trees/export/near/props/tiles` (props bỏ qua khi có `PROPS_OUT`); `step_cells`/`step_nearcells` đánh dấu `data/work/cells`; `main` thấy cells lệch cờ → force từ `cells`.
- `gen` trong tile.json không được so sánh (đổi mã pipeline vẫn không tự dựng lại ở đường này).

## 1231
`_gen_id` băm thêm `data/raw/landmarks/<vùng>/road_clear.json` -> đổi đường né công trình thì tile dựng lại.

## 2026-12-31 t1231_bake (ánh sáng nướng v2, mặc định TẮT)
`soup_to_object`: khi `gi.FINE` (`BAKE_GI2=1 BAKE_FINE=1`) chia mịn Bldg_ bằng `bakefine.refine` trước khi khử trùng đỉnh. Vân tay city/near dùng `GI.tag()` (tắt cờ = chuỗi cũ), `_gen_id` thêm `GI.tag()` khi `BAKE_GI2=1`; GEN_FILES thêm `bakefine.py`. Chi tiết: data/work/t1231_bake/README.md.

- 2026-12-31: `neardepth.py` thêm vào `GEN_FILES`; env `NDEPTH=1` được băm vào `_gen_id` (bật / tắt = tile `gen` khác). <!-- depth-1231 -->
