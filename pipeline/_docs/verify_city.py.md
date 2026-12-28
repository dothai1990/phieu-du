# verify_city.py

Cập nhật: 2026-12-19

**Mục đích**: Kiểm nhanh hợp đồng của `web/assets/city.glb` chỉ bằng chunk JSON (không cần Blender): số node `Bldg_`/`Ground_`/`Detail_..._NoCol`, node lạ, tổng tam giác (và riêng mesh Detail), số vật liệu + alphaMode/doubleSided, số primitive (= vật liệu) mỗi mesh, số ảnh, kích thước file. Chạy: `PYTHONUTF8=1 python pipeline/verify_city.py [đường dẫn]`.

## Liên quan
Đọc `web/assets/city.glb` (build_city export). Hợp đồng tên node: `docs/SPEC.md`.

## Được dùng bởi
Chạy tay sau mỗi lần dựng.
