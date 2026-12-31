# taa.js

Cập nhật: 2026-12-31

Khử răng cưa theo thời gian (TAA) cho Cao / Tối đa, thay SMAA. Mỗi khung camera lệch dưới 1 điểm ảnh (Halton 2,3, 8 mẫu); khung mới trộn với kết quả cũ, tìm lại bằng chiếu ngược (depth + camera khung trước, không có bộ đệm vận tốc). Hết lấp lánh ở dây điện, lan can, song cửa, ánh lóe gương; làm mịn luôn nhiễu của bóng PCF và bóng tiếp xúc.

## Bản đồ
- `TAAPass(depthTexture, camera, o)`: 2 target lịch sử half-float (ping-pong). `resolve`: 3x3 láng giềng của khung mới (YCoCg, nén màu `c/(1+max c)` để chấm nắng chói không lấn), lấy depth gần nhất trong 3x3 để chiếu ngược, kẹp lịch sử vào khoảng phương sai (gamma 1,25 khi đứng yên, 0,8 khi chạy nhanh) giao với min/max -> chống bóng ma; trọng số lịch sử `alpha` (đứng yên) -> `alphaMove` khi chuyển động >= `moveRef` px/khung; ra khỏi màn hoặc `reset` thì lấy khung mới. `out`: làm nét nhẹ (`sharpen`, 4 láng giềng) rồi trả về HDR tuyến tính.
- `beginFrame()` / `endFrame()`: lệch rồi trả ma trận chiếu của camera quanh cả khung (cảnh, AO, gương nước thấy cùng một độ lệch); `endFrame` lưu VP chưa lệch của khung này cho khung sau. Camera nhảy > 5 m (dịch chuyển tức thời) thì `reset`.
- `setOptions(o)`, `setSize(w,h)` (đổi cỡ = `reset`).

## Liên quan
- nearfx.js: tạo, chèn ngay trước bloom (sau tia sáng/DOF, còn HDR), bọc `composer.render` để gọi begin/endFrame, tắt FXAA/SMAA khi TAA bật, `?taa=0|1`, `?taasharp=`.

## Được dùng bởi
- nearfx.js

## Ghi chú
- Vật chuyển động (chim, người, cây lay) không có vận tốc riêng: dựa vào kẹp láng giềng, có thể mờ nhẹ ở viền khi chạy nhanh.
- Hạt phim (OutputPass) vẫn sắc vì TAA đứng trước OutputPass.

**Cập nhật: 2026-12-24**: sửa nhấp nháy: `render()` dựng `invVP` từ ma trận chiếu KHÔNG rung (`this.P`) khi đang rung, khớp `prevVP` → lịch sử đọc đúng tâm điểm ảnh; trước đó mọi cạnh rung mỗi khung (tường 1,6–2,6 % → ~0,2 % điểm ảnh đổi khi camera đứng yên). Đo: web/README.md "Nhấp nháy cây và tường".

## 2026-12-31 maxperf
- `setSize` giữ lịch sử khi đổi cỡ (dynres): chỉ đổi cỡ target sẽ ghi tiếp; target kia đổi cỡ trong `render()` khi tới lượt ghi. Lịch sử đọc theo UV nên ảnh cỡ cũ vẫn dùng được, không chớp răng cưa mỗi bậc. `keepOnResize=false` (`?taakeep=0`) = cũ (đổi cả hai + reset).
