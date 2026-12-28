# geom2d.py

Cập nhật: 2026-12-24

Hàm hình học 2D thuần Python (không cần Blender, chạy thử được bằng python thường). Vòng: danh sách (x, y) ngược chiều kim đồng hồ, không lặp điểm đầu.

## Bản đồ
- `area`, `ccw`, `offset` (offset góc vát, giống `iconic.offset`), `inside`, `ring_dist`, `self_intersects`.
- `valid_inset` + `safe_inset(pts, d)`: thu vào an toàn — thử d, kiểm chiều, diện tích nhỏ hơn, mọi điểm nằm trong và cách viền ≥ 0,55 d, không tự cắt; sai thì giảm d ×0,72 (tối đa 10 lần). Trả `(vòng, d_dùng)` hoặc `(None, 0)`.
- `min_width` (bề rộng nhỏ nhất theo pháp tuyến các cạnh), `inradius` (bán kính nội tiếp thô theo lưới), `obb` (hộp định hướng theo cạnh dài nhất: tâm, t, n, L ≥ W), `rectangularity`.
- Thử trên 72 chân nhà Hà Nội: 55 chân nhà làm offset cũ lật (diện tích âm) → `safe_inset` luôn trả vòng hợp lệ.

## Được dùng bởi
- `procedural.py` (mái, gờ, đỉnh tháp), `iconic.py` (`facade` mansard, `box_faces`/`thap_hoa_phong`, `den_ba_kieu`).
