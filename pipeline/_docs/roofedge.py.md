# roofedge.py

Cập nhật: 2026-12-22

**Mục đích**: hình học thật nhỏ ở mép mái cho `near_detail.glb` (chỉ trong tầm near, ≤ ~150 m): vệt ẩm/rêu dưới gờ (1 tam giác), sứt vữa lộ gạch ở gờ vữa, cột bê tông + sắt chờ nhô lên ở góc mái bằng, tấm tôn chìa 8–20 cm quăn đầu (đoạn ngắn, độ cao lệch, có khe), máng nước bán nguyệt trên mái ngói/tôn. Dòng rng riêng `seed*1000+6101` → không làm các phần near khác dịch.

## Bản đồ
- `lot_roof_edges(N, lot)` (gọi cuối `neardetail.lot_detail`; bỏ qua nhà modern, lô `whole`, lô có `_mod`).
- `streaks`, `chips`, `rebar_stub`, `eave_runs`, `gutter`. Vật liệu `paint` (đục) + `iron` (2 mặt) — KHÔNG vật liệu mới.
- Cần `lot["_rcol"]`, `lot["_slope"]` do `bldg.lot_roof` ghi (mái ngói/tôn).

## Liên quan
bldg.py, neardetail.py, prim.py, bh5.py. Ngân sách: ~6–10 tam giác mỗi lô.
- 2026-12-22: xác suất mái tôn chìa (`eave_runs`) 0,8 -> 0,55, máng (`gutter`, mái tôn) 0,3 -> 0,22 để near_detail <= 32 MB.
- 2026-12-23 (D31): bỏ qua lô có `lot["_raised"]` (mái tôn chống nóng trên cột, `massing.raised_ton`): không máng/tôn chìa ở đỉnh tường.

- 2026-12-28: `lot_roof_edges` return sớm khi `lot['_mansard']` (frenchdepth): máng xối nằm sau gờ mái 50 cm, không mép tôn.
