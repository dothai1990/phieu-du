# texgen.py

Cập nhật: 2026-12-19

**Mục đích**: Sinh texture bằng thuật toán (numpy trong Blender, không PIL) cho giao diện phố Hà Nội thật hơn (SPEC D15): ô tường có cửa sổ cho nhà xa (`wallwin_a/b`), ô tường không cửa + vết bẩn cho nhà vùng chi tiết (`wallbay`), mái có đồ vật (`roofcl`, `rooftin2`), và atlas sprite 2048² (`detail_atlas.png` + `atlas.json`). Ra `data/work/tex/`. Chạy bởi bước `ptex` của build_city (hoặc `blender -b --python pipeline/texgen.py`, ~2 phút).

## Bản đồ
- Hạ tầng vẽ: `Cv` (canvas RGBA + mặt phẳng độ cao `hz`), `fbm/upsample` (noise tileable), `streak` (vệt nước), `normal_from_height`, `save/load/to_image` (bpy).
- Tường: `window_cell` (1 gian × 1 tầng: glass/shutter/ac/balcony/lit/grille/blank + bậu cửa + vệt), `build_wall_tile`, `build_bay_tile`.
- Mái: `build_roof_tiles` (bồn nước, mảng tôn, hộp thang, máy nước nóng, vệt ẩm; tôn rỉ).
- D25 (2026-12-19): biển `sign_0..15`/`vsign_0..5` KHÔNG còn chữ (`sprite_sign(i,rng)`: ván cũ màu trung tính + vài vệt mờ tròn, không giống nét chữ); `sprite_shop` = nội thất tối chung (cửa trong/quầy trơn, không hàng hóa); mái hiên/cửa chớp màu xỉn. `render_words` còn trong file nhưng không dùng.
- (cũ) Chữ: `render_words` (đường viền glyph Inter OFL của Blender → tam giác → raster 2×, in đậm).
- Atlas: `sprite_*` (sign/shutter/gate/shop/win/cage/ac/plant/vine/laundry/awning/tin/tank/solar/rail), `pack` (xếp hàng), `build_atlas` → `atlas.json` {tên: [u0,v0,u1,v1,w_px,h_px]} (v hướng lên).

## Liên quan
- Đọc `data/work/tex/{wall_a,wall_b,wall_c,roof_flat,roof_tin}_{diff,nor}.jpg` (bước `tex`, ambientCG CC0).
- `pipeline/kit.py` đọc `atlas.json` (tên sprite → UV); `build_city.py` (`build_materials`) nạp các ảnh sinh ra; `glb_patch.set_alpha_mask(..., "M_atlas")`.
- Quy ước ô: `wallwin` = 6,0 m × 6,6 m (2×2 ô 3,0 × 3,3 m, sàn ở đáy mỗi ô); `wallbay` = 1 gian (u 0..1) × 1 tầng 3,3 m (v: đường sàn ở v=0, bậu cửa ở v≈0,26); texel sạch (0,065; 0,5) cho gờ/cột.

## Được dùng bởi
build_city.py (step_ptex), kit.py/citygen.py (gián tiếp qua atlas.json)
