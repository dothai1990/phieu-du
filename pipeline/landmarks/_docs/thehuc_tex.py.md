# thehuc_tex.py

Cập nhật: 2026-12-19

Texture thủ tục (numpy, lưu bằng bpy) cho cầu và cổng, cache `data/raw/textures/landmarks/thehuc/*_v3.jpg|png` (đổi `VER` để vẽ lại). Màu lấy mẫu từ ảnh Commons, không dùng điểm ảnh ảnh thật → không cần ghi công.

## Bản đồ
- Nét vẽ: `stroke`, `ellipse`, `bezier`, `glyph_column` (cột chữ giả, không đọc được).
- Lặp ô: `red_paint` (sơn son bong tróc, vệt bẩn), `deck_planks` (ván dọc 3,2 × 4 m, nối đầu so le, sáng giữa tối mép), `post_foot` (ống bê tông chân cột; mực nước z = −0,6 ứng v 0,90 khi tile 6 m), `stucco` (vữa xám), `tile_floor` (gạch đỏ nâu).
- Tấm riêng: `phoenix_panel` (ô xanh trên cổng), `relief_panel` (rùa-sen, kỳ lân), `couplet`, `plaque` (bảng đỏ/trắng chữ giả).

## Liên quan
- `thaprua_tex.py` (dùng lại `fbm`, `smooth`, `lerp`), `thehuc.py`.

## Được dùng bởi
- `thehuc.mats`.

- 2026-12-18 DÃ DỰNG (landmarks.glb 7,37 MB): VER v9. SỬA LỖI GỐC: glyph từ FONT curve của Blender chỉ ~0,31 đơn vị/em (woff2 quy đổi ~1/3) nên chữ cũ (v1–v7) bé 3 lần + nhòe bởi embolden; nay `GLYPH_K = 3.0`, `bold=0.018`, hộp raster có đệm (hết vạch quấn np.roll). Ảnh kiểm 1,5 m: data/preview/thehuc_text_close.png (bảng lan can) + thehuc_text_close_plaque.png (câu đối). Trước đó v7: bảng chữ dựng ở 520-720 px/m (plaque_rail 3 m = 2040 px), bảng đối 600 px/m, chữ đối trên tấm phượng vẽ ở 2x (`up2`). JPEG q92. Cần chạy blend.sh build_landmarks.py + verify_glb.
