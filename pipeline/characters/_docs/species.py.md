# species.py

Cập nhật: 2026-12-22

Bảng `SPECS` {chimlac, hac, co} và 3 hàm vẽ atlas (`paint_chimlac`, `paint_hac`, `paint_co`). Không dùng bpy. Đơn vị mét, chân z=0, mặt +Y.

## Bản đồ
- Khóa thân: `hz` (độ cao thân), `bl/bw/bh` (nửa dài/rộng/cao), `tilt`, `neck` (điểm điều khiển cổ, lệch từ gốc cổ), `rn` (bán kính cổ gốc→ngọn), `head`, `bill` (L, w/h gốc-ngọn, pitch, `tipfrac` = phần chóp màu khác), `crown` (chỏm đỏ Hạc), `crest` (mào Chim Lạc), `plumes` (lông lưng Cò), `HS` (nửa sải cánh), `S` (vai), `chord` (hệ số dây cung cánh), `tail`, `leg`, `col`, `anim`.
- `anim`: `walk_T`, `swing`, `lift`, `bob`, `rootbob`, `flap_T`, `amp`, `leg_fly` (chân duỗi ra sau khi bay), `neck_fly` (tư thế cổ khi bay: Chim Lạc/Hạc duỗi thẳng, Cò co chữ S).
- Ô `wing` mới (2026-12-22): u = vai→mút theo |x|, v 0→0,40 = "cánh tay" (lông phủ, hàng vòng tròn của Chim Lạc nằm ở đây), v 0,40→1 = lông bay (gốc→mút); sơ cấp u > ~0,55. Chim Lạc: sơ cấp sẫm, đường zigzag sẫm ở gốc lông bay, răng cưa nhạt ở mút lông. Hạc: thứ cấp đen (u < 0,55), sơ cấp trắng.
- Ô atlas: `body` (u quanh thân, lưng ở 0/1, bụng 0,5), `neck` (v 0→0,9 dọc cổ; v>0,9 = màu đầu), `wing` (u vai→mút, v mép trước→sau), `tail`.
- Chim Lạc: đồng/nâu thổ, vằn đậm; cánh có hàng vòng tròn đồng tâm + đường răng cưa nhạt (nét trống đồng).

## Liên quan
- `build_characters.py`. Số tốc độ/camera của game KHÔNG ở đây (xem `web/src/config.js` `CFG.chars`).
