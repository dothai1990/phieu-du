# bakefine.py

Cập nhật: 2026-12-31 (t1231_bake)

**Mục đích**: chia mịn tường/mái `Bldg_*` chỉ ở chỗ ánh sáng nướng (`_AO/_GI`) cong, để giá trị theo đỉnh giữ được dải tối chân mái giáp tường cao, độ tối dọc ngõ. Chỉ chạy khi `BAKE_GI2=1 BAKE_FINE=1` (gi.FINE), gọi trong `build_city.soup_to_object`.

**Cách làm**: mỗi lượt nướng góc + trung điểm cạnh (gi.bake_points); cạnh có trung điểm lệch khỏi trung bình hai đầu > `THR_AO` (0,08) hoặc `THR_GI` (0,025) và dài > `EMIN` (2 m) bị đánh dấu; khép kín (tam giác có cạnh đánh dấu thì cạnh dài nhất cũng đánh dấu) → chia 2/3/4, không có nút chữ T. Vị trí/UV/màu/`ex`/vật liệu nội suy tuyến tính (bề mặt vẽ ra không đổi). Chỉ tam giác mới sinh được xét ở lượt sau. `BAKEFINE=thr_ao,thr_gi,emin,passes` để chỉnh.

**Chi phí đo** (ô 13,5k tam giác): ×1,67 tam giác, ~50 s chia + ~30 s nướng khi máy bận → quá chậm cho cả vùng; chưa bật.

## Bản đồ
`_edge_ids`, `_split`, `refine(hm, pos, attrs, ...)` → (pos, attrs, (n0, n1)).

## Liên quan
gi.py (`bake_points`, `FINE`), ao.py (`corner_normals`), build_city.py (`soup_to_object`).

## Được dùng bởi
build_city.py
