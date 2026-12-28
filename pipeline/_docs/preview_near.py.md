# preview_near.py

Cập nhật: 2026-12-19

**Mục đích**: ảnh Eevee kiểm chi tiết gần + đồ mái trên một khối phố cổ: `data/preview/near_facade.png`, `near_facade_oblique.png`, `near_roofs.png`. Dựng cảnh từ `.npz` trong `data/work/cells/` (ô có nhiều tam giác Near nhất ở phố cổ + 8 ô quanh), tường vẽ gần đúng bằng node (cửa sổ = ô tối), props instance từ `props.glb` + `roofprops.json`. Không dùng trình duyệt.

Chạy: `blender -b -t 3 --python pipeline/preview_near.py`.

## Liên quan
build_city.py (npz + hmap), ao.py, citygen.py (MATS), web/assets/{props.glb, roofprops.json}.

## Được dùng bởi
chạy tay
