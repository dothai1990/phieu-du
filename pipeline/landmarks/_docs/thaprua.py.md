# thaprua.py

Cập nhật: 2026-12-29 (lm_1229c)

Dựng Tháp Rùa + gò theo ảnh Commons (`docs/research/thaprua.md`). Gọi từ `build_landmarks.build_thap_rua`; hệ tọa độ cục bộ +x Đông, +y Bắc, z lên, gốc = tâm hình chữ nhật OSM. Mặt dài (3 cửa) hướng Đông/Tây, mặt ngắn (2 cửa) Bắc/Nam; cửa tròn tầng 3 ở mặt Đông.

## Bản đồ
- Số liệu tầng: `T1`, `T2` (cao, mép hốc `zp`, bề dày, bệ cửa, đỉnh vòm, danh sách hốc + cửa theo tọa độ mặt tường), `S3*`, `S4*`.
- `wall`: một mặt tường = trụ + diềm phẳng, các hốc chìm 7 cm có cửa vòm nhọn xuyên (lòng cửa dùng `M_TRInner`, mặt trong tường cũng vậy). UV phẳng (x,z) vào texture riêng từng mặt `M_TRFace_<tầng><hướng>`.
- `solid_face` (tầng 3–4; cửa tròn mặt Đông + đĩa tối phía sau), `loft` (mái ngói: da mái giữa 2 hình chữ nhật, mặt cắt lõm, đầu góc cong), `tube` (thân rồng, Catmull-Rom), `post`/`rail_rect` (tường chắn ô nâu đỏ tầng 1, lan can con tiện tầng 2).
- `islet_grass` (đảo cỏ, nghiêng xuống nước, đá chỉ dưới mặt nước), (2026-12-18: hết thẻ sậy/cụm cỏ `*_NoCol` — web/src/grass.js mọc cỏ thật trên mesh `ThapRua_TRGrass`; mesh cỏ này giữ tên, vật liệu `M_TRGrass` được shader nền cỏ thay màu theo toạ độ thế giới.)
- `build`: nối tất cả — bệ 2 bậc + bậc thềm Đông, tầng 1, gờ + tường chắn, tầng 2, gờ + lan can, tầng 3, mái 3, tầng 4, mái trên cùng, 2 rồng + bệ + hồ lô, cây non trên sân thượng, 4 đèn pha (không còn sậy/cỏ thẻ).

## Liên quan
- `thaprua_tex.py` (texture), `bl_common.py` (Builder, `pointed_arch`, `mat`), `build_landmarks.py`.

## Được dùng bởi
- `build_landmarks.build_thap_rua`; `web/assets/landmarks.glb` (node `ThapRua`); `web/src/selftest.js` (đáp trên gò theo tên node).
- 2026-12-29 (lm_1229c): `M_TRTile` → `mono=True` xám (0,46/0,45/0,42) thay vì nhân màu tối (ra đen); `M_TRDragon` 0,11 → 0,24.
