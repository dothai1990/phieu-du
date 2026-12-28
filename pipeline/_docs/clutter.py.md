# clutter.py

Cập nhật: 2026-12-23

**Mục đích**: D31 "nhìn gần không giả": đồ lỉnh kỉnh trên mặt nhà thành hình học thật ở lớp near của tile: ống thoát nước mưa, cụm công tơ điện cạnh cửa, dây chạy dọc gờ tầng / máng cáp, hộp nối, giá sắt gỉ bỏ không; tường hông lộ (nhà bên thấp hơn / ngõ): ống nước vắt qua tường mái + nhánh vào từng tầng, ống tràn + vệt ố, vệt ẩm trên mái nhà bên. Công tắc `CLUTTER=0`.

## Bản đồ
- `tube`, `pline`, `sag_pts`, `cable`, `mix`: hình cơ bản (ống n mặt, vật liệu `paint`/`iron`, không UV).
- `_free(wins, u0,u1,v0,v1)`: không đè cửa sổ/cửa đi/cửa hàng (`wlayout.windows`, lấy `edge["_w"]` neardetail đã tính, không có thì tự tính). `_exposed(e, u0,u1,v)`: tường lộ (không có nhà bên áp) từ độ cao v.
- Bộ phận: `downpipe` (miệng xả 45° ở tường mái, phễu, đai gỉ mỗi tầng, chân cong, vệt bẩn), `_streak` (vệt ố vuốt nhọn), `meters` (cụm hộp công tơ có ô kính tối + dây lên gờ tầng), `cable_run` (1–2 dây võng giữa móc / máng cáp xám), `bracket` (giá L gỉ).
- `_front` (tường mặt phố, không áp cho nhà hiện đại; tầng lấn/lùi `_mod` cùng cạnh: bỏ ống và dây tầng trên), `_side` (chỉ 5 m sát góc mặt phố; tường sau 10 %).
- `lot_clutter(S, lot)`: vào chính. Dòng rng chuỗi `"clut|seed|cx|cy|cạnh"` → tất định, không phụ thuộc PYTHONHASHSEED.
- `near_nodes(cdir)`, `near_paths(cdir, nm)`: export tile gộp `Near_` + `_Clut` + `_ClutW` của cùng ô thành node `Near_<ô>_NoCol`.

## Liên quan
bldg (T_*, K_FRONT/K_SIDE, lot `edges`/`segs`/`_mod`), wlayout.windows, neardetail.GH, prim (Fr, wbox, obox).

## Được dùng bởi
- tilebuild.py `step_cells` (`lot_clutter` ngay sau `ND.lot_detail` → `Near_<ô>_Clut.npz`, warp BH5 như Near_) và `step_wires` (`W.build(near_out=)` → `Near_<ô>_ClutW.npz`, không warp như Wire_).
- wires.py (`tube/pline/cable/CABLE/METER/obox/shade` cho rối dây cột).
- build_city.py `tile_export` + `_export_nodes` (`near_nodes/near_paths`), `GEN_FILES`.

## Ghi chú
- Chỉ đường tile (`--tiles`). v1 (`near_detail.glb`, `?stream=0`) KHÔNG có (ngân sách v1 ≤ 30 MB; check_tiles so near với v1 đã lệch từ khi near tile có `_ao/_gi`).
- Máy lạnh: ống đồng + ống xả nước thuộc mô hình máy lạnh (neardetail.ac_unit → propmodels.ac_wall), file này không vẽ.
