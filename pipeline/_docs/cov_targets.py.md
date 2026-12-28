# cov_targets.py

Cập nhật: 2026-12-19

**Mục đích**: chọn mục tiêu cho `preview_cov.py`: mặt tiền nhà Pháp màu vàng thổ (kind 0) và tường hông có hẻm ≥ 3 m phía trước + nhà đối diện trong 5,5 m, đều có ≥ 3 cửa dựng → `data/work/cov_targets.json`. Chạy: `python pipeline/cov_targets.py` (~1 phút, không Blender).

## Liên quan
neardetail.py, bldg.py; đầu ra dùng bởi preview_cov.py.

**2026-12-21**: gọi `signage.set_roads(P["roads"])` trước `lot_detail` để số đo khớp bản dựng thật. Cập nhật: 2026-12-21
