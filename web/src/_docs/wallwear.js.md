# wallwear.js

Cập nhật: 2026-12-30

Tường và mái nhà THƯỜNG thật hơn: ố bẩn, vết dán, chống lặp. Chỉ tính toán (ALU), không thêm texture (0 MB GPU).

## Bản đồ
- `uWear` / `WX_ON`: mặc định TẮT (2026-12-30: chưa đạt ngưỡng fps < 5 %, chưa chạy selftest); `?wallx=1` bật, 0..1.5 = độ mạnh. Khi tắt, GLSL không được biên dịch vào. A/B trực tiếp (phiên `?wallx=1`): `window.__hgWear.value = 0|1`.
- `wn`: nhiễu lấy từ texture 128x128 (16 KB, `wxNoise`), 1 lần lấy mẫu; chi tiết chỉ vẽ khi điểm ảnh < ~30 cm.
- `WX_WALL` (GLSL, đặt trước FACADE): `wxWall` chỉ sơn lên phần tường trơn (so màu với tường đã làm cũ, nên không đè cửa/kính/biển): vệt mưa dưới bậu cửa (`gSX/gSD/gSW` do `facade0` đặt), vệt nước điều hòa (`gAX/gAD`), mốc treo dưới gờ sàn, mốc đen chân tường, mốc đen tường chắn mái/gờ, mảng trát vá, vết nứt, giấy dán bạc màu (không chữ), gạch hằn dưới vữa (gần). `wxBump`: gạch hằn + hạt vữa, tắt dần theo khoảng cách. `wxMacro`: lệch tông theo toạ độ thế giới + vệt/mái chắn đen còn thấy ở xa.
- `WX_ROOF` / `wxRoof`: ngói (lệch từng viên, viên thay mới, rêu ở mạch), tôn (vệt gỉ dưới hàng đinh, tấm thay), bê tông (vá nhựa/láng, mốc đọng), lệch tông theo khu.
- `patchWallTex`: `M_wallbay` (trộn bản sao lệch ngang theo mảng + lệch tông), `M_wallwin_a/b`, `M_roofcl`, `M_roof_tin*` (chỉ lệch tông).

## Liên quan
buildingmat.js (móc ghi `[wallx]`), materials.js (gọi `patchWallTex` cho tile).

## Được dùng bởi
buildingmat.js, materials.js

## Ghi chú
Shader chỉ biết chiều cao từng tầng, không biết đỉnh tường: vệt nước từ mép mái xuống cần pipeline xuất chiều cao đỉnh tường (chưa làm).
