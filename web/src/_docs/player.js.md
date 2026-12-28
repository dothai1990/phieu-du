# player.js

Cập nhật: 2026-12-21

Điều khiển chim (D26, thay D20): KHÔNG tự bay tới. Không bấm gì thì đứng yên (đất: Idle) hoặc lơ lửng (trên không: hoạt ảnh Flap, giữ độ cao, nhấp nhô nhẹ chỉ ở hình, vị trí không trôi). W tiến, S lùi (chậm), A/D đi ngang (strafe, KHÔNG quay đầu, nghiêng cánh nhẹ), chéo được chuẩn hóa; Space lên/cất cánh, Shift/X xuống. Quán tính giữ như cũ (tăng chậm, giảm dần). Va chạm, hạ cánh, cất cánh, đi bộ (cùng phím, cũng đi ngang), camera cần lò xo kéo vào khi bị chắn.

## Bản đồ
- Hướng: `camYaw` + `aimPitch` = hướng lái (chuột không bấm). Chim quay theo `camYaw` (tốc độ giới hạn). Camera nhìn theo `camYaw + camOffYaw`, `aimPitch + camOffPitch`.
- Nhìn quanh (giữ chuột trái, `input.consume().look`): chuột chỉ đổi `camOffYaw/camOffPitch`, chim giữ hướng + chuyển động. Thả ra: `_ret` chạy `CFG.lookReturn` (0,8 s) giảm offset theo ease-out bậc 3 từ giá trị lúc thả, không giật; nhấn lại giữa chừng thì tiếp tục từ offset hiện tại.
- update(): đọc chuột/phím -> `inF` (+tiến/-lùi), `inR` (+phải/-trái) đã chuẩn hóa chéo -> `_fly`/`_walk`
- `_fly()`: `speed` (dọc theo hướng, có dấu), `strafe` (ngang), tiến tới đích `fwd 14 / back 4 / strafe 6` với quán tính (tăng 1,1/s, giảm 1,4/s); `vy` = leo theo chúi/ngóc chuột (so với `levelPitch` -0,12 thì bay ngang) + Space - Shift, không còn "sink" nên lơ lửng giữ độ cao; mỗi bước con (<= 0,12 m) kiểm tra mặt hồ `pos.y < world.waterY + 0.1 && world.overWater(x,z)` -> kẹp y; reset chỉ khi y < -8. Nghiêng cánh = tốc độ quay hướng*0,3 - strafe*0,04. Hình nghiêng đầu (`pitchVis`) tắt dần khi gần đứng yên.
- `_collideFly(fwd, right)`: loại thành phần vận tốc đâm vào pháp tuyến rồi tách lại `speed`/`strafe`; `_land()`, `_takeoff()` (speed 0, vy 4,5), `_fall()`
- `_walk()`: `walkSpeed` (dọc) + `walkStrafe` (ngang, `CFG.walk.strafe`), mặt đất = `groundBelow(..., spread 0.08)` (5 tia quanh chân, ván cầu Thê Húc có khe); đứng yên = Idle
- `_applyVisual(dt)`: gắn mô hình, thêm nhấp nhô `CFG.fly.bob` khi đứng yên trên không (chỉ `root.position`, không đổi `pos`)
- `spawn()` ở chế độ bay: speed 0 (lơ lửng), xóa offset nhìn quanh
- updateCamera(): cần lò xo = min(len, max(0.02, hit.distance - 0.1)); cần ngắn hơn `MIN_ARM` (0.4) thì nâng camera lên trên đầu chim (có tia kiểm trần) thay vì chôn vào tường; gọi `stage.adaptNear`; FOV theo tốc độ tiến; vector dùng lại (`_want`, `_dir`, `_rout`, `_r`)

## Liên quan
- world.js (waterY, overWater, groundBelow, raycast), config.js, pigeon.js, input.js, stage.js (adaptNear)

## Được dùng bởi
- main.js, selftest.js

## D27 giới hạn vùng bay (Cập nhật: 2026-12-19)
- `setBounds({x0,x1,z0,z1})` (main.js gọi từ manifest.bbox thụt `CFG.bounds.inset` 60 m; thiếu bbox thì lấy hộp của `scenery`). `edgeDistOf(x,z)` = khoảng cách tới biên gần nhất (âm = ngoài).
- `_bound(vx,vz,maxOut,dt,intentX,intentZ)`: trong dải `band` 40 m, vận tốc hướng ra ngoài bị chặn ở `maxOut*dist/band` (về 0 đúng tại biên, tiệm cận, không tường cứng) + đẩy vào trong `push*s²*(maxOut/14)` m/s² (s=1-dist/band). Gọi trong `_fly` (trên `speed/strafe`, nên cả W/S/A/D) và `_walk` (trên vx,vz); sau đó `_clampPos()` chỉ là lưới an toàn. `edgePress` = dist < `press` 12 m và phím đang hướng ra ngoài.
- `updateCamera`: `stage.setEdgeFog(smoothstep(1 - camEdgeDist/fogBand))`. Trần độ cao không đổi.

## D19 tham số theo nhân vật (Cập nhật: 2026-12-21)
- `setCharacter(id)` lấy `CFG.chars[id]` -> `this.P` = {radius, off, walkR, walkY, step, headH, camDist/camMin/camMax, armMin, hide, fly (= CFG.fly đè), walk (= CFG.walk đè)}; `sizeK` = cỡ so với bồ câu. Hằng cứng cũ (OFF, MIN_ARM, 0.22, 0.45, 0.3, CFG.birdRadius) đã thay bằng `P.*`.
- Quán tính `f.acc`/`f.dec` (nhân vật to: lên/xuống đà chậm hơn = lơ lửng hơn). Chuyển Flap->Glide khi tốc độ ngang >= `glideAt` và không vỗ; đang Glide mà giữ W thì tụt `glideSink` m/s (bồ câu 0). Đứng yên/lơ lửng vẫn giữ độ cao (D26).
- Camera: tiêu điểm cao `headH`, khoảng `camDist` (cuộn trong camMin..camMax), cần ngắn hơn `armMin` thì nâng camera, ẩn chim khi cần < `hide`.

## D18 S3 (2026-12-21)
- `setBounds(b)` nhận hình chữ nhật thường (bọc `RectBounds`) hoặc đối tượng bounds.js (`TileMaskBounds`); `edgeDistOf`, `_bound`, `_clampPos` đều qua `bounds.dist/sides/clamp`. Hành vi v1 không đổi.

## Chống NaN (Cập nhật: 2026-12-28)
- `spawn()`: x/y/z/yaw không hữu hạn (ví dụ URL `?y=undefined`) thì lấy `CFG.spawn` (y cũng vậy). Trước đó NaN dính vĩnh viễn: `pos.y < -8` với NaN là false nên không có gì reset, HUD hiện "Độ cao NaN m", camera NaN, khung đen.
- `update()`: sau `_fly/_walk`, nếu tổng pos+yaw+vy+speed+strafe+walkSpeed+walkStrafe không hữu hạn -> `_recover()` về trạng thái hợp lệ gần nhất (`_okPos/_okYaw`, tốc độ về 0, tăng `nanResets`, console.warn). Chi phí: 1 phép cộng + isFinite mỗi khung.
- Nguồn NaN ở ca 4 ảnh đen là công cụ (photomatch), không phải bay thật: xem data/work/nan_1228/README.md.
