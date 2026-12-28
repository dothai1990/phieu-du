# web/assets/regions/ — dữ liệu vùng theo tile (D18)

Cập nhật: 2026-12-21. SINH RA bởi `blender -b -t 3 --python pipeline/build_city.py -- tiles` (đừng sửa tay). Hợp đồng đường dẫn + schema: `pipeline/README.md` mục "Hợp đồng D18 tile"; kiểm: `python pipeline/check_tiles.py`.

| Đường dẫn | Nội dung | Doc |
|---|---|---|
| `<id>/region.json` | chỉ mục vùng + hàng từng tile (rect, aabb, gen, bytes, sha256, tris, gpu) | — |
| `<id>/features/water.glb`, `landmarks.glb` | mặt nước + kè + nền gốc; công trình biểu tượng | — |
| `<id>/tiles/<tx>_<tz>/{city,near}.glb, props.json, trees.json, tile.json` | một tile 200 m (2×2 ô 100 m), glb không nhúng ảnh | — |

Vùng hiện có: `ha-noi` (72 tile). Texture dùng chung: `web/assets/materials.glb`.

## Liên kết
`pipeline/tiles.py`, `pipeline/build_city.py` (`step_tiles`), `pipeline/write_manifest.py`, `pipeline/check_tiles.py`; web: `src/stream.js`, `src/materials.js`.
