# pigeon.js

Cập nhật: 2026-12-21

Mô hình bồ câu: nạp pigeon.glb (gốc ở chân, mặt về -Z) với AnimationMixer và crossfade Idle/Walk/Flap/Glide/Land; không có file thì chim tạm bằng hình khối.

## Bản đồ
- init(gltf, forward)
- set(name, fade)
- update(dt, speed)
- _buildPlaceholder()

## Liên quan
- three

## Được dùng bởi
- main.js, player.js

## D19 nhân vật (Cập nhật: 2026-12-21)
- `init(gltf, forward, {walkRef, flapRate})` gọi lại được để ĐỔI nhân vật (`_clear` bỏ mô hình/mixer cũ, giải phóng geometry/texture). Vẫn là class `Pigeon` (tên cũ), dùng cho cả 4 nhân vật; 5 clip Idle/Walk/Flap/Glide/Land như nhau.
- `walkRef`: tốc độ đất để clip Walk chạy 1x (timeScale = speed/walkRef, 0,5..2); `flapRate`: tốc độ clip Flap. Hai số lấy từ `CFG.chars[id]`.
