# treelow.py

Đọc `web/assets/trees_models.glb` (numpy, không Blender), ghi `pipeline/tree_lowfoliage.json`: với mỗi loài / biến thể, độ cao lá thấp nhất theo từng ô 0,5 m (x, z) trong hệ mô hình (chỉ ô có lá dưới 7 m).

## Bản đồ
- `read_glb`, `positions`: đọc GLB (accessor VEC3 float).
- `build`: sinh file json (ghi nguyên tử).
- `crown_cells(sp, v, h, yaw, cap)`: offset (dx, dz) scene của lá thấp hơn `cap` m; cùng hệ quy chiếu `roadmask.lean_points`.

## Chạy
`python pipeline/treelow.py [--table]` sau mỗi lần `treegen.py` dựng lại thư viện.

## Liên kết
- Dùng bởi `trees.py` (`fit_lean`), `data/work/fix_1229/trees_lm/crown_check.py`.

Cập nhật: 2026-12-29
