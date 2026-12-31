# citygen.py

Cập nhật: 2026-12-31

**Mục đích**: Bộ dựng lưới 'triangle soup' (`Soup`, lưu .npz) + sinh nhà: khối + mái. Vòng 2 (D15): mọi tường nhà xa là **1 quad 2 tam giác** dán ô tường có cửa sổ (`far_wall`, vật liệu `wallwin_a/b`, ô 6,0 × 6,6 m, lệch ngẫu nhiên theo nhà); nhà vùng chi tiết gọi `kit.bay` cho từng gian (S = thân có va chạm, D = chi tiết NoCol) + `parapet` + mái `roofcl` + `kit.roof_kit`. Mái nhà xa: `roofcl` (bê tông + đồ vật, 16 m), `roof_tin` (tôn rỉ), `roof_tile` (ngói, mái dốc nhà nhỏ). `tube_module`/`roof_extras` cũ đã bỏ (chuyển sang kit.py).

## Bản đồ
`MATS` (thêm `wallwin_a`, `wallwin_b`, `wallbay`, `roofcl`, `atlas`), `WALL_TINTS` (nâu vàng/kem/pastel/xám bê tông), `Soup.tri/quad/polygon/save`, `Frame`, `box` (vật liệu `wallbay` dùng UV cố định = 1 texel thạch cao sạch), `wall_quad`, `far_wall`, `parapet`, `gen_building(S, b, D=None)`.

## Liên quan
osmdata.py (area, centroid, pip, ring_dist, is_convex); kit.py (bay, roof_kit; kit import ngược `box`/`Frame`); texgen.py (texture các vật liệu mới); Soup.tess do build_city gán.

## Được dùng bởi
groundgen.py, trees.py, kit.py, wires.py, build_city.py

**2026-12-18 (D23)**: `Soup.tri/quad/tri_hint` nhận `ex=` (4 số/đỉnh, lưu trong .npz, xuất thành thuộc tính `_ba`/`_bl`) cho vật liệu `bfacade`/`broof` của `pipeline/bldg.py`; `gen_building` vẫn dùng cho nhà vùng chi tiết (`whole=True`).

**2026-12-18**: `MATS` thêm `iron`, `cloth` ở CUỐI (giữ nguyên chỉ số cũ): vật liệu 2 mặt, màu theo đỉnh, dùng cho near_detail.glb / props.glb.


## BH5 (2026-12-22)
`Soup.save(path, warp=False)`: warp=True áp `bh5.warp` lên vị trí trước khi ghi npz.

## POI lớp mặt tiền (2026-12-23)
`_poi_ctx(b, f, u)`: mã lớp gian (POI ≤ 6 m tâm gian; nhà nhỏ cả nhà) → `kit.bay(..., ctx=)`. Cập nhật: 2026-12-23

## `gen_building(S, b, D, lot)` (2026-12-28) <!-- shopfront-1228 -->
Tham số `lot` (lô `whole` của bldg): `lot["dcol"]` (màu dữ liệu facade hoặc OSM, trước đây bị bỏ) thành tint của cả nhà (lệch +-6 % theo gian, rng riêng), và `facadestyle.shop_spec(lot)` truyền xuống `kit.bay`. Không có `lot` = như cũ.
- 2026-12-30: `gen_building` — lô nguyên khối trong phố cổ (`lot["oq"]`) không có màu dữ liệu → sơn cũ qua `facadestyle.oq_age`.

## Mái thật (2026-12-31)
`gen_building`: mái `roofcl` / `roof_tin` nhuộm theo quan sát qua `roofobs.tint` (mặc định tắt). Chóp ngói (nhà nhỏ, ngẫu nhiên) chỉ giữ khi không có quan sát hoặc quan sát đỏ (giữ màu texture, không nhuộm); xanh → tôn nhuộm, bê tông/trắng → mái phẳng nhuộm.
