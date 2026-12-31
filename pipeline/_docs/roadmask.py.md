# roadmask.py

Cập nhật: 2026-12-28

**Mục đích**: Mặt nạ lòng đường dùng chung cho đặt cây và kiểm `check_onroad.py` (vật giữa đường). Thuần Python, không Blender.

## Bản đồ
- `RoadMask(roads)`: lòng đường = đường có kè (`groundgen.KERBED`, trừ `footway=crossing`), dải rộng `ROADS[hw][0]/2` quanh tim đường. Vạch qua đường = way `footway=crossing`. Đường đi bộ / footway / path KHÔNG phải lòng đường. Dải giữa hai way một chiều (dải phân cách, đảo) không nằm trong dải nhựa nào nên không bao giờ bị tính "trên đường".
  - `edge(x, y)` -> (khoảng cách có dấu tới mép nhựa, id đường), âm = đang đứng trên nhựa · `on_road(x, y, pad)` · `zebra_dist` · `on_zebra`.
- `load_all_roads(region, work)`: gộp đường (theo id) của mọi `prep.pkl` trong `data/work/<region>/tiles`.
- `lean_points(sp, v, h, yaw, cap=4.5)`: điểm thân cây (dx, dz mét cảnh từ gốc) dưới `cap` m; thân nghiêng `lean*(y/th)^2` theo `treegen.trunk_path`, bảng `TRUNK`/`GLB_H` chép từ treegen + `trees_models.glb`. Hướng nghiêng trong cảnh = (cos yaw, -sin yaw). Chỉ tính thân (+ bán kính thân), không tính cành tán trên thân.

## Liên quan
groundgen.py (ROADS, KERBED, KERB_W, is_crossing), osmdata.py (SegGrid), treegen.py (nguồn bảng TRUNK: đổi `lean`/`th` ở treegen thì sửa `TRUNK` ở đây).

## Được dùng bởi
trees.py (chặn trên đường, đẩy cây OSM ra vỉa hè, xoay/đổi biến thể khi thân nghiêng ra đường), check_onroad.py. Nằm trong `GEN_FILES` (build_city.py) và `trees_gen()` (tilebuild.py). wires.py (agent cột điện) có thể `import roadmask` thay `road_grids` sau này; KHÔNG sửa wires.py ở đây.
- 2026-12-29: nửa rộng lòng đường đọc `groundgen.road_w(r)/2` (không còn `ROADS[hw]` theo hạng) để khớp lưới nhựa mới; `check_onroad.py` tự theo.
