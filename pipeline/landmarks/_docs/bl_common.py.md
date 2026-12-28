# bl_common.py

Cập nhật: 2026-12-25 (vòng 3 công trình: LOD, texture nhỏ, 4 mô hình điểm)

Thư viện Blender dùng chung: ưu tiên thấp, vật liệu PBR (nhuộm + thu nhỏ texture), `Builder` (mesh theo vật liệu, UV hộp theo mét), mái cong, vòm nhọn/tròn, viền đảo, xuất glb (Draco).

## Bản đồ
- `lower_priority`, `reset_scene`.
- `_prep`/`mat`/`std_mats`: texture nhuộm cache ở `data/raw/textures/landmarks/tinted/` (ghi `.tmp.jpg` rồi `os.replace`, crash không để lại ảnh nửa chừng). `leaf_mat` + `Builder.card`: thẻ lá alpha có UV riêng (finish bỏ qua box-UV cho vật liệu này).
- `Builder`: `box`, `frustum`, `cyl`, `blob`, `prism`, `wall` (tường có lỗ/cổng), `roof` (mái hông cong, trả `zf(x,y)`), `finish` (root empty + 1 object/vật liệu).
- `pointed_arch`, `round_arch`, `circle`, `offset_ring`, `densify`, `ccw`, `export_glb`.

## Liên quan
- `pipeline/geo.py` (import `geo`), texture ambientCG.

## Được dùng bởi
- `build_landmarks.py`, `pipeline/pigeon/build_pigeon.py`, `preview.py`.

## shrink_images (2026-12-25)
- `shrink_images(cache_dir, cap_for)`: mọi ảnh có file lớn hơn `cap_for(tên)` px → bản JPEG thu nhỏ trong cache (`<tên>_<cap>.jpg`, ghi tạm rồi đổi tên), trỏ ảnh sang file đó để glb nhúng bản nhỏ. Trả `{tên: [px cũ, px mới]}`. Gọi bởi `build_landmarks.main` trước khi xuất.
