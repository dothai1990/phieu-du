# winunit.py

Cập nhật: 2026-12-19

**Mục đích**: dựng 1 cửa sổ 3D THẬT (hình học cho chiều sâu, ảnh chỉ làm "da") vào Soup `Near_*`. Mọi phần dùng vật liệu `facadeAtlas` (M_facadeAtlas), uv vào atlas (gốc trên-trái, như meta.json), màu đỉnh = hệ số nhân (màu tường cho vữa, ~0,9-1 cho sơn).

## Bản đồ
- `_load/cells/sw/cell_by_id/pick`: đọc `meta.json` (cells + `swatches`); `STATS[(kiểu, lod)] = [số cửa, tam giác]`; `SLATS_PER_M` (6) = mật độ nan.
- `B` (builder): `suv` (uv = vùng con ngẫu nhiên của mảnh da phủ đúng a x b mét, không lặp), `Q` (quad theo (u, w ra ngoài, v lên); `whole=` ép cả ô ảnh), `box` (hộp trong hệ tường, chọn mặt f/b/T/B/L/R), `dbox` (thanh chéo).
- `leaf(...)`: một cánh cửa chớp: lod 0 = khung (2 thanh đứng + 2 thanh ngang) + tấm nền tối + nan nghiêng thật (mặt trên dốc + mép dưới dày 2,2 cm, ~6 nan/m); lod 1 = MỘT tấm có ảnh nan (cả ô `window_french`/`window_tube`).
- `grille(...)`: song sắt vuông 1,6 cm (0 thẳng, 1 lưới, 2 thoi), mặt trước + 1 mặt hông hướng vào giữa; da `iron_black` / `iron_rust`.
- `unit(N, f, uc, v0, w, h, style, dep, rng, wallcol, palette, state, lod, bay, lit, curtain, grill, shut_on)`: viền dày (vữa, nhô `dep` 14-22 cm; kính lùi 3,5 cm nên lõm nhìn thấy 11-19 cm), thành lõm 3 mặt, bậu + gờ nhỏ giọt, mặt kính/nội thất (da `interior_*`), khung cánh 5-7 cm (+ song đứng giữa với cửa nhà ống), song sắt, cánh chớp 3 trạng thái (`closed` / `ajar` 20-45° / `open` gập phẳng vào tường). `state='ajar'` không chớp = cánh kính hé. Trả số tam giác.
- `cas(...)`: cánh kính hé (khung 4 dải + tấm nội thất).

## Kích thước thật (đặt ở neardetail.window_units)
Nhà ống/cũ: rộng 1,0-1,4 x cao 1,4-2,0 (cũ <=1,8; tập thể <=1,3 x 1,3-1,6); Pháp: 1,1-1,3 x 2,2-2,6; vị trí (u, tầng) = cửa vẽ. Mức: lod 0 (đỉnh cửa < 7.4 m): ~115-125 tam giác/cửa; lod 1: ~19.

## Liên quan
neardetail.py (gọi `unit`), prim.py (`col4`, `shade`), citygen.py (Soup.quad, vật liệu `facadeAtlas`), web/assets/facade_atlas/meta.json (cells + swatches) - qua: uv atlas gốc trên-trái, tên swatch (paint_green/teal/brown/red, louvre_*, iron_*, plaster, interior_*); web/src (gắn `albedo_delit*.jpg` + normal vào `M_facadeAtlas`).

## Được dùng bởi
neardetail.py; preview_win.py (phòng trưng bày w3d_gallery).

Còn thiếu / giới hạn: tường thành phố không bị khoét (lõm = viền vữa dày quanh mở cửa); sơn chưa có mảng bong (chỉ da sơn phẳng + da gỗ cũ/đỏ); cánh mở phẳng có thể chạm cửa kế bên khi nhịp hẹp (đã kẹp theo `bay`).

**2026-12-19 (giảm dung lượng near_detail)**: uv da vật liệu giờ ĐỒNG NHẤT trong một cửa: `B.__init__` rút MỘT cặp lệch (ox, oy) cho cả cửa, `suv` làm tròn kích thước quad theo bước 4 cm → các nan/thanh cùng cỡ có uv y hệt (Draco mã hóa gần như miễn phí; mất vân gỗ ngẫu nhiên giữa các nan, không thấy được). Màu đỉnh làm tròn theo bước `CQ = 8`/255 (`snapc`, băng màu < 3 %). Hình học, tên vật liệu, hợp đồng uv KHÔNG đổi. Thử nghiệm đo: `pipeline/exp_near_size.py`.

**2026-12-19 (lod 2)**: `unit(..., lod=2)` = bản gọn cho tường hông và mặt tiền tầng cao: bỏ mặt trần lõm (thành trên) và mặt trước của bậu, khi chớp đóng thì tấm ảnh chớp thay luôn mặt trong (một quad), còn lại như lod 1 (~14 tam giác/cửa). `STATS` có thêm khóa (kiểu, 2). Cập nhật: 2026-12-19

**2026-12-21 (D25 vòng 3, atlas 99 ô)**: ô ảnh một-tấm chọn bằng `slab_cell(style, w, h, rng)` = 1 trong 4 ô cùng loại (`window_tube` 24 / `window_french` 24 / `window_modern` 8) có tỉ lệ gần cửa nhất (không còn danh sách cố định `SLAB_TUBE`, giữ cho công cụ). Kiểu mới `style="modern"` (khung như tube) cho tường hông nhà kính/hiện đại. `balcony_cell`: 30% cửa Pháp lod ≥ 1 có tấm lan can (ô `balcony`, tỉ lệ 1,3-2,7) phủ phần dưới ô cửa. `EXCL` (sf014, sf018, sf068a, sf069a, sf069b) bị bỏ ngay lúc `_load` (khớp loại của web D25). Bố trí (wlayout) KHÔNG đổi. Cập nhật: 2026-12-21

**2026-12-21**: danh sách ô bị loại (chữ đọc được) lấy từ `meta.json["exclude"]` (pack_atlas ghi; EXCL_FALLBACK chỉ khi meta cũ). Web `facadeatlas.js` nên đọc cùng `meta.exclude` thay NO_TEXT. Cập nhật: 2026-12-21


## BH5 (2026-12-22)
- Mỗi cửa lệch ±1,2 cm / ±1 cm và nghiêng ±0,9° (`B.tf`, rng riêng theo vị trí tường — các dòng rng khác không đổi). Mép ngoài khung viền có váy vát (3 quad + 2 tam giác góc: đóng khe hở mép viền, đọc như phào bo) + phào đầu cửa (lod 0). `SLATS_PER_M` 5 (trước 6) để giữ ngân sách near_detail.
- 2026-12-22 (cắt ngân sách near): `SLATS_PER_M` 4,0 (BH5); váy vát viền cửa chỉ khi `lod == 0`; bỏ phào đầu cửa (lintel) lod 0. near_detail 40,4 -> 31,95 MB.
