# bldg.py

Cập nhật: 2026-12-31

**Mục đích**: nhà vùng xa (không phải 175 nhà mặt hồ): chọn kiểu nhà theo vùng/thẻ OSM, chia lô theo mặt tiền, chọn tầng/màu/mái từng lô, sinh hình (tường, mái, gờ, phòng sân thượng, bồn nước). Mô tả kiểu nhà + số liệu: `docs/research/buildings.md`.

## Bản đồ
- `mix_at(x,y)`, `typology(b, ...)`: kiểu 0 nhà ống, 1 nhà cũ, 2 Pháp, 3 hiện đại, 4 tập thể (luật vùng làm mờ bằng `vnoise` + tên phố gần nhất + thẻ OSM + diện tích).
- `split_once`, `cut_line`, `front_dir`, `lot_cuts`, `subdivide`: chia đa giác (cả lõm) bằng đường thẳng vuông góc mặt tiền; cạnh sinh ra có cờ `cut`.
- `lot_attrs`, `roof_choice`, `make_lots`: thuộc tính từng lô (seed = id×131 + chỉ số×7919 + 17, tầng, cao tầng, màu, kiểu mái). Nhà vùng chi tiết (`b["detail"]`) giữ nguyên (`whole=True`, vẽ bằng `citygen.gen_building`).
- `LotGrid.at(p)`: lô chứa điểm p (để ẩn tường chung với nhà liền kề cao hơn/bằng).
- `gen_lot`: `lot_walls` (vật liệu `bfacade`, tường tách đoạn ≤ 7-10 m), `lot_roof` (`pitched` mái dốc thật gable/hip trên hộp bao nhỏ nhất; mái bằng + `parapet`, `rooftop_room`, `tank`), `lot_cornice` (nhà Pháp).
- Thuộc tính đỉnh qua `Soup.tri(..., ex=)`: bfacade ex = (seed, kiểu + 8×loại tường, cao tầng, dài tường), uv = (u mét, v mét cao); broof ex = (seed, kiểu mái); uv = mét trong khung mái.

## Liên quan
citygen.py (Soup, wchoice, gen_building cho nhà chi tiết), osmdata.py (area, pip, is_convex, SegGrid), build_city.py (step_cells gọi `road_grid`, `make_lots`, `LotGrid`, `gen_lot`); web/src/buildingmat.js (đọc đúng các thuộc tính trên; đổi mã kiểu/loại tường/kiểu mái = sửa cả hai phía).

## Được dùng bởi
build_city.py

## Ghi chú
`make_lots` ~1-2 phút (tìm đường gần nhất). Chạy lại cùng lệnh cho cùng kết quả.

**2026-12-18 (realism 1–4)**: màu mái đổi (tôn gỉ đỏ/xanh lá phai/kẽm xám, bê tông xám bẩn, ngói xỉn; nhà ống ít mái bằng hơn, nhiều tôn hơn); `broof` ex.z = độ cũ `_wx` 0..1 (hash theo seed; shader dùng được cho gỉ/ố); `lot_walls` ghi `lot["edges"]` (cạnh, kiểu, đoạn lộ ra + cao nhà bên) cho neardetail.py và chia tường thêm hàng đỉnh ở cao 3,5 m / 9 m (`AO_SPLITS`) để AO bake tắt dần theo cao; `rooftop_room`/`tank` ghi `lot["room"]`, `lot["occ"]` (chỗ đã chiếm trên mái) cho props + hộp thang.

**2026-12-18 (bất đều + vát cạnh)**: `fvar_of` (công tắc theo lô, chung với neardetail), `jitter_front` (mặt tiền ±0,3 m), cao tầng nhà ống 3,0–3,95 m + 13% lô thấp 2 tầng, `plan_mod`/`box_out`/`step_extras` (tầng lấn `cant`, lùi `step` có sân thượng, hộp ban công kín `encl` — lô fvar<0,45; `lot["_mod"]`; mái lô `step` dựng trên vòng lùi), `addon_room` (cơi nới trên mái), `parapet` cao thấp từng đoạn, `lot_walls` viết lại: vát 3–8 cm mọi góc ngoài (không phải cạnh cắt lô), `coping` (gờ mái lồi, mái bằng, cạnh trước), `floor_ledges` (gờ sàn 3–5 cm: nhà Pháp luôn, nhà ống/cũ/tập thể 40% khi fvar<0,7). Số tam giác nhà xa +~27%.

**2026-12-18 (D24 bước C)**: `seed` lô nằm trên lưới 1/256 (`floor(r·16384)/256`), `floorH` làm tròn 1/256, seed của tường phòng sân thượng (`+3,75`/`+5,25` mod 64) cũng trên lưới ≤ 63,996 → Draco 14 bit giữ nguyên (xem `pin_range`, gọi ở `build_city.step_cells` cho mỗi ô Bldg: 2 tam giác suy biến ghim dải seed 0..16383/256). Sàn thượng của tầng lùi (`step_extras`) chuyển từ `broof` sang `bfacade` kind 2. Đổi seed làm đổi mọi hash theo seed → toàn thành phố xáo ngẫu nhiên lại (thống kê giữ nguyên).

## D18 P3b (2026-12-21): style theo vùng
Bảng nhìn (GHT, FRENCH_STREETS, WALL_PAL, TON/TILE/FLAT_COLS, FLOORS, MOD_BIG/SMALL, trọng số typology theo vị trí `mix`) chuyển sang `pipeline/styles/hanoi.py`; `bldg.use_style(name)` gắn lại các biến module (mặc định hanoi), `mix_at` còn nhiễu vnoise rồi gọi `ST.mix`. Không đổi hình: Bldg_/Detail_/Near_ của 8 tile staged giống từng byte với bản P3a. tilebuild gọi `use_style(rc)` (khóa `style` của vùng).


## BH5 bỏ hoàn hảo (2026-12-22)
- `parapet`: nắp mỗi đoạn nghiêng ±4 cm (mặt đỉnh không phẳng).
- Tháp modern (`floors>=5`): `tower_bands` (gờ mép sàn nhô 7–14 cm, cao 0,4–0,6 m, tông riêng; 4 tam giác/đoạn, tầng cách tầng khi >14 tầng), `tower_setback` + `crown` (nhà >=10 tầng, lồi, 60 %: 2–3 tầng trên lùi 1,5–3 m; ring lùi lưu `lot["_sbring"/"_sbobb"]` cho `rooftop.place`), phòng máy + bồn nước to theo tầng/diện tích (`rooftop_room(k)`, `tank(k)`), lan can mái luôn có khi >=8 tầng.
- `apartment_balconies`: sàn ban công + lan can đặc (6 tam giác) cho nhà tập thể và nhà modern 5–14 tầng (fvar>0,5).
- `lot_roof` ghi `lot["_rcol"]`, `lot["_slope"]` cho `roofedge.py`. Màu tường giảm bão hòa + tông phong phú hơn cho tháp: `styles/hanoi.py`. Méo vỏ: `bh5.warp` (không ở đây).

## POI lớp mặt tiền (2026-12-23)
`use_poi(region)`, `POI_REGION`, `FH_MAX` (floorH < 8), `ex_fh(lot)` = floorH + 8·poi (lô kiểu 0/4) dùng trong `lot_walls` ex. `make_lots` đặt `b["_poi"]` (mục bảng poi_facade) và `lot["poi"]` (mã 0..6 qua `PF.code_at`). Hợp đồng: README "Hợp đồng lớp mặt tiền theo POI". Liên quan thêm: poi_facade.py. Cập nhật: 2026-12-23

## D31 phá khối hộp (2026-12-23)
`import massing as M`; `BG_SELF` (cuối file) = module này, truyền cho massing. `make_lots` gọi `M.lot_height` (lệch tầng/cao theo lô, rng riêng). `pitched(..., gab=1, down=False)`: `gab` 0 bỏ tam giác hồi đứng, 2 chỉ vẽ chúng; `down` mặt quay xuống (mặt dưới mái chìa). `tank(..., stand=0.5)`: chân cao > 0,9 m thêm thanh giằng + mâm. `lot_roof`: mái ngói/tôn (trừ modern) → `M.roof_pitched` (chìa mái); nhà ống mái tôn 50 % → `M.raised_ton`; nhà ống mái bằng → `tube_flat_roof` (lan can 80 %, tum 78 % qua `M.tum`, bồn trên nắp tum / chân cao). `MASS=0` = đường cũ y nguyên (số rút rng mái cũ không đổi). Chi tiết: `_docs/massing.py.md`, README "Phá khối hộp (D31, 2026-12-23)". Cập nhật: 2026-12-23

## D31 phá khối hộp vòng 2 (2026-12-23)
- `lot_walls`: đầu hàm `M2.plan_balconies` (quyết định `_cbal` trước khi vẽ tường; tường mặt tiền thêm `M2.cb_bit` = 32 vào `_BA.y`), sau bevel `M2.pick_recess` (`_rec`); mảnh tường có `v0 = 0` ở cạnh lùi: `M2.recess_wall` vẽ 0..hr, tường thường từ hr; cuối cạnh `M2.recess_extras`; cuối hàm `M2.city_balconies` + `M2.modern_depth`.
- `box_out` gọi `M2.cant_trim`; `plan_mod` độ sâu tầng lấn `M2.CANT_DEP`; `gen_lot` tầng lấn từ 2 tầng, trọng số `M2.FEAT_W`; `crown` gọi `M2.modern_depth`. `MASS2=0` = như trước. Chi tiết: _docs/massing2.py.md.


**2026-12-24 (xe máy + kính + cây ship): **`gen_lot` nhánh lùi tầng (`tower_setback`) đặt `lot["_sbH"] = Htop` để `modernfacade.roof_screen` đặt mái chắn trên tầng đỉnh, không đặt trên mái đế.

**2026-12-25 [facades]**: `make_lots` — `whole = bool(b["detail"]) and FS.keep_detail(b)`: nhà vùng chi tiết có dữ liệu kiểu Pháp/hiện đại/đền không còn vẽ bằng bộ nhà ống v1 (`citygen.gen_building`), mà thành lô thường (kiểu, màu, bộ Pháp mã 6, gờ/trụ nổi, cửa 3D near). Rng từng nhà riêng (id×7+3) nên các nhà khác không đổi. <!-- facades-fix-1225 -->

## [shopfront] 2026-12-28
- `make_lots`: `FS.honour_levels(b)` ở đầu vòng (levels ảnh / khảo sát thay chiều cao đoán); `cmap` nay tính cả cho lô `whole` và ghi `lot["dcol"]` (sửa lỗi nhà ven hồ mất màu dữ liệu); `build_city` truyền lô vào `C.gen_building`.

- 2026-12-28 `[frenchdepth]`: `gen_lot` gọi `frenchdepth.build(S, lot, expo, BG_SELF)` trước `lot_roof` (import tại chỗ); True = mái mansard đã vẽ. Lô không Pháp: không đổi. Doc: `pipeline/_docs/frenchdepth.py.md`.
- 2026-12-30 (phố cổ nhạt, sạch, nhà ống trông rộng): nhà ống/nhà cổ trong `ST.OLD_QUARTER` dùng `ST.OQ_PAL` (cũ, tối, đa dạng hơn; cùng số lần rút rng), màu dữ liệu qua `facadestyle.oq_age`, `lot["oq"]`; `wall_rows(top=)` tô bẩn chân tường 1,5 m và dưới mái 1,2 m bằng màu đỉnh. Chia lô phố cổ `wavg` 4,6→4,0 (nhà cổ 5,2→4,6), chia khi mặt tiền > 6,4 m (cũ 7,5). Bẩn chỉ thêm MỘT hàng đỉnh (dưới mái 1,2 m); chân tường tối nhạt dần lên hàng AO đầu (3,5 m) để đỡ tam giác.

## Mái thật (2026-12-31)
`import roofobs as RO`: `make_lots` gọi `RO.apply` sau mọi lần rút rng; màu mái qua `RO.col` (env `ROOFCOL`, mặc định tắt).
