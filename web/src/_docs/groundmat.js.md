# groundmat.js

Cập nhật: 2026-12-19

Shader nền cỏ dùng chung cho mọi vật liệu cỏ (tên chứa "grass": `M_grass` của thành phố, `M_TRGrass`, `M_Grass` của đảo). Thay ảnh cỏ lặp đều bằng lớp theo toạ độ thế giới, hết bóng nhựa.

## Bản đồ
- `NOISE_GLSL`: `gFbm` + `grassMacro(xz)` = (độ khô, độ đất trần) theo toạ độ thế giới; dùng chung với grass.js để lá cỏ và nền cùng mảng màu.
- `loadGroundTextures(base)`: nạp `assets/ground/{grass_a,grass_b,grass_dry,dirt}.jpg`, `grass_a_nor.jpg`, `ground.json` (màu trung bình tuyến tính từng lớp). Thiếu thì trả false và game giữ cỏ trong glb.
- `buildWetField(lakeGeometry)`: ảnh R8 (ô 2 m, 0–16 m) khoảng cách tới mặt hồ (chamfer) -> `uWet`: dải ẩm tối quanh mép hồ/đảo (bùn sát nước).
- `patchGroundMaterial(mat)`: `onBeforeCompile`: albedo = lớp xanh (2 tỉ lệ, 1 bản xoay để phá lặp) trộn lớp xanh thứ 2, khô, đất rêu theo `grassMacro`, tối + bớt khô trong dải ẩm; nhân màu đỉnh của glb; normal chi tiết (2 tỉ lệ); độ nhám 1, phản xạ trực tiếp + môi trường x `uSpecK` (0,15) ở `lights_fragment_end`.
- `GROUND.uniforms`: màu bảng (`uPalLush`, `uPalDry`, `uPalDirt`), `uNorK`, `uSpecK` — chỉnh ở đây.

## Liên quan
- Texture: `web/assets/ground/` do `pipeline/fetch_textures.py` (`export_web_ground`) sinh; nguồn + giấy phép: `docs/research/textures.md` (ambientCG Grass004, Grass001, Grass003, Ground037, CC0)
- main.js (gọi theo thứ tự: load textures -> buildWetField sau khi có hồ -> patch sau `mergeTiles`; `?ground=0` tắt), grass.js

## Được dùng bởi
main.js, grass.js

## Ghi chú
- Phải patch SAU `mergeTiles` (vật liệu tile là bản sao có polygonOffset).
- Nền dùng toạ độ thế giới nên UV của glb không còn ý nghĩa với cỏ; đảo/thành phố không cần dựng lại khi đổi texture.

- 2026-12-18 (D22): `loadGroundTextures(base, hi)` nạp `assets/ground_hi/` (2K, anisotropy 16) khi `hi` (mặc định = `wantedQuality()==='max'`), thiếu file thì dùng `assets/ground/`; gọi lại để đổi bộ giữa lúc chạy (uniform dùng chung nên vật liệu tự thấy). `GROUND.wantHi` nhớ bộ đã xin.

## Vỉa hè (Cập nhật: 2026-12-22)
- `patchPavementMaterial(mat)` / `isPavementMaterial(m)`: shader vỉa hè thủ tục theo toạ độ thế giới cho `M_pavement` (gạch bê tông / đá / gạch đỏ so le, màu + nghiêng từng viên, nứt, mất, rêu mạch, mảng xi măng / nhựa, vệt bẩn, bẩn chân tường từ `vAOv`). Bỏ `map` / `normalMap` / `roughnessMap` của vật liệu (ảnh lục giác). Nhánh chi tiết chỉ chạy khi `fwidth` < 0,16 m; bump dùng đạo hàm màn hình (surface gradient) và tắt khi xa.
- Gọi từ `materials.js` (`_patch`) và `main.js` (v1). Bản clone offset của vật liệu tự được vá lại nhờ `userData.pavePatched === mat.uuid`. Khoá cache `ground-pave-v1[a]`.
- Dùng: `GROUND.uniforms.uGT/uWet/uWetBox/uMeanT` (cần `loadGroundTextures` xong).

## Đường phố thật (D31, 2026-12-23)
- `patchAsphaltMaterial(mat)` (M_asphalt): đọc UV/màu đỉnh do groundgen `_street` ghi (xem pipeline/_docs/groundgen.py.md). Vẽ: vạch trắng mòn (mép, tim đứt 3 m/6 m hoặc liền, vạch làn, vạch qua đường 3 m tại way OSM crossing, vạch dừng 0,4 m ở nửa xe tới), rãnh bê tông 35 cm sát bó vỉa + ghi thoát nước mỗi 24 m + vệt ướt (bóng hơn qua `roughnessFactor`), vệt bánh xe, miếng vá, vết nứt, nắp cống mỗi 36 m. Xa thì chi tiết mờ về màu trung bình. Bỏ `color_fragment` (màu đỉnh là dữ liệu). Tile cũ (B ≥ 219) = kiểu v2 cũ nhân tông xám. Nối onBeforeCompile trước đó; setupAO bọc sau vẫn đọc `_ao`.
- Lát vỉa hè: mặt nằm ngang cao 0,155–0,168 m = mặt bó vỉa đá (granite lốm đốm, mòn).

## Hạt ảnh nhìn gần (Cập nhật: 2026-12-23, walldetail.js)
- Vỉa hè: sau PAVE_MAP gọi `wdGround(màu, vGW, 3 = bê tông, 0.75)`; `PAVE_NOR + WD_GNOR`; độ nhám `WD_GROUGH`. Khóa `ground-pave-v1wd[a]`.
- Nhựa đường: sau ROAD_MAP gọi `wdGround(màu, vRW, 5 = Asphalt031, 0.8)`; thêm thay `normal_fragment_maps` (+ `WD_GNOR`); độ nhám ảnh × (1 − rWet) để chỗ ướt vẫn bóng. Không đổi hợp đồng UV/màu đỉnh của groundgen. Khóa `road-asphalt-d31wd[c]`.
- Chỉ mặt nằm ngang, dưới 26 m, khi `uWDOn` (mức ≥ Cao, ảnh đã tải). `?wd=0` tắt.

## Cập nhật: 2026-12-25 (main, light_1225): ánh dội phố (STREET_BOUNCE)
- Vỉa hè (`patchPavementMaterial`) và nhựa đường (`patchAsphaltMaterial`) thêm vào indirectDiffuse một phần ánh dội: `màu nắng × gain × tint`.
  - Chỗ bị che nắng nhận đủ phần này; chỗ đang có nắng nhận `× open`.
- Uniform: `STREET_BOUNCE.uSB` = (tint × gain, open). Chỉnh trực tiếp qua `window.__streetBounce.value`; `?sb=0` = tắt.
- Khoá chương trình thêm `sb`.
- Giá trị nằm ở `CFG.streetBounce` (config.js).

## 2026-12-28 vỉa hè hết bàn cờ (WEB NHANH vòng 2)
- Tông mỗi viên lát: trước `0.58 + 0.8*r` (0.58..1.38), nay `0.98 ± PVJ` (PVJ mặc định 0.12); lệch màu mỗi viên giảm một nửa. `?pvj=0.4` = hình cũ (tông 0.58..1.38, lệch màu đủ).
- Viên "mất" (đất đen) từ 1.5 % xuống 0.4 % (`step(0.996, r2)`): ô đen vuông là thứ còn lại làm vỉa hè giống bàn cờ.
- Mã GLSL nhận `${PVJ_S}`, `${PVH_S}` từ hằng JS đầu khối PAVE_MAP. Số đo/ảnh: data/work/quick_1228/README.md.
