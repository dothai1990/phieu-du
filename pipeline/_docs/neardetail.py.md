# neardetail.py

Cập nhật: 2026-12-23

**Mục đích**: hình thật cho nhà xa khi camera lại gần (`web/assets/near_detail.glb`, mesh `Near_<ix>_<iz>_NoCol` mỗi ô 100 m, ô trùng ô `Bldg_`). Phản chiếu luật của shader mặt tiền `web/src/buildingmat.js`: cùng bề rộng gian (`layout`), cùng cao tầng trệt (`GH`), cùng công tắc theo lô `fvar = fract(seed·0,137)` (>0,7 ban công tấm; 0,45–0,7 chuồng cọp). Việc chọn cửa sổ nào có đèn/rèm/chớp là hash GPU nên KHÔNG bắt chước: lô có chuồng cọp thì mọi cửa sổ (tầng ở) có chuồng.

## Bản đồ
`layout`, `floors_of`, `runs_of`/`run_ok` (đoạn tường lộ ra, `lot["edges"]` do `bldg.lot_walls` ghi); `awning` (mái che hàng, nhà ống/tập thể), `slab_balcony` (ban công nhà ống), `cage` (chuồng cọp), `fr_balcony` (ban công sắt nhà Pháp), `tt_ledge` (sàn + lan can đặc khu tập thể), `room_details`/`stair_box` (cửa + mái đua cho phòng sân thượng có sẵn; hộp thang 30% mái bằng), `lot_detail` (điều phối theo kiểu nhà). Vật liệu: `paint`, `iron`, `glass`, `cloth`.

## Liên quan
bldg.py (lot, edges, room, occ), prim.py, build_city.py (`step_cells` gọi `lot_detail`; bước `near` xuất GLB), rooftop.py (đọc `lot["occ"]` để tránh hộp thang). web/src/buildingmat.js (đổi nhịp cửa sổ/ngưỡng fvar = sửa cả hai phía).

## Được dùng bởi
build_city.py

**Bổ sung cùng ngày**: tầng lấn/lùi/ban công kín/cơi nới giờ là KẾT CẤU trong `bldg.py` (lô có `_mod` thì bỏ máy lạnh/sào/dải phào ở mặt trước và hộp thang); thêm `ac_unit`, `laundry_pole`, `blade_sign`, `corner_extras` (ống thoát nước góc, trụ góc nhà Pháp), `pier_strips` (dải phào 1,5 cm giữa cửa sổ).

**2026-12-18 (D24 bước C)**: `window_units` dựng cửa sổ lõm thật cho MỌI cửa sổ vẽ của tường mặt phố (vị trí từ `wlayout.windows`, hình từ `winunit.unit`); `mod_offset` dịch cửa theo tầng lấn/lùi/hộp ban công kín. Cửa đi, cửa hàng, tường hông không dựng (web giữ vẽ phẳng). Chuồng cọp / máy lạnh / sào phơi / ban công Pháp giờ bám đúng cửa sổ của `wlayout` (nhịp gian từng tầng) thay cho `layout()` cũ (nay chỉ còn giá trị cơ sở cho dải phào). `mute()` làm nhạt + tối màu mái che/sắt/cửa/biển; `garment` + `laundry_pole`: quần áo là cột vải võng, vạt dưới lệch, màu nhạt. Hằng `FULL_MAX_FI` (tầng ≤ giá trị này dùng cửa đủ chi tiết, trên đó rút gọn) để giữ `near_detail.glb` ≤ 25 MB. Liên quan thêm: wlayout.py, winunit.py; Được dùng bởi build_city.py. Hợp đồng: README mục "Hợp đồng cửa thật gần camera".

**2026-12-18 (cửa 3D thật, vòng 2 D24)**: `window_units` đổi: cỡ THẬT theo kiểu nhà (không theo cửa vẽ/ảnh) rồi gọi `winunit.unit` (viền vữa lõm, khung dày, nan chớp thật 3 trạng thái, song sắt thẳng/lưới/thoi, kính lùi); `FULL_MAX_Z = 7.4` thay `FULL_MAX_FI` (cửa có đỉnh dưới 7.4 m = lod 0; trên = lod 1 tấm chớp phẳng ảnh nan). Màu sơn theo lô (`PAL_FR` xanh lá trội / `PAL_TU` pha), 85% cửa theo màu lô. Lô có chuồng cọp (`caged`) không dựng song sắt riêng. Cờ `NEAR_ONLY`/`NEAR_EXPORT` trong build_city.py (xem docs/BUILD.md) chỉ dựng lại Near_*.
**2026-12-19**: không đổi code ở file này; dung lượng near_detail.glb giảm 39,7 → 26,3 MB nhờ winunit.py (uv/màu đồng nhất) + build_city.py (xuất không NORMAL). `window_units` giữ nguyên hình học.

D25 (2026-12-19): `AWN` và màu `blade_sign` chuyển sang bảng xỉn trung tính (không đỏ/xanh/vàng giống thương hiệu); biển ngang vốn trơn, không chữ. Cập nhật: 2026-12-19

**2026-12-19 (phủ cửa 3D tường hông/sau, D24 vòng 3)**: thêm `side_units` (gọi ở cuối vòng cửa của `lot_detail`; nhà hiện đại `T_MOD` vào hàm này rồi thoát), `open_out` (không có lô cao hơn mép dưới cửa − 0,3 m trong 1,2 và 3,0 m trước tường), `window_units(..., side=True, grid=...)` (cỡ nhỏ 0,8–1,0×1,1–1,4 / Pháp 0,9–1,1×1,5–1,9 cùng tâm cửa vẽ của `wlayout` kind 1; lod 2; chỉ `fi ≤ SIDE_MAX_FI = 3`; luồng rng riêng `seed·1000+555` nên cửa mặt tiền không đổi vị trí), `SKIP` (đếm lý do bỏ, để `cov_stats.py` in). `FULL_MAX_Z` 7,4 → 6,8; `FRONT_LEAN_FI = 2` (mặt tiền tầng ≥ 2 trên ngưỡng dùng lod 2). Luật cho web: `pipeline/README.md` mục 18–20. Cập nhật: 2026-12-19

**2026-12-21 (D28 đời sống phố)**: `lot_detail` gọi `signage.edge_life` cho mỗi tường mặt phố (biển chồng chất, biển dọc, bạt, chậu vỉa hè; rng riêng `seed*1000+7001+17*i`) và `signage.balcony_plants` sau `slab_balcony`/`fr_balcony`; `blade_sign` cũ không còn vẽ (hàm giữ lại). Đổi nhỏ để bù dung lượng: `awning` sọc 0,52 m; `slab_balcony` con tiện 0,42 m + tay vịn trên 2 mặt; `fr_balcony` con tiện 0,24 m, 1 thanh hông giữa; `cage` thanh dọc 0,42 m, 1 thanh ngang, hông chỉ cột trước + thanh trên; `pier_strips` chỉ mặt trước; `garment` 3 cột. Mã cửa sổ/`winunit` KHÔNG đổi. Xem signage.py.md. Cập nhật: 2026-12-21
Số cuối D28: quoin nhà Pháp (`corner_extras`) chỉ mặt trước, ống thoát nước 4 cạnh không nắp. near_detail.glb 29,89 MB / 3,125M tam giác. Cập nhật: 2026-12-21

**2026-12-21**: `window_units` có `sty` = french / modern (lô T_MOD, tường hông, luôn có tấm ảnh `window_modern`) / tube, truyền vào `winunit.unit`. Dựng lại near: 30,09 MB, 3,14M tam giác. Cập nhật: 2026-12-21


## BH5 (2026-12-22)
Cuối `lot_detail` gọi `roofedge.lot_roof_edges` (máng, mép tôn, sứt vữa, vệt rêu, sắt chờ). Cửa: winunit (lệch/nghiêng/vát).

## POI lớp mặt tiền (2026-12-23)
`lot_detail`: `pc = lot["poi"]` (chỉ nhà ống/tập thể): eatery luôn có mái bạt, office/hotel/civic không mái bạt (sau lượt rút rng gốc nên lô không POI không đổi). Phần còn lại ở `signage.class_front`. Doc cũ bị đánh dấu STALE do BH5 (roofedge) — nội dung BH5 đã có ở mục BH5. Cập nhật: 2026-12-23

## Đồ vật thật + massing 2 (2026-12-23)
- `ac_unit` → `propmodels.ac_wall` (vỏ vát cạnh, lưới quạt, 2 giá chữ L có thanh chống, cặp ống bảo ôn vào tường, ống nước xả); trên 6,8 m dùng lod 0.
- `awning`: vải võng 3 đoạn, diềm lượn, khung sắt (ray tường, thanh trước, xương, thanh chống); cùng số lần rút rng như cũ.
- `blade_sign`: tấm dày vát cạnh trên tay sắt có tiết diện + thanh chống + 2 móc treo.
- `ND_OLD_PROPS=1` = bản cũ (so A/B).
- Massing 2 (agent khác): `bal_bars` (chỉ con tiện khi lưới city đã có sàn ban công, `lot["_cbal"]`), nhánh `_cbal` trong khối nhà ống fv > 0,7, `mod_offset` lùi theo `lot["_rec"]` (tầng trệt lõm). MASS2=0 → như cũ.

## Mái hiên theo dữ liệu, ban công / cửa chớp theo loại (2026-12-28) <!-- shopfront-1228 -->
- `AWN`: bạt sọc đỏ-kem, xanh-kem, vàng-kem, xanh lá-kem, cam-kem, trơn đỏ / xanh (ít phai màu hơn trước); `METAL`: bảng màu tôn. `awning(..., kind, col, maxdep)`: kind `metal` -> `metal_awning` (một tấm dốc + gờ + 2 thanh đỡ), `col` = màu dữ liệu (sọc màu đó + kem), `maxdep` = vỉa hè - 0,3 m (không biết vỉa hè: 1,1 m), không bao giờ vươn ra lòng đường.
- `lot_detail`: `spec = FS.shop_spec(...)`; `do_awn` theo `spec["awning"]` (quán luôn bạt, POI 4-6 không); `spec["balcony"]` (None = quy tắc `fvar` cũ): concrete -> tấm bê tông + lan can, iron -> sàn sắt + song, caged -> lồng sắt từng cửa sổ, none -> không.
- `window_units`: `spec["shutter_colour"]` -> bảng winunit gần nhất (`PAL_RGB`), `spec["shutter"]` none tắt cánh chớp, louvered / panel bật cánh cho mọi cửa sổ tầng trên của nhà đó.

- 2026-12-28 `[frenchdepth]`: `window_units` ghi `wn['_unit'] = (u, v0, w, h, dep, lod)` cho cửa Pháp (không rút rng); `lot_detail` gọi `FD.near_crowns(N, lot, e)` sau `window_units` của lô Pháp (đá khoá / mái hắt / trán). Doc: `pipeline/_docs/frenchdepth.py.md`.
- 2026-12-30: mái hiên vải bạc màu hơn (`AWN` mute 0,66), dải chuyển bạc ở tường → bẩn ở mép; mái tôn ố dần về mép (chỉ màu đỉnh, không thêm tam giác).

## Chiều sâu ngang tầm phố, 2026-12-31 <!-- depth-1231 -->
- `lot_detail` gọi `neardepth.lot_depth` khi `NDEPTH=1` (mặc định tắt), sau mọi phần khác. `window_units` nay ghi `wn["_unit"]` cho mọi kiểu nhà (không rút rng; tắt cờ thì hình không đổi). Doc `_docs/neardepth.py.md`.
