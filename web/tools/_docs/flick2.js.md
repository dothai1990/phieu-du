# flick2.js (tools)
Cập nhật: 2026-12-24

Eval dài cho `flickrun.mjs`: đo nhấp nháy ở nhiều khoảng cách. Ép camera đứng yên (giấu chim, tắt gió/hạt/hồ/cỏ), tự tìm cụm cây dày nhất trong 300 m (nhìn từ `ftd` = 20,60,120,250 m) và `fnw` bức tường trống phía trước (nhìn thẳng từ `fwd` = 3,8,20 m). Mỗi điểm đo từng công tắc `fsw`: base, notaa, noao, nocs, frzsh, noclouds, notrees; tiền tố `m` = camera trôi ngang ~0,25 px/khung và đếm điểm lật. In mean/lag2/flip/hot. `fdump=<công tắc>` trả ảnh cảnh + bản đồ nhiệt (dòng PNG:).
Cách chạy + bảng kết quả: web/README.md mục "Nhấp nháy cây và tường (2026-12-24)".

## Liên quan
flickrun.mjs, flick.js (bản cũ 1 điểm), data/work/flicker/run.sh.
