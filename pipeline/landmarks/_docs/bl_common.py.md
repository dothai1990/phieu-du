# bl_common.py

Cập nhật: 2026-12-30 (lm_1229c)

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

- 2026-12-29: `mat(..., mono=True)` / `_prep(mono=True)`: tint = ABSOLUTE colour (texture luminance kept, mean 1, contrast 0.8; cache file tag `_m<hex>`). Why: multiplying a grey/green tint into the orange RoofingTiles006 / brown Planks012 gave (35,22,16) slate and (27,40,22) shutters = pure black in game. Old materials unchanged.
- 2026-12-29 (lm_1229c): không đổi code ở vòng này (mái Ngọc Sơn tách vật liệu riêng ở build_landmarks); ghi chú mono ở trên vẫn đúng.

2026-12-30: `Builder.prism` hướng mặt bên theo chiều vòng (diện tích có dấu), không theo trọng tâm: tường hốc/sân trong của hình lõm (Hỏa Lò, UBND, Tòa án, Hilton, Bưu điện) từng quay vào trong và bị cắt mặt sau. `leaf_mat(glow=)` = lá một mặt + phát sáng nhẹ (`M_LeafCardLit`), `card(nrm=)` + `finish()` ghi pháp tuyến tùy chỉnh: thẻ lá thường đọc gần đen trên tán to.
- 2026-12-30 (t1230 lmtex, `LM_TEX=0` = cũ): (1) `mat()` với `Plaster003` → `_stucco()`: MỘT bộ vữa dùng chung `Stucco_lm_diff/nor/rough.jpg` (xám trung tính, trung bình 0,90 sRGB, từ ambientCG Plaster006 CC0) × màu hằng (nút Mix MULTIPLY → exporter ghi `baseColorFactor`; màu = mean(Plaster003)×tint cũ, hoặc tint nếu mono) + bản đồ nhám (G). (2) `RoofingTiles006` → `RoofTilesVar` (màu từng viên, cong nhẹ, rêu; mono giữ 1/2 sắc độ qua `_prep(chroma=True)`). (3) `_KIND` ghi loại wall/roof/glass; `weather(roots)` (gọi sau enforce_budget, trước make_lod) ghi màu góc `LMW` → COLOR_0: AO 7 tia (chỉ mặt ≥ 0,5 m²), mốc đen-xanh chân tường 0–1,6 m, ố bẩn 0–1,5 m dưới gờ (tia lên), mái tối/rêu về phía diềm, kính màu từng ô; cắt ngang chỉ mặt tường lớn (≥ 1,5 m²) ở 0,35/1/2 m + 1,4 m dưới gờ; lượng tử 1/24 cho Draco. (4) `export_glb(vcol=True)` → `export_vertex_color="ACTIVE"`, Draco màu 8 bit. Công thức + nguồn: data/work/t1230_lmtex/README.md.
