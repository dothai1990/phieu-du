# build_trees.py

Cập nhật: 2026-12-21

**Mục đích**: bước cây độc lập (không Blender, không đụng city.glb/landmarks.glb): đọc data/work/prep.pkl, chạy trees.place_trees, ghi web/assets/trees.json (+ data/work/trees_debug.json); `--lib` dựng lại thư viện qua treegen.main().

## Liên quan
trees.py, treegen.py, geo.py. Sau đó chạy write_manifest.py và setup/make_data_manifest.py.

## Được dùng bởi
chạy tay (docs/BUILD.md).

- 2026-12-21: trees.json ghi LF.
