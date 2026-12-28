# build_pigeon.py

Cập nhật: 2026-12-19

Cuối `main` gọi `write_manifest.main()` để manifest.json khớp byte file pigeon.glb.

Dựng bồ câu: atlas lông (numpy), mesh, xương, 5 action, xuất `web/assets/pigeon.glb` + `data/raw/pigeon/pigeon.blend`.

## Bản đồ
- `BONE_DEF` (19 xương), `make_atlas` (thân/cổ ánh kim/cánh 2 vạch đen/đuôi dải tối), `make_materials`.
- `Kit` (loft, ellipsoid, tube), `build_body`, `build_wing` (mặt phẳng lông, mép sau răng cưa), `build_tail` (11 lông), `build_legs`.
- `Pose` (quaternion, cánh xoay theo khung chưa xoắn), `fold`, `make_actions` (Idle 2 s, Walk 0,5 s, Flap 0,25 s, Glide 2 s, Land 0,625 s), `to_nla`, `main`.
- Quy ước trục xương: xem docstring đầu file.

## Liên quan
- `bl_common.py`, numpy (kèm Blender).

## Được dùng bởi
- `web/src/pigeon.js` (tên clip), `preview_pigeon.py`, `verify_glb.py`.
