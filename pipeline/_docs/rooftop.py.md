# rooftop.py

Cập nhật: 2026-12-23

**Mục đích**: thư viện đồ trên mái (mỗi cái ≤ 300 tam giác, gốc ở chân, mét thật) + đặt chỗ trên mái bằng từng lô. `LIB`: tank (inox), tank2 (nhựa xanh), solar, antenna, dish, tarp (xanh dương), tarp2 (xanh lá), plant, laundry, ac, box. `place(lot)` → danh sách {t, x, y (Blender), z (cao mái), ry, s}; số lượng + loại theo kiểu nhà (`W`, `count_for`: nhà ống 2–5, tập thể 2–8, Pháp 0–2, hiện đại 1–5, nhà cũ 0–1), tránh phòng sân thượng/bồn nước/hộp thang có sẵn (`lot["occ"]`) và nhau, cách mép mái ≥ 0,25 m.

## Liên quan
bldg.py (kiểu nhà, rtype), neardetail.py (hộp thang ghi `occ`), build_city.py (`step_cells` ghi `RoofProps_<ô>.json`; bước `props` xuất `props.glb` + `roofprops.json`: x, z = −y, y = cao mái).

## Được dùng bởi
build_city.py

## Ghi chú
Chỉ mái bằng/mái vườn của lô thường (không nhà chi tiết quanh hồ, không mái dốc). `ry = atan2(uy, ux)` của trục dài lô (Blender) = góc quay quanh +Y của cảnh để trục x của prop trùng trục lô.


## BH5 (2026-12-22)
`place` đặt đồ trên vòng lùi (`_sbring/_sbobb`) của tháp có tầng lùi.

## Mô hình thật (2026-12-23)
`LIB` nay trỏ vào `propmodels.py` (bồn inox/nhựa, máy nước nóng, ăng-ten Yagi, chảo, bạt, chậu, dây phơi, cục nóng, phòng tôn; 312–1158 tam giác). Mô hình cũ giữ trong `LIB_LO` và được xuất thêm thành node `PropLod_<t>` (props.js chưa đọc, để làm LOD theo khoảng cách sau). `PROPS_OLD=1` = dùng lại mô hình cũ. `place()` không đổi → roofprops.json/props.json không đổi.
