# landmarkcull.js

Cập nhật: 2026-12-28

Chỉ chạy khi stream bật. Ở chất lượng Thấp ít ô được tải hơn, nhưng `landmarks.glb` luôn nạp đủ 76 công trình, nên công trình ngoài vòng ô hiện thành hộp lơ lửng trên đất trống ở chân trời. Module này ẩn công trình nào mà ô đất của nó chưa gắn, hiện lại khi ô gắn.

## Bản đồ
- `installLandmarkCull(root, stream)`: `root` = scene landmarks (con trực tiếp = từng công trình, mỗi cái chứa `<Node>_LOD` + collider). Mỗi công trình được gán vào ô có `rect` chứa TÂM hộp thế giới của nó (cùng phép thử nửa mở `x>=r0 && x<r2 && z>=r1 && z<r3` như `inRect` trong stream.js).
- Bọc `stream.onAttach` / `stream.onDetach` (gọi hàm cũ trước): gắn -> `visible = true`, gỡ -> `visible = false` trên gốc công trình. Không duyệt cảnh mỗi khung. Trạng thái đầu = `tl.state === 'attached'`.
- Ngoại lệ luôn hiện: tên `ThapRua*` / `DenNgocSon*` (đảo trên hồ, nền đảo nằm trong chính node, nước luôn có từ features/water.glb nên không lơ lửng); công trình không có ô nào chứa tâm (không ô nào sẽ gắn).
- Trả về `{nodes, culled, free, tiles, shown()}` (lưu ở `app.lmCull`) hoặc `null` (không stream / không landmark).
- Va chạm KHÔNG đổi: collider LOD0 vẫn nằm trong world.js (BVH) dù ẩn. Công trình bị ẩn chỉ khi ô của nó chưa tải, tức xa chim hơn `collideR`, nên không gây tường vô hình; hiện lại không làm đổi va chạm nên không nhảy xuyên.

## Liên quan
stream.js (`onAttach/onDetach`, `tiles[].rect/state`), main.js (`landmarkLods`, nơi gọi), world.js (collider không đổi).

## Được dùng bởi
main.js (`init()`, sau khối onAttach/onDetach).
