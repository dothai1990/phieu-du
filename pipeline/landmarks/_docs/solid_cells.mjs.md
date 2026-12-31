# solid_cells.mjs

Cập nhật: 2026-12-31

**Mục đích**: từ `landmarks.glb` (Draco, chỉ đọc) lấy các ô 0,5 m có hình học ở cao 0,4-3,0 m của từng công trình (bỏ lá, cỏ, LOD1) -> đầu vào `pipeline/road_clear.py`.

**Dùng**: `node pipeline/landmarks/solid_cells.mjs web/assets/landmarks.glb data/raw/landmarks/ha-noi/solid_cells.json`. Giải Draco bằng `web/vendor/three/examples/jsm/libs/draco/gltf/draco_decoder.js`.
Ra `{cell: 0.5, items: {<tên>: [[j, i0, i1]]}}` (dải theo hàng; toạ độ Blender, y = -z cảnh). Tên công trình = phần trước `_` đầu tiên của tên node.

**Được dùng bởi**: ../../road_clear.py.
