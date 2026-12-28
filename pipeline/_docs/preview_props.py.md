# preview_props.py

Cập nhật: 2026-12-23

**Mục đích**: ảnh cận cảnh Eevee của mô hình đồ vật → `data/preview/props_all.png` (hàng trên mới, hàng dưới cũ `PropLod_`), `props_<t>.png`, `props_facade.png`, `props_facade_close.png`. `--glb <đường>` xuất props.glb thật theo đường `build_city.step_props` (vật liệu, hàn đỉnh, làm mượt, node PropLod_) ra chỗ thử, không ghi web/assets.

## Lệnh
`PYTHONHASHSEED=0 blender -b -t 3 --python pipeline/preview_props.py [-- --glb data/work/props/props.glb]` (giữ khóa data/work/.blender.lock; xem data/work/props/run_chain.py).

## Liên quan
propmodels.py, rooftop.py, neardetail.py, signage.py, build_city.py (exec nguồn bỏ dòng `main()` cuối).

## Được dùng bởi
Chạy tay.
