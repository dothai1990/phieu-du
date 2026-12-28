# wires.py

Cập nhật: 2026-12-23

**Mục đích**: Đồ vật đường phố vùng chi tiết (tất cả NoCol): cột điện, bó dây điện/viễn thông võng (parabol) giữa các cột dọc các phố trong `zone.STREETS`, dây thả xuống mặt tiền, hộp biến áp, xe máy đỗ trước mặt tiền. Trả `{ô: Soup}`; build_city lưu `Wire_<ô>.npz` rồi gộp vào mesh `Detail_<ô>_NoCol` lúc export.

## Bản đồ
`facades` (cạnh mặt tiền chi tiết), `_resample`, `cable` (ống 3 mặt chia 4–7 đoạn, võng), `build`, `_block`.

## Liên quan
zone.STREETS, groundgen.cell_of/on_water, kit.tube/abox/motorbike, osmdata.SegGrid, clutter (tube/cable, D31); dữ liệu từ `prep.pkl` (roads, buildings có `detail`).

## Được dùng bởi
build_city.py (step_wires, v1), tilebuild.py (step_wires, tile; truyền `near_out`)

## D18 P3b (2026-12-21): không phụ thuộc cửa sổ
`build(roads, buildings, bounds, lake, own=None, spans_out=None)`. Mọi số ngẫu nhiên seed theo (id đường, chỉ số mẫu dọc CẢ way) — `random.Random("pole|id|k")` cho dây thả, `("span|id|k")` cho nhịp — không còn dòng rng chung theo thứ tự cột; `k % 3 / % 2` (máy biến áp, hộp) theo chỉ số mẫu, không theo chỉ số trong danh sách đã lọc. `own` = rect cảnh [x0,z0,x1,z1]: cột + dây thả thuộc cột, nhịp thuộc cột ĐẦU (nằm trong ô của cột đầu, không phải ô điểm giữa); xe/vỉa hè theo vị trí (rng theo mặt tiền). `tag_hw` + cache `_HW` toàn cục bỏ (phụ thuộc tile dựng trước): dùng `hw_of` cục bộ. Kiểm: dựng theo 110 tile (pad 42) = dựng cả vùng một lượt, 52/52 nhịp, 0 lệch tam giác mỗi ô. Dựng lại v1 sẽ khác nhẹ (ô chứa nhịp, hộp/biến áp) — v1 đã xuất bản không đụng.

## Đường phố thật (D31, 2026-12-23)
- `SIDEWALK_H` 0,12 → 0,15 (= groundgen `APRON_H`); vỉa hè trước mặt nhà nay lấp từ mặt nhà tới mép dải apron: rộng = d − nửa đường − `KERB_W` − `APRON_W` (tối đa 4 m, ≥ 0,25 m mới dựng). Rủi ro: dựng v1 cả vùng (không có apron) sẽ hở 1,58 m giữa vỉa hè và đường.

## Nhìn gần không giả (D31, 2026-12-23): rối dây ở lớp near
- `build(..., near_out=None)`: tile truyền `near_out={}` → nhận `{ô: Soup}` lớp near (tilebuild lưu `Near_<ô>_ClutW.npz`, gộp vào `Near_<ô>_NoCol`). `None` (v1) = như cũ, Detail không đổi. `CLUTTER=0` tắt.
- Cột phố chi tiết (`zone.STREETS`): thêm `pole_clutter` (dòng rng riêng `"pclut|id|k"`, không đụng rng cũ): bó dây quấn quanh cột, vòng dây chùng, cuộn dây dự phòng (2 vòng), dây chạy xuống chồng hộp nối có đai, 2–4 dây thả thêm tới mặt tiền. Mỗi nhịp: thêm 3–7 dây viễn thông mảnh võng khác nhau (`"sclut|id|k"`).
- Phố thường (`LANE_HW`: residential/tertiary/secondary/primary/unclassified/living_street) — trước không có cột: nay có cột bê tông (`lane_pole`, không xà ngang, cao `LANE_H` 7,2 m, cách 32–40 m) + nhịp 2 dây điện + 3–6 dây viễn thông, rối dây nhẹ (`light=True`) ở 60 % cột — CHỈ ở lớp near (city.glb không đổi). Mặt tiền tìm từ mọi cạnh nhà (`facades(every=True)`). Chủ: cột theo vị trí, nhịp theo cột đầu (như cũ).
- Vật liệu `paint` (không texture, màu đỉnh) qua `clutter.tube/cable`; không phải `atlas`.

**2026-12-24 (xe máy + kính + cây ship): **vòng xe hộp cũ (`kit.motorbike`) chỉ chạy khi `own is None` (dựng v1/seam_check). Chế độ tile (`own` = khung ô) bỏ xe hộp, giữ vỉa hè; xe thật do `bikes_place` đặt. (Hook gốc ghi `near_out is None` nhưng cả hai chế độ đều truyền `near_out`, nên dùng `own`.)

## Cột không đứng giữa đường (2026-12-28)
- **Lỗi**: cột đặt cách tim đường `lat = max(khoảng cách tới mặt tiền − 1,25; 2,0)` — không xét bề rộng mặt đường. Phố 9–14 m (nửa đường 4,5–7) có mặt tiền gần hoặc sàn 2 m ⇒ cột nằm trên nhựa; cột mẫu số 0 của đường nhánh nằm đúng tim phố chính (nút giao); cột đè vạch qua đường. Trước sửa (toàn vùng, 72 tile): 1065 cột, 393 trên mặt đường, 9 trên vạch qua đường.
- **Sửa** (`KERB_FIX = True`): `lat ≥ nửa đường + KERB_W + POLE_MARGIN(0,4)`; nếu giữa vỉa và tường không còn chỗ (tường − 0,35 < lmin) thì bỏ cột; sau đó thử trượt dọc phố `SHIFTS` (0, ±2, ±4, ±6 m) cho tới khi `pole_clear` (ngoài mọi mặt đường kerbed + lề, cách đường `footway=crossing` ≥ `XING_CLEAR` 1,6 m), không chỗ nào thì bỏ cột. Chỉ số mẫu `k` giữ nguyên ⇒ seed/biến áp không đổi. Nhịp nối các cột còn lại (nhịp > 48 m bị bỏ như cũ). Kết quả: 797 cột, 0 trên mặt đường, 0 trên vạch.
- `road_grids(roads)`, `pole_clear(...)` mới; `build(..., poles_out=None)` nhận (id đường, k, x, y, lane) của cột được ghi (chỉ để kiểm). `KERB_FIX=False` = đặt cột cũ (số "trước" của `check_poles.py --before`).
- Kiểm: `python pipeline/check_poles.py` (xem `_docs/check_poles.py.md`). Chưa dựng lại vùng thật: cần `makeregion` toàn bộ (wires.py là GEN_FILES).
