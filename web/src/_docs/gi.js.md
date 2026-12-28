# gi.js

Cập nhật: 2026-12-23

**Mục đích**: D31 — dùng `_gi` (nảy 1 lần của nắng, pipeline/gi.py) và bóng tiếp giáp chân tường lúc chạy. `setupAO` (buildingmat.js) chèn các đoạn GLSL ở đây vào cùng bọc shader với `_ao`: sau khối AO, mặt đứng gần đất (y < 0,13 + 0,7 m) bị tối bớt (gián tiếp ×ct, trực tiếp ×mix(1,ct,0,4)), rồi `indirectDiffuse += _gi · uGIc · BRDF_Lambert(màu)`. Rẻ (2 varying + vài phép tính) nên bật ở mọi mức.

## Bản đồ
`GI_BAKED_SUN` (250/18, phải khớp tile), `GI_ON`, `giU` (`uGI` = gain, độ tối tiếp giáp, cao tiếp giáp, mức vỉa hè; `uGIc` = màu nắng × cường độ × gain × tông ấm), `updateGIColor`, `GI_VERT_DECL/GI_VERT/GI_FRAG_DECL/GI_FRAG`.

## Tham số URL
`?gi=0` tắt nảy + tiếp giáp (ảnh trước), `?gik=` gain (mặc định 1,6), `?gic=` độ tối tiếp giáp (0,35). Live: `app.gi.set(...)`, gọi `app.giColor()` sau khi đổi gain.

## Liên quan / Được dùng bởi
buildingmat.js (`setupAO`), main.js (`app.gi`). Đọc config.js (nắng). Hợp đồng: pipeline/README.md mục "Ánh sáng nướng sẵn (D31, 2026-12-23)".

- 2026-12-24 NẮNG SÁNG: trời DaySkyHDRI067B (ambientCG CC0, 2K 3,7 MB / 4K 13,7 MB; mặt trời đo 39,34°, lệch tâm 0,01°), nắng sunAzimuthDeg 110 / sunElevationDeg 39.3 (9 giờ sáng ngày xuân phân ở Hà Nội), sunColor 0xffe2bc. Cân sáng để bóng cây/nhà tối rõ (~2,5 lần): envIntensity 2.0→1.1, hemi 0.25→0.12, gi.js gik 1.6→1.0, fogColor 0xa3b1bd. Đo trời: `node data/work/rebuild_1224/exr_sun.mjs <exr>`; khảo sát 144 trời: data/work/rebuild_1224/hdri_survey.py + hdri_fetch.py. Bản cũ config: data/work/rebuild_1224/config.before_sun.js. Ảnh kiểm bóng: web/_shots/sun_1224/cmp.jpg.
