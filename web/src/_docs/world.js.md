# world.js

Cập nhật: 2026-12-23

Thế giới va chạm: BVH cho từng mesh tĩnh; đẩy cầu ra khỏi mesh; raycast; tìm mặt đất bên dưới (có phân biệt nước); test "đang ở trên mặt hồ".

## Bản đồ
- World.collect/register: gom mesh va chạm (bỏ mesh `userData.renderOnly` = tile vẽ), dựng BVH
- setWater(mesh): giữ mesh hồ để bắn tia + tam giác (x,z) của hồ + `waterY`
- overWater(x,z): điểm nằm trong đường viền hồ (không tia, dùng mỗi bước con khi bay)
- collideSphere(center, radius, out): vector pháp tuyến lấy từ pool trong `out._pool` (hợp lệ tới lần gọi sau)
- raycast(origin, dir, far, out?): `out.normal` để khỏi cấp phát trong vòng nóng
- groundBelow(x,y,z,maxUp,maxDown,spread=0): spread > 0 bắn 5 tia (giữa + 4 điểm cách `spread` m), lấy mặt đất cao nhất; nước chỉ thử tia giữa. Đi bộ dùng spread 0.08 vì ván cầu Thê Húc có khe 2,5 cm
- segmentBlocked(a,b)

## Liên quan
- vendor three-mesh-bvh
- assets.js `mergeTiles`: mesh ô 100 m gốc (`Bldg_*`, `Ground_*`) giữ lại ẩn (`visible=false`) chỉ để va chạm; mesh tile gộp có `userData.renderOnly` nên không vào BVH
- main.js gọi `world.setWater(lake.rayMesh)`

## Được dùng bởi
- main.js, player.js, selftest.js, probe.js

- 2026-12-18: `raycast` có broad phase lưới 64 m trên hộp thế giới của từng mesh (trước: Raycaster đảo ma trận 1.701 mesh mỗi tia = 1,4 ms/tia; đi bộ 5 tia + camera = 7,5 ms/khung -> 0,6 ms). `register()` dựng lưới `grid`. Selftest vẫn PASS.

## D18 (Cập nhật: 2026-12-21)
- `addMesh(mesh, tileKey)` (BVH + hộp + lưới 64 m; item có `tileKey`, `tris`), `addTile(key, meshes)`, `removeTile(key)` (bỏ item khỏi `items`/`meshes`/lưới, `disposeBoundsTree`, trừ tam giác; geometry do bên gọi dispose), `hasTile`. `register(list, onProgress, tileKey?)` gọi `addMesh` nên v1 không đổi. stream.js gọi `addMesh` từng mesh trong ngân sách thời gian.

## W1b
Cập nhật: 2026-12-21
- D18 W1b: `setWater(mesh | [mesh...])`: nhiều mặt nước; `waters`, `water` = cái đầu; `groundBelow` bắn tia vào tất cả.

## BVH tile (Cập nhật: 2026-12-23)
- `addMesh(mesh, tileKey)`: mesh của tile stream dựng BVH chiến lược `CENTER` (nhanh hơn SAH 3–4 lần; một BVH SAH 7k tam giác từng mất 30+ ms trong một khung); v1 / landmarks / `?attach=v0` giữ `SAH`. Truy vấn va chạm vẫn dưới 1 ms.
