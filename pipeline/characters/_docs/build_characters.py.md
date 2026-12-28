# build_characters.py

Cập nhật: 2026-12-22

Dựng glb nhân vật theo `species.SPECS`. Chạy bằng `sh pipeline/characters/build.sh [--force] [id...]` (Blender -t 2, hạ ưu tiên; bỏ qua id đã có glb nếu không `--force`; ghi qua `.tmp.glb` rồi `os.replace`).

## Bản đồ
- `geom` / `neck_curve` (cổ = spline Catmull-Rom qua điểm điều khiển, điểm đầu nằm trong thân), `bone_defs` (21 xương từ thông số).
- `make_atlas` (4 ô 384 px: body/neck/wing/tail, gọi `spec["paint"]`), `make_materials` (Plumage, PlumageDS 2 mặt, Bill, BillTip, Cere = chỏm/mặt, Eye, Pupil, Leg, Toe, Claw).
- `Kit` (loft/ellipsoid/tube), `build_body` (thân, cổ, đầu, mỏ 2 đoạn, chỏm, mắt, mào, lông lưng), `build_wing` (cánh 3 phần, 3 xương Wing1-3: (1) "cánh tay" = mặt cắt cánh có độ cong, mép trước tròn, mỏng dần về mép sau, 14 trạm × vòng 8 điểm, UV v 0..0,40; (2) `N_SEC`=10 lông thứ cấp rời hướng ra sau, hơi chúi ra ngoài, đầu thuôn tròn có khe hở → mép sau răng cưa thật; (3) `N_PRIM`=8 lông sơ cấp xòe quạt như ngón tay ở đầu cánh (ngoài cùng gần như song song sải, trong cùng chỉ ra sau), mút cong lên; lông xếp chồng bằng lệch z 1,5 mm + hơi vồng/nghiêng ngang; UV v 0,34..1 theo chiều dài lông; hằng số hình dạng `DLE`/`CB`/`RING_S`; mỗi lông ăn trọng số xương theo gốc lông, sơ cấp 100 % Wing3), `build_tail` (n lông xòe, 2 xương), `build_legs`.
- `Pose`, `make_actions` (pose gấp cánh `dfold` = −0,1·bw: cánh áp sát sườn; lông thứ cấp chúi ngoài nên khi gấp nghiêng ra sau, sơ cấp chĩa ra sau đuôi) (Idle 2 s, Walk `walk_T`, Flap `flap_T`, Glide 2 s, Land 0,75 s), `to_nla`, `build`, `main`.
- Quy ước xương/pose = `pipeline/pigeon/build_pigeon.py`. Xoay X dương: xương hướng lên → ngả ra SAU; xương hướng trước → ngóc lên; chân (hướng xuống) → vung ra TRƯỚC.

## Liên quan
- `species.py`, `pipeline/landmarks/bl_common.py`, numpy (kèm Blender).

## Được dùng bởi
- `build.sh`, `preview_char.py` (đọc glb ra), `web/src/characters.js`.
