# tilebuild.py

Cập nhật: 2026-12-23

**Mục đích**: D18 / P3a. Từng bước dựng MỘT tile 200 m (Python thuần, không bpy; tessellate/xuất GLB do `build_city.py` đưa vào): prep (OSM tile + viền 64 m, nhà chủ/ngữ cảnh, sổ chủ), ground (đường/lề/cỏ cắt đúng rect + `Ground_Base_<t>`), cells (lô của nhà chủ → Bldg_/Detail_/Near_/RoofProps_, hmap AO), wires (theo vị trí, cửa sổ rộng 40 m rồi lọc ô), trees (tạm: cắt trees.json v1; P3b).

**Vào/ra**: vào `region.RegionConfig` + OSM (`osmdata.use_source/use_view`); ra `data/work/<id>/tiles/<t>/{prep.pkl, hmap.npz, trees.json, cells/*.npz|RoofProps_*.json}` + sổ `pipeline/regions/<id>/ledger/<tx>_<tz>.json`. Marker `<bước>.done` do `mark/is_done/unmark` (ghi nguyên tử); vòng lặp + export nằm ở `build_city.tile_main`.

**Logic / vì sao**: nhà chủ = tâm trong rect và chưa có chủ khác trong sổ (tile dựng lại giữ tập cũ) → mọi id đúng 1 chủ. Lô sinh trên nhà chủ + ngữ cảnh (kề tường/AO/mặt phố cần hàng xóm) nhưng chỉ ghi lô chủ; ô lô kẹp vào 4 ô của tile. Dây/cột/xe: `wires.build` trên cửa sổ rộng rồi lọc ô theo vị trí (cột tính trên cả polyline, seed id đường → trùng giữa tile). Mỗi bước xóa đầu ra cũ của nó trước khi chạy (`clean`).

**Lưu ý**: `CTX`=64, `WIRE_PAD`=40. P3b thay `step_trees` (đặt cây theo tile) và kiểm lại bit-exact seed sau Draco. Ghi JSON newline LF.

## Bản đồ
`cells_dir/is_done/mark/unmark/clean`, `rect_b/tile_cells/clamp_cell`, `ledger_dir/ledger_path/read_owners`, `osm_id_of/set_osm`, `step_prep/step_ground/step_cells/step_wires/step_trees`, `clip_soups`, `load_prep`

## Liên quan
build_city.py (`tile_main`), osmdata.py, zone.py, groundgen.py, bldg.py, ao.py, neardetail.py, rooftop.py, signage.py, wires.py, tiles.py, region.py, seam_check.py

## Được dùng bởi
build_city.py, seam_check.py, preview_p3a.py (qua tiles.work_dir)

## D18 P3b (2026-12-21)
- `step_trees(rc, t, wd)` (đổi chữ ký): `set_osm` + `trees.place_trees` trên rect + 48 m với `prep.pkl`, `occupied_trees()` = cây 8 tile kề có `trees.done` cùng `trees_gen()` (sha8 của trees.py/osmdata.py/groundgen.py/styles/hanoi.py); ghi `trees.json` + `trees_debug.json` (src, rule); trả `gen` cho marker `trees.done`.
- `step_wires`: `W.build(..., own=TL.rect_of(t), spans_out=)`, cửa sổ `WIRE_PAD = 42` (nhịp ≤ 48 m, cột cuối cần nhà trong 22 m: 42 + 22 = CTX); cột + dây thả theo cột, nhịp theo cột ĐẦU; ghi `wires_debug.json` (road id, chỉ số mẫu, đầu, cuối). Xe/vỉa hè vẫn cắt theo ô sau.
- `step_cells` ghi thêm `lots_debug.json` (id nhà đã ghi lô + số lô mỗi ô) cho seam_check. `use_style(rc)` gắn style vào bldg + trees ở prep/cells/trees. Nước tải rộng `LAKE_VIEW = 450` m (luật công viên 400 m cần vòng hồ). Cell của lô vẫn kẹp 4 ô tile (`clamp_cell`); neardetail.py không đổi (không tự tính ô).


## BH5 (2026-12-22)
Cùng `warp=True` / `warp_props` như build_city (dựng tile = dựng khối).

**Cập nhật: 2026-12-23 (sửa theo Opus review)**: `step_prep` gọi `BG.use_poi(rc.id)` sau `Z.configure(rc)` → vùng khác ha-noi đọc đúng bảng POI của nó.

## Nhìn gần không giả (D31, 2026-12-23) — móc clutter
- `step_cells`: thêm soup `KS`, gọi `CL.lot_clutter(KS, l, grid)` ngay sau `ND.lot_detail` → `Near_<ô>_Clut.npz` (warp=True); `clean` xóa cả `Clut_`.
- `step_wires`: `W.build(..., near_out=nw)` → `Near_<ô>_ClutW.npz` (chỉ 4 ô của tile); `clean` xóa cả `ClutW_`.
- Các dòng đổi đánh dấu `D31 clutter`. Xem `_docs/clutter.py.md`.


## D31/D29 hook (2026-12-24)
Hook D29 số 6: `read_owners(rid)` tra chủ nhà qua sổ của mọi vùng cùng frame (`frame_regions`: cùng origin trong `pipeline/regions/*.json`), sổ của vùng này đứng trước. Nhà trên ranh hai vùng chỉ có một ô chủ.

## Vỉa hè cắt đúng rect (2026-12-25)
- Lỗi: `wires.sidewalk` sinh dải vỉa hè (Side_, gộp vào node Ground_ khi xuất) dài nguyên mặt nhà, giữ theo ô của TRUNG ĐIỂM mặt nhà → mặt nhà vắt qua ranh tile làm Ground_ lòi ra ngoài rect (tile -2_-1: Ground_-3_-2 tới x -183.3, 16.7 m; check_tiles --stage báo lỗi > 12 m). 6/72 tile có Side_ lòi ra (> 0.5 m).
- Sửa: `clip_soups(d, rect, t)` cắt từng tam giác bằng 4 nửa không gian x/y (mặt đứng cũng cắt được; nội suy uv/màu/ex; bỏ mảnh suy biến), xếp lại theo tâm tam giác (`clamp_cell`). `step_wires` gọi nó cho `sd` trước vòng lưu → mỗi tile giữ đúng phần vỉa hè trong rect của mình, kể cả phần của mặt nhà có trung điểm ở tile bên (seed theo từng mặt nhà nên hai tile sinh cùng dải → không hở, không chồng). wires.py không đổi.

## Nhà "whole" truyền lot vào gen_building (2026-12-29)
- Lỗi: `step_cells` của tile gọi `C.gen_building(S, l["b"], D)` không có `lot`, còn v1 (`build_city.step_cells`) từ bản sửa 2026-12-28 gọi `(S, b, D, l)` để lấy màu dữ liệu + `facadestyle.shop_spec`. Kết quả: node `Detail_*` của tile khác v1 (check_tiles: Detail 67776 vs 68520), cả hai chiều theo ô.
- Sửa: tile cũng truyền `l`. Cần dựng lại tile (tilebuild.py nằm trong `gen_files` nên makeregion tự thấy tile cũ); chưa chạy lại.

- 2026-12-29 (main): trees_gen() also hashes treelow.py + tree_lowfoliage.json (neighbour trees trusted only with the same recipe).
- 2026-12-30: `step_wires` gọi `use_style`, ghi `lamps_debug.json`; `use_style` thêm `W.use_style`; `trees_gen` thêm `wires.py`, `lamps.py` (cây né cột đèn).

- 2026-12-30 (main): step_wires passes clip = v1 BOUNDS (geo.BBOX) for region ha-noi; trees_gen also hashes zone.py (lamp_points reads Z.STREETS).

## 1231
`trees_gen()` băm thêm `data/raw/landmarks/ha-noi/road_clear.json` (đường đổi thì cây hàng xóm không còn tin được).
- 2026-12-31 (review3): `trees_gen()` bỏ qua file không có (xoá `road_clear.json` để lùi lại không còn làm build crash); có file thì mã băm như cũ.
