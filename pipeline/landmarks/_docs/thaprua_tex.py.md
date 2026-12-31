# thaprua_tex.py

Cập nhật: 2026-12-29 (lm_1229c)

Texture vữa vôi cũ vẽ bằng numpy (chạy trong Blender, lưu bằng bpy) vào `data/raw/textures/landmarks/thaprua/*_v3.jpg|png` (cache; đổi `VER` để vẽ lại). Màu lấy mẫu từ ảnh Commons, **không dùng điểm ảnh ảnh thật** → không cần ghi công ảnh.

## Bản đồ
- `fbm` (nhiễu 1/f tuần hoàn bằng FFT), `save` (ghi nguyên tử), `face_texture` (một mặt tường đúng W×H mét: loang màu, mảng bong tróc, vệt đen/rêu chạy xuống từ gờ mái, mép hốc, bệ cửa; ẩm/rêu sát chân, vệt bóng dưới gờ, vẽ sẵn cửa sổ/huy hiệu/bảng), `plain_texture` (vữa lát được cho gờ, tường chắn, bệ), `reed_texture` (thẻ alpha sậy/cỏ).

## Liên quan
- `thaprua.py` (bố cục hốc truyền vào để vẽ trùng vị trí hình học), `bl_common.ROOT`.

## Được dùng bởi
- `thaprua.build`.
- 2026-12-29 (lm_1229c): `VER` v4; sáng màu (BASE 0,63/0,61/0,565 → 0,79/0,765/0,70, OCHRE sáng hơn) và giảm vệt đen/ẩm/loang: trong game tháp đọc gần đen, ảnh thật xám kem nhạt.
