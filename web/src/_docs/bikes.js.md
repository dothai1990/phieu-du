# bikes.js

Cập nhật: 2026-12-24

Xe máy dựng theo tile, instancing. `new Bikes(gltf)` đọc node Bike_<t>/BikeLod_<t>; `addTile(key, json)`/`removeTile(key)`; mỗi (tile, loại) một bộ InstancedMesh; mỗi xe ở 1 trong 3 nhóm: chi tiết (< 22/45/60 m thấp/cao/tối đa), xa (< 70/150/180 m), ẩn; trễ 5 m; xếp lại khi camera dời > 3 m. Thân xe (vật liệu bike_paint) nhuộm bằng instanceColor từ `c`; `p` = góc ngóc đầu. Bóng: chỉ xe chi tiết trong 30/45 m (Thấp không bóng). Không va chạm. `stats()`, `warm(on)`, `setQuality(q)`, `update(camera)`.

## Được dùng bởi
main.js (hook gửi main, chưa áp); thử ở data/work/bikes/web.

2026-12-29: `warm(on)` không còn thoát sớm khi chưa có camera, tắt frustum culling lúc khởi động -> bike_paint dịch sẵn dù quanh điểm xuất phát không có xe trong tầm nhìn (selftest `stream-no-new-programs`).

## Cập nhật: 2026-12-30 (draws, `?draws2=0` = cũ)
- `mergeBikes`: paint + rest của một mẫu -> một phần; `aPm.w` = 1 ở đỉnh sơn (nhận `instanceColor`), đỉnh khác giữ màu đỉnh.
- InstancedMesh dùng chung theo nhóm 2x2 ô (batch.js `InstanceGroups`, `farShadow: false`). Mỗi (ô, loại) vẫn là một chunk tự xếp near / LOD / ẩn và cờ bóng.
