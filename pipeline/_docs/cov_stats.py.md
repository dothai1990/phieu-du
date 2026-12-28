# cov_stats.py

Cập nhật: 2026-12-19

**Mục đích**: đếm độ phủ cửa 3D thật: với mọi lô (trừ 175 nhà mặt hồ) chạy `bldg.gen_lot` + `neardetail.lot_detail` (không Blender, `Soup.tess` giả) rồi in theo kiểu nhà × loại tường (kind 0/1): số tường, cửa vẽ (`wlayout`), cửa đã dựng; thống kê `winunit.STATS` (cửa/tam giác theo lod), `neardetail.SKIP` (lý do bỏ: hole, run, margin, closed, sidefloor…), số cửa theo tầng. ~1 phút. Chạy: `python pipeline/cov_stats.py`.

## Liên quan
neardetail.py, bldg.py, wlayout.py, winunit.py; đọc `data/work/prep.pkl`. Được dùng bởi: không (công cụ đo).

**2026-12-21**: gọi `signage.set_roads(P["roads"])` trước `lot_detail` để số đo khớp bản dựng thật. Cập nhật: 2026-12-21
