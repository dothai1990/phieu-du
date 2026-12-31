# wires.py

Cập nhật: 2026-12-31

**Mục đích**: Đồ vật đường phố vùng chi tiết (tất cả NoCol): cột điện, bó dây điện/viễn thông võng (parabol) giữa các cột dọc các phố trong `zone.STREETS`, dây thả xuống mặt tiền, hộp biến áp, xe máy đỗ trước mặt tiền. Trả `{ô: Soup}`; build_city lưu `Wire_<ô>.npz` rồi gộp vào mesh `Detail_<ô>_NoCol` lúc export.

## Bản đồ
`facades` (cạnh mặt tiền chi tiết), `_resample`, `cable` (ống 3 mặt chia 4–7 đoạn, võng), `oq_pole`/`oq_span` (lớp xa phố cổ), `oq_tangle`/`oq_cross`/`oq_coil` (lớp near phố cổ), `Streets`/`route`/`across` (luật qua đường), `build`, `_block`.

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
- 2026-12-29: chỉ sửa chỗ đọc bề rộng: `road_grids`, `lmin` (khoảng cột sau lề) và `hw_of` (bề rộng lớn nhất theo tên phố, cho vỉa hè bãi xe) dùng `groundgen.road_w(r)` thay `ROADS[hw]`; cột/vỉa hè kéo sát lại theo đường hẹp hơn khi dựng lại.
- 2026-12-30 (review phố 1229 mục 7 "phố cổ không thấy cột/dây, không đèn đường"): nguyên nhân = phố cổ không nằm trong `zone.STREETS` nên chỉ có cột/dây ở lớp gần (nhìn xa = trống). Nay đường trong hộp `styles OLD_QUARTER` (`oq_road`: hạng LANE_HW, không phải 3 phố ven hồ) có cột + bó dây ở lớp xa: khoảng cột `OQ_STEP` 21–27 m, ngay sau lề (`OQ_MARGIN` 0,15), một bên mỗi way; không còn vỉa → giá đỡ trên tường (`_oq_spot`, `_wall_hit`; không ghi vào `poles_out`). Vẽ: `oq_pole` (tay xà, hộp, cuộn cáp, dây thả, đèn ngắn cách cột), `oq_span` (3 dây điện + 2–3 bó to + 4–7 cáp lỏng). Nhịp phố cổ luôn vào `spans_out`.
- 2026-12-30: thêm `road_poles` (tách chỗ tính cột; phố ngoài phố cổ đặt y như cũ), `lamp_points` (đèn đường `lamps.py`, cũng là vùng cấm trồng cây của `trees.py`), `build(..., lamps_out=)`, `use_style()`. Kiểm: `data/work/street_1230/`.

- 2026-12-30 (main): build(clip=) (main, after Opus review): Old Quarter poles + street lamps only inside clip (tiles pass v1 BOUNDS for ha-noi) — without it tiles had +16.3k Wire_ tris beyond v1 BOUNDS and check_tiles Detail (0.1 %) would fail. Empty window∩clip -> no OQ poles for that road.
- 2026-12-30 (giảm tam giác, ngân sách byte): dây lớp xa phố cổ mỗi nhịp = 2 dây điện (2 đoạn) + 2 bó to r 5,5–8 cm (3 đoạn) + 2–3 dây lỏng r 1,8–3 cm (3 đoạn) thay ~11 dây 5 đoạn; cột 5 mặt, 1 cuộn (70 % cột), 1–2 hộp, 2–3 dây thả 3 đoạn. Lớp gần: ít đoạn hơn mỗi đường cong, cuộn 1 vòng khi `light`, nhịp phố thường 2–5 bó. `lamp_points` nhớ kết quả (`_LAMPS`, cửa sổ + `LAMP_PAD` 6 m = TREE_PAD − WIRE_PAD) → bước wires và trees dùng chung 1 lần tính; thêm tham số vị trí đèn phải vào `key`. 72 tile: xa 287 990 → 144 250 tam giác, gần 392 586 → 231 996. Công cụ: `data/work/r1230_wires/`.
- 2026-12-30 (phố cổ thưa sau khi giảm tam giác): thêm rối dây CHỈ ở lớp near (hiện trong ~90–230 m theo chất lượng): `oq_tangle` mỗi nhịp = 2 dây lỏng võng khác nhau, bó tách đôi rồi nhập lại (55 %), đoạn dây thừa rủ xuống (40 %), dây chéo qua phố từ mặt nhà này sang mặt nhà kia (80 %); `oq_coil` = cuộn cáp lớn trên mặt cột phía đường (50 % cột). Seed `oqtangle|id|k0`, `oqcoil|id|k`. Dây thấp song song cũ 2–4 → 1–2. Lớp xa: cùng số tam giác, chỉ cho 2 đầu dây lỏng lệch độc lập (bắt chéo nhau), võng rộng hơn. 72 tile: xa 144 250 (không đổi), gần 231 996 → xem `data/work/t1230_wiresdense/measure_after.json` (~+10 % tổng dây; 4 tile phố cổ +16…20 %). Công cụ + bản cũ: `data/work/t1230_wiresdense/`. Cần `makeregion` lại.

## Dây qua đường phải gần vuông góc (2026-12-31)
- Lỗi (anh): dây nối chéo từ bên này sang bên kia phố. Gốc: nhịp nối 2 cột đứng hai bên đường; dây thả từ cột tới nhà bên kia bất kỳ góc; `oq_tangle` kéo dây chéo từ mặt nhà sang mặt nhà (chưa lên game).
- Luật: `Streets(roads).ok(p, q)` — đoạn cắt tim đường (bó vỉa + phố đi bộ) phải lệch pháp tuyến ≤ `MAX_OFF` 20° và dài ≤ lòng đường + `CROSS_PAD` 7 m; dây dọc phố lướt qua miệng ngõ được phép.
- Dây thả (`oq_pole`, `lane_pole`, `pole_clutter`, cột phố chi tiết): `reachable` lọc mặt nhà, `drop_target` kéo về giữa mặt nhà nếu lệch.
- Nhịp: `route` — hợp lệ thì giữ; không thì chạy dọc một bên rồi qua đường thẳng tại cột đầu kia tới giá trên tường đối diện (`across`, `bracket`); không có tường → bỏ nhịp (còn khe). Đoạn qua đường ít dây hơn (`oq_span(cross=True)`).
- `oq_tangle` bỏ dây chéo; `oq_cross` (lớp gần, 65 % nhịp): 1–2 dây ngang phố tại một trong hai cột.
- Cột không dời; `spans_out` vẫn ghi cặp cột (seam_check, bikes_place như cũ). Đổi chữ ký: `oq_pole/lane_pole/pole_clutter(..., st)`.
- Kiểm: `python pipeline/check_wires.py`. Công cụ + bản cũ: `data/work/t1231_wirecross/`. Cần `makeregion` lại.
