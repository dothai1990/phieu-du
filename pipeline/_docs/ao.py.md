# ao.py

Cập nhật: 2026-12-19

**Mục đích**: AO tính sẵn cho đỉnh mesh (`_AO`, 0 tối … 1 thoáng). Raster độ cao 1 m của mọi lô (`build_hmap`, lưu `data/work/hmap.npz` ở bước cells), mỗi đỉnh bắn 16 hướng × 10 khoảng cách (1–48 m), lấy góc che cao nhất theo hướng, visibility = 1 − sin(góc), trung bình có trọng số cos theo pháp tuyến (tường chỉ nhìn ra ngoài; mặt nằm ngang nhìn đều). `bake(hm, pos)` trả AO theo từng góc tam giác (pháp tuyến mặt tam giác), ánh xạ 0,06 + 0,94·v.

## Bản đồ
`build_hmap`, `save_hmap/load_hmap`, `corner_normals`, `ao_points`, `bake`.

## Liên quan
bldg.py (lô: ring, H, rtype), build_city.py (`step_cells` ghi hmap; `soup_to_object` gọi `bake` cho mesh `Bldg_*`/`Ground_*`, `Ground_Base` = 1). Web: thuộc tính glTF `_AO`.

## Được dùng bởi
build_city.py, preview_near.py

## Ghi chú
Tường được chia thêm hàng đỉnh ở cao 3,5 m và 9 m (`bldg.AO_SPLITS`) để AO tắt dần theo chiều cao thay vì dốc tuyến tính suốt tường. Đỉnh mặt đường thưa nên AO mặt đường nội suy thô giữa các đỉnh. Chạy ~1–2 phút cho cả thành phố.

**2026-12-18**: `wall_ring` + `refine_ground`: chia đôi tam giác `Ground_*` (cạnh dài nhất) tới cạnh ≤ 2,4 m khi chạm dải 2 m quanh chân nhà; gọi trong `build_city.soup_to_object` trước khi bake `_AO` (+~76k tam giác, hình học giữ nguyên).

**2026-12-23 (D31)**: mã ao.py không đổi. `gi.py` dùng lại raster/`ao_points`/`corner_normals`; `gi.bake` trả `_AO` giống hệt `ao.bake` cho Bldg_/Ground_. Thêm `_AO` cho `Near_*`/`Detail_*` (pháp tuyến theo tường gần nhất). Được dùng bởi thêm: gi.py.
