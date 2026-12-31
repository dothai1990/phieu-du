# trees.py

Cập nhật: 2026-12-19 (đã chạy `build_trees.py`: 910 -> 902 cây; vùng trống cổng Đắc Nguyệt Lâu/trục cầu/Tháp Rùa kiểm: cổng ≥ 11,1 m, trục ≥ 10,5 m, không cây > 9,5 m trong 24 m trục; 2 cây si che cổng đã mất)

**Mục đích**: Đặt cây theo loài: nút OSM (làm thưa <3,2 m) + dãy ven hồ + rải công viên; loài theo vùng (sát bờ: liễu/lộc vừng; ven hồ: thêm sấu/phượng/bằng lăng/si; công viên; phố theo bảng STREETS), cao theo khoảng của loài, lộc vừng/liễu xoay nghiêng về phía nước (`yaw`), một nửa si ven hồ thành cổ thụ (v=2).

## Bản đồ
`place_trees(lake, roads, buildings, green, bounds) -> (list, n_osm)`; hằng `HRANGE`, `NVAR`, `CROWN_R`, `STREETS`, `LAKE_MIX`, `LAKE_EDGE`, `PARK_MIX`.

## Liên quan
osmdata.py, groundgen.py (ROADS, on_water); nghiên cứu: docs/research/trees.md; số biến thể phải khớp treegen.py (SPECIES nv).

## Được dùng bởi
build_trees.py (ghi web/assets/trees.json); build_city.py chỉ gọi khi chưa có thư viện loài.

## Ghi chú
Luật phố ngoài danh sách chính thức (Đinh Tiên Hoàng, Lê Thái Tổ, Hàng Khay, Trần Hưng Đạo, Lý Thường Kiệt, Quang Trung, Bà Triệu) là ước lượng `verify`.

- 2026-12-18 (CHƯA chạy lại build_trees): thêm `landmark_zones()`/`clearance()`: cổng Đắc Nguyệt Lâu + trục cầu Thê Húc (kéo dài 30 m qua cổng) không cây trong 8 m/11 m quanh cổng; trong 24 m chỉ cây tán nhỏ (liễu/lộc vừng) cao <= 9 m; quanh Tháp Rùa cấm 14 m, cao <= 9,5 m trong 40 m. Cần `python pipeline/build_trees.py` để áp dụng.

**2026-12-21 (D28 cây phố)**: bước 4 trong `place_trees`: bù cây nhỏ ven đường (<= 110, nhãn `src='infill'`, `rule='street'`): dọc phố có tên (residential/tertiary/secondary/primary/living_street/unclassified), mép lòng đường + 0,9-1,4 m, cách mọi tường nhà >= 2,6 m (không chặn cửa/cửa hàng), cách cây khác >= 12 m, ngoài công viên và cách mép hồ >= 16 m, tối đa 6 cây/phố, 28 m một điểm xen hai phía; loài theo luật phố hiện có nhưng chỉ loài tán <= 5 m (`small_pick`), cao x0,75, trần 10,5 m; vùng chừa công trình biểu tượng vẫn áp dụng qua `add`. Chạy lại `build_trees.py`: 902 -> 1012 cây. Cập nhật: 2026-12-21

**2026-12-21 (sửa review Opus)**: `blocked()`/`building_dist()` quét 3x3 ô nhà 20 m (`near_rings`), trước chỉ ô của chính điểm nên 3/110 cây chèn đứng cách mặt nhà 1,4-2,3 m; `free(x,y,d)` quét `int(d//5)+1` ô (trước cố định ±2 ô = 10 m, thiếu cho khoảng 12 m). Kiểm: `python pipeline/check_trees.py` (chèn: cách nhà >= 2,6 m, cách nhau >= 12 m) = 2,63 m / 14,0 m. Cập nhật: 2026-12-21

## D18 P3b (2026-12-21): đặt cây không phụ thuộc thứ tự
`place_trees(lake, roads, buildings, green, bounds, occupied=(), pad=0.0)`: `bounds` = rect chủ (x Đông, y Bắc, mét Blender), ứng viên sinh trong `bounds ± pad`, trả cây có gốc (làm tròn 1 cm) trong `[xmin,xmax) x [-ymax,-ymin)`. Tile gọi `pad = TREE_PAD = 48` (cần ngữ cảnh OSM ≥ 54 m; tilebuild.CTX = 64).
- Không còn `random.Random(20261218)` dùng chung, `free()` theo thứ tự, `per[name] >= 6`, `n_inf >= 110`. Ứng viên là hàm thuần của dữ liệu quanh nó: nút OSM theo vị trí; dãy ven hồ mỗi đoạn vòng hồ có seed riêng (`hkey("shore", a, b)`); công viên mỗi nút lưới (id, i, j) seed riêng; infill đi hết cả way (cùng dãy mọi cửa sổ) rồi băm không trạng thái giữ `INFILL_KEEP` (0,20 ≈ 113 cây, v1 trần 110).
- Giãn cách = ưu tiên băm: hạng loại (osm < shore < park < infill) rồi hash vị trí cao thắng; tham lam theo thứ tự đó, ứng viên bị loại nếu có cây thắng trong bán kính của loại nó (`styles.SPACING`: 3,2 / 6,5 / 7 / 12). `occupied` = cây các tile kề đã dựng (ưu tiên cao nhất); `place_trees.LAST["occupied_changed"]` đếm số lần chúng đổi kết quả (kỳ vọng 0, đã đo 0).
- Kiểm: hợp 110 tile cửa sổ 48 m = chạy cả vùng một lượt (984 = 984 cây phần trong, 0 lệch); 8 tile staged: 395 cây, cặp gần nhất cách quy tắc +0,02 m, infill cách mặt nhà ≥ 5,8 m.
- Bố cục cây cũ đổi nhẹ (osm 799/801, park 95/99, infill 113/110) — đúng kế hoạch 2.5; `web/assets/trees.json` v1 KHÔNG đụng (đổi ở P4).
- Bảng loài/giãn cách/bước nằm ở `pipeline/styles/<style>.py`; `use_style(name)` gắn lại (mặc định hanoi). Hằng cây không còn ở đầu file này.

## Đường phố thật (D31, 2026-12-23)
- Nguồn ứng viên mới `row` (bước 5): phố có tên, hai bên, gốc cách mép đường `ROW_OFFSET` 0,6 m (ngay sau bó vỉa), bước/tỉ lệ giữ/khoảng cách mặt nhà tối thiểu theo `ROW_CLASS` (phố lớn dày, ngõ phố cổ thưa và chỉ chỗ vỉa hè rộng). Hạng 2,5 (sau công viên, trước infill), giãn cách `ROW_SPACING` 7 m. Phố hẹp / sát nhà → loài nhỏ (`small_pick`, cao ×0,85, trần 12 m). Hash theo (id đường, bên, k) nên dựng theo tile vẫn tất định. `rank/spacing` giờ là bản sao của bảng style.

## Vật giữa đường (2026-12-28)
Kiểm: `python pipeline/check_onroad.py` (cả vùng, trước: 98/2490 thân cây đứng trên nhựa [osm 48, row 50], 49 thân nghiêng ra nhựa dưới 4,5 m [row 40, osm 9]). Nguyên nhân + sửa (dùng `roadmask.py`):
- `blocked()` chỉ xét đoạn đường GẦN NHẤT (`rg.nearest`): đường nhỏ/lối đi bộ gần hơn che mất đường lớn -> nay xét MỌI đường (`rg.within`, d < nửa bề rộng + pad).
- `ROW_OFFSET` 0,6 m tính từ mép nhựa, trừ bó vỉa 0,18 m chỉ còn 0,42 m -> nay `KERB_W + 0,7` (thân >= 0,6 m sau bó vỉa, trên dải vỉa hè).
- Cây OSM mapped trên nhựa (băng đường 11 m của Lê Thái Tổ/Hàng Khay quá rộng so với thực): `off_road()` đẩy ra vỉa hè gần nhất (<= 5 m, sau bó vỉa 0,8-2,6 m, không vào nước/nhà); không có chỗ thì bỏ. Cây giữa hai làn song song (dải phân cách) vẫn giữ (`RoadMask.edge` trả +0,01).
- Thân nghiêng: bảng `lean`/`th` ở treegen (lộc vừng 2,2-2,8 m, liễu 0,9-1,4 m, bằng lăng đến ~0,85 m) + `yaw` ngẫu nhiên -> `fit_lean()`: thử yaw quanh yaw đã chọn (bước pi/8), rồi biến thể khác, rồi loài thân thấp (`LEAN_FALLBACK` sấu/bằng lăng/liễu); hết cách thì bỏ cây. `LEAN_OK` 0,2 m.
- Sau (dựng cây cả vùng 72 tile, `data/work/onroad_1228/trees_all.py`): 1/2473 trên nhựa, 0 nghiêng ra nhựa; mất 17 cây (2490 -> 2473). Tất định theo vị trí nên v1 và tile như nhau; `roadmask.py` đã vào `GEN_FILES` + `trees_gen()`.

## Tán cây không đè lòng đường (2026-12-29, review phố mục 3)
- `fit_lean()` giờ kiểm cả TÁN: lá thấp hơn `CROWN_CAP` 4,5 m không lấn quá `CROWN_OK` 0,5 m qua mép nhựa. Lá lấy từ thư viện thật (`treelow.crown_cells`), độ sâu lòng đường lấy từ lưới cục bộ `crown_grid` (31x31 ô 0,8 m). Thử theo thứ tự: yaw, biến thể, cao hơn (trần HRANGE) của loài đã chọn; rồi `LEAN_FALLBACK` (phạt `CROWN_SWAP`). Không đạt thì giữ phương án lấn ít nhất (không bỏ cây vì tán).
- Bề rộng đường: `groundgen.road_w(r)` (thay `ROADS[hw][0]`).
- Đo (72 tile, bước cây Python): tán lấn > 0,3 m 1579/2473 -> 251/2725; > 1 m 1478 -> 45; thân trên nhựa / nghiêng ra nhựa (check_onroad) 0 / 0; check_trees PASS. Đo lại: `data/work/fix_1229/trees_lm/trees_all.py` rồi `crown_check.py after`.
- Cần: `tree_lowfoliage.json` (chạy lại `treelow.py` khi đổi thư viện cây). `treelow.py` và file json CHƯA nằm trong `tilebuild.trees_gen()`.
- 2026-12-30: ứng viên cây không phải OSM cách cột đèn (`wires.lamp_points`) < `LAMP_CLEAR` 1,0 m bị bỏ.

## 2026-12-30 tầm nhìn địa danh + crown check
- `SIGHTS` / `sight_zones()` / `sight_cap()` (chỉ khi style `hanoi`; điểm lat/lon): Tháp Hòa Phong (cao ~10 m): cây trong 10 m cao <= 5,5 m, trong 18 m <= 7 m, loài tán nhỏ. Toà Metropole 1901 (mặt Ngô Quyền): <= 11 m trong 14 m, <= 13 m trong 22 m, cây trồng thêm (không phải OSM) giãn >= 18 m. Cây OSM không bị xoá / dời, chỉ thấp đi. Thêm địa danh = thêm 1 dòng `SIGHTS` (mặt tiền = 2 điểm).
- `fit_lean(..., hmax)`: thử cây cao hơn không được vượt trần này (trước đây có thể phá trần vùng cổng cầu).
- Crown check: `CROWN_N` 15 -> 25 (lưới 20 m, tán si / xà cừ vượt 12 m); phép hỏi "có đường gần đây không" dùng `CROWN_RMAX` = 40 m cố định (mặc định theo đường rộng nhất được nạp -> v1 và tile có thể khác nhau). Lưới 2601 ô / cây phố: bước cây tile chậm hơn.
- Đo (4 tile quanh 2 địa danh): Hoà Phong max 16,5 -> 7,0 m; Metropole 6 cây cao TB 16,5 -> 3 cây 11,3 m; cây OSM mất 0; `check_trees` PASS. CHƯA dựng lại tile thật. Chạy lại: data/work/r1230_trees/README.md. Cập nhật: 2026-12-30
