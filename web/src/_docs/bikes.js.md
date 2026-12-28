# bikes.js

Cập nhật: 2026-12-24

Xe máy dựng theo tile, instancing. `new Bikes(gltf)` đọc node Bike_<t>/BikeLod_<t>; `addTile(key, json)`/`removeTile(key)`; mỗi (tile, loại) một bộ InstancedMesh; mỗi xe ở 1 trong 3 nhóm: chi tiết (< 22/45/60 m thấp/cao/tối đa), xa (< 70/150/180 m), ẩn; trễ 5 m; xếp lại khi camera dời > 3 m. Thân xe (vật liệu bike_paint) nhuộm bằng instanceColor từ `c`; `p` = góc ngóc đầu. Bóng: chỉ xe chi tiết trong 30/45 m (Thấp không bóng). Không va chạm. `stats()`, `warm(on)`, `setQuality(q)`, `update(camera)`.

## Được dùng bởi
main.js (hook gửi main, chưa áp); thử ở data/work/bikes/web.
