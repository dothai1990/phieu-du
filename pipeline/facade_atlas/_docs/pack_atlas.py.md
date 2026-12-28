# pack_atlas.py

Cập nhật: 2026-12-21 (v2)

**Mục đích**: Cân trắng nhẹ theo ảnh (0.6), khớp độ sáng, làm nét, xếp kệ 4096 (viền 8 px), albedo.jpg q88, albedo_2k.jpg, normal.jpg 2048 (độ cao từ độ sáng, glass lõm), meta.json (cells + attribution), tờ xem trước. Định dạng meta: docs/research/facade_atlas.md.

## Liên quan
pipeline/facade_atlas/README.md; docs/research/facade_atlas.md.

## Được dùng bởi
chạy tay (xem README thư mục).

**v2 (2026-12-18)**: (a) ô CẮT SÁT lỗ cửa: chỉ lấy phần element đã chọn (bỏ viền tường 4%; `TIGHT` ghi đè riêng từng ô, vd `wt014a` bỏ phần tường bên phải); `glass_rect` quy lại theo ô mới; (b) khử sáng `delight()`: chia cho độ chói làm mờ rất mạnh (sigma 22% cạnh ngắn, kẹp 0,65-1,7, mũ 0,9) rồi đưa về độ chói đích - giữ màu/bẩn/nan; ra `albedo_delit.jpg` (+`_2k`) cùng bố cục với `albedo.jpg`; (c) `swatches.py` định nghĩa 14 mảnh "da" (sơn xanh/teal/nâu/đỏ, chớp teal/đen/gỗ/đỏ, sắt đen/gỉ, vữa trung tính làm mịn, nội thất tối/rèm/ô kính) cắt từ ô đã nắn, kích thước cố định 192 px, đóng chung atlas, ghi `meta.json["swatches"]=[{id,kind,u0,v0,u1,v1,m,px,src}]` (m = số mét phủ bởi cả mảnh; lấy vùng con, không lặp). meta `version: 2`, giữ nguyên `cells`. Normal tính từ ảnh khử sáng. Xem nhanh: data/preview/w3d_swatches.png.

Cập nhật: 2026-12-21: meta cells/attribution có `city`; JPEG q82 để giữ atlas ≤14 MB với 99 ô.

**2026-12-21**: meta.json có `exclude` = EXCLUDE (sf014, sf018, sf068a, sf069a, sf069b; ô có chữ) — nguồn duy nhất cho winunit.py và web. Cập nhật: 2026-12-21

- 2026-12-21: meta.json ghi LF (newline="
") để khớp repo/manifest.
